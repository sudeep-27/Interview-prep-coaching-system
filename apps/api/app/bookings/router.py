"""Coach availability management, concurrency-safe booking lifecycle, and verified reviews."""

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.bookings.models import CoachAvailability, CoachReview, CoachingBooking
from app.core.database import get_db
from app.core.dependencies import get_current_user, require_coach, require_student
from app.core.exceptions import AppError, ConflictError, ForbiddenError, NotFoundError
from app.notifications.service import create_notification, ensure_utc, record_activity_and_xp
from app.users.models import CoachProfile, Role, User

router = APIRouter(prefix="/bookings", tags=["Coaching & Bookings"])


class CreateAvailabilityRequest(BaseModel):
    start_time: datetime
    end_time: datetime
    notes: Optional[str] = Field(default=None, max_length=255)


class CreateBookingRequest(BaseModel):
    coach_id: int
    availability_id: Optional[int] = None
    scheduled_start: Optional[datetime] = None
    scheduled_end: Optional[datetime] = None
    session_type: str = Field(
        default="mock_interview",
        pattern="^(mock_interview|resume_review|career_guidance|technical_mentoring)$",
    )
    topic_focus: str = Field(..., min_length=3, max_length=200)
    agenda: Optional[str] = Field(default=None, max_length=2000)
    meeting_mode: str = Field(default="online_link", pattern="^(online_link|in_person)$")
    location_details: Optional[str] = Field(default=None, max_length=255)


class BookingStatusUpdateRequest(BaseModel):
    status: str = Field(
        ...,
        pattern="^(confirmed|rejected|in_progress|completed|cancelled|rescheduled|no_show)$",
    )
    meeting_link: Optional[str] = Field(default=None, max_length=500)
    coach_notes: Optional[str] = Field(default=None, max_length=2000)
    cancellation_reason: Optional[str] = Field(default=None, max_length=1000)
    new_availability_id: Optional[int] = None
    new_start_time: Optional[datetime] = None
    new_end_time: Optional[datetime] = None
    attendance_status: Optional[str] = Field(default=None, max_length=30)


class CreateCoachReviewRequest(BaseModel):
    rating: int = Field(..., ge=1, le=5)
    review_text: str = Field(..., min_length=5, max_length=2000)


def _to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _has_overlapping_booking(
    db: Session,
    user_id: int,
    is_coach: bool,
    start: datetime,
    end: datetime,
    exclude_booking_id: int | None = None,
) -> bool:
    col = CoachingBooking.coach_id if is_coach else CoachingBooking.student_id
    q = db.query(CoachingBooking).filter(
        col == user_id,
        CoachingBooking.status.in_(["requested", "confirmed", "in_progress", "rescheduled"]),
        CoachingBooking.scheduled_start < end,
        CoachingBooking.scheduled_end > start,
    )
    if exclude_booking_id:
        q = q.filter(CoachingBooking.id != exclude_booking_id)
    return q.first() is not None


@router.get("/availability")
def list_availability(
    coach_id: Optional[int] = None,
    include_booked: bool = False,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List coach availability slots (defaults to current coach when role=coach)."""
    target_coach_id = coach_id
    role_name = current_user.role.name if current_user.role else "student"
    if target_coach_id is None and role_name == "coach":
        target_coach_id = current_user.id

    query = db.query(CoachAvailability).filter(CoachAvailability.is_active.is_(True))
    if target_coach_id:
        query = query.filter(CoachAvailability.coach_id == target_coach_id)
    if not include_booked:
        query = query.filter(CoachAvailability.is_booked.is_(False))
    slots = query.order_by(CoachAvailability.start_time.asc()).limit(100).all()
    return {
        "items": [
            {
                "id": s.id,
                "coach_id": s.coach_id,
                "start_time": ensure_utc(s.start_time),
                "end_time": ensure_utc(s.end_time),
                "is_booked": s.is_booked,
                "notes": s.notes,
            }
            for s in slots
        ]
    }


@router.post("/availability", status_code=status.HTTP_201_CREATED)
def create_availability_slot(
    payload: CreateAvailabilityRequest,
    coach_user: User = Depends(require_coach),
    db: Session = Depends(get_db),
):
    """Allow an approved coach to publish a future availability time slot."""
    now = datetime.now(timezone.utc)
    start = _to_utc(payload.start_time)
    end = _to_utc(payload.end_time)
    if start <= now:
        raise AppError("Availability slot must be in the future", status_code=400)
    if end <= start:
        raise AppError("End time must be after start time", status_code=400)

    overlap = (
        db.query(CoachAvailability)
        .filter(
            CoachAvailability.coach_id == coach_user.id,
            CoachAvailability.is_active.is_(True),
            CoachAvailability.start_time < end,
            CoachAvailability.end_time > start,
        )
        .first()
    )
    if overlap:
        raise ConflictError("This time slot overlaps with an existing availability slot")

    slot = CoachAvailability(
        coach_id=coach_user.id,
        start_time=start,
        end_time=end,
        notes=payload.notes,
    )
    db.add(slot)
    db.commit()
    db.refresh(slot)
    return {
        "id": slot.id,
        "coach_id": slot.coach_id,
        "start_time": ensure_utc(slot.start_time),
        "end_time": ensure_utc(slot.end_time),
        "is_booked": slot.is_booked,
        "notes": slot.notes,
    }


@router.delete("/availability/{slot_id}")
def delete_availability_slot(
    slot_id: int,
    coach_user: User = Depends(require_coach),
    db: Session = Depends(get_db),
):
    """Remove an unbooked availability slot."""
    slot = (
        db.query(CoachAvailability)
        .filter(CoachAvailability.id == slot_id, CoachAvailability.coach_id == coach_user.id)
        .first()
    )
    if not slot:
        raise NotFoundError("Availability slot not found")
    if slot.is_booked:
        raise ConflictError("Cannot remove a slot that already has an active booking")
    slot.is_active = False
    db.commit()
    return {"message": "Availability slot removed"}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_booking(
    payload: CreateBookingRequest,
    student_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Book a coaching session with concurrency-safe slot locking and conflict checks."""
    coach = (
        db.query(User)
        .join(Role, User.role_id == Role.id)
        .filter(User.id == payload.coach_id, Role.name == "coach", User.status == "active")
        .first()
    )
    if not coach:
        raise NotFoundError("Selected coach was not found or is not active")
    coach_profile = db.query(CoachProfile).filter(CoachProfile.user_id == coach.id).first()
    if not coach_profile or not coach_profile.is_accepting_bookings:
        raise ConflictError("Selected coach is not currently accepting new bookings")

    now = datetime.now(timezone.utc)
    slot = None
    if payload.availability_id is not None:
        slot = (
            db.query(CoachAvailability)
            .filter(
                CoachAvailability.id == payload.availability_id,
                CoachAvailability.coach_id == coach.id,
                CoachAvailability.is_active.is_(True),
            )
            .with_for_update()
            .first()
        )
        if not slot:
            raise NotFoundError("Selected availability slot does not exist")
        if slot.is_booked:
            raise ConflictError("This slot has already been booked")
        start = ensure_utc(slot.start_time) or now
        end = ensure_utc(slot.end_time) or now
    else:
        if not payload.scheduled_start or not payload.scheduled_end:
            raise AppError("Either availability_id or scheduled_start and scheduled_end must be provided")
        start = _to_utc(payload.scheduled_start)
        end = _to_utc(payload.scheduled_end)

    if start <= now:
        raise AppError("Cannot book a coaching session in the past", status_code=400)
    if end <= start:
        raise AppError("Scheduled end time must be after start time", status_code=400)

    if _has_overlapping_booking(db, coach.id, True, start, end):
        raise ConflictError("Coach already has an overlapping session during this time window")
    if _has_overlapping_booking(db, student_user.id, False, start, end):
        raise ConflictError("You already have an overlapping coaching session during this time window")

    if slot:
        slot.is_booked = True

    booking = CoachingBooking(
        student_id=student_user.id,
        coach_id=coach.id,
        availability_id=slot.id if slot else None,
        session_type=payload.session_type,
        topic_focus=payload.topic_focus.strip(),
        agenda=payload.agenda,
        meeting_mode=payload.meeting_mode,
        meeting_link=coach_profile.meeting_link_default if payload.meeting_mode == "online_link" else None,
        location_details=payload.location_details,
        scheduled_start=start,
        scheduled_end=end,
        status="requested",
    )
    db.add(booking)
    db.flush()

    create_notification(
        db,
        coach.id,
        category="booking",
        title="New Coaching Booking Request",
        message=f"{student_user.full_name} requested a {payload.session_type.replace('_', ' ')} session on {payload.topic_focus}.",
        action_url="/coach/requests",
        dedupe_key=f"booking_req:{booking.id}",
    )
    db.commit()
    db.refresh(booking)
    return _serialize_booking(db, booking)


def _serialize_booking(db: Session, b: CoachingBooking) -> dict:
    users = {
        u.id: u
        for u in db.query(User).filter(User.id.in_([b.student_id, b.coach_id])).all()
    }
    student = users.get(b.student_id)
    coach = users.get(b.coach_id)
    return {
        "id": b.id,
        "student_id": b.student_id,
        "student_name": student.full_name if student else "Student",
        "coach_id": b.coach_id,
        "coach_name": coach.full_name if coach else "Coach",
        "availability_id": b.availability_id,
        "session_type": b.session_type,
        "topic_focus": b.topic_focus,
        "agenda": b.agenda,
        "meeting_mode": b.meeting_mode,
        "meeting_link": b.meeting_link,
        "location_details": b.location_details,
        "scheduled_start": ensure_utc(b.scheduled_start),
        "scheduled_end": ensure_utc(b.scheduled_end),
        "status": b.status,
        "attendance_status": b.attendance_status,
        "cancellation_reason": b.cancellation_reason,
        "coach_notes": b.coach_notes,
        "has_review": b.review is not None,
        "created_at": ensure_utc(b.created_at),
    }


@router.get("")
def list_my_bookings(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List coaching bookings scoped by user role (student, coach, or all for admin)."""
    role_name = current_user.role.name if current_user.role else "student"
    query = db.query(CoachingBooking)
    if role_name == "student":
        query = query.filter(CoachingBooking.student_id == current_user.id)
    elif role_name == "coach":
        query = query.filter(CoachingBooking.coach_id == current_user.id)
    if status_filter:
        query = query.filter(CoachingBooking.status == status_filter)

    rows = query.order_by(CoachingBooking.scheduled_start.desc()).limit(100).all()
    return {"items": [_serialize_booking(db, b) for b in rows]}


@router.patch("/{booking_id}/status")
def update_booking_status(
    booking_id: int,
    payload: BookingStatusUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Transition a booking across its lifecycle with strict role and state-machine enforcement."""
    booking = (
        db.query(CoachingBooking)
        .filter(CoachingBooking.id == booking_id)
        .with_for_update()
        .first()
    )
    if not booking:
        raise NotFoundError("Coaching booking not found")

    role_name = current_user.role.name if current_user.role else "student"
    is_participant = (
        booking.student_id == current_user.id
        or booking.coach_id == current_user.id
        or role_name == "admin"
    )
    if not is_participant:
        raise ForbiddenError("You are not authorized to modify this booking")

    allowed_transitions = {
        "requested": {"confirmed", "rejected", "cancelled", "rescheduled"},
        "confirmed": {"in_progress", "completed", "cancelled", "rescheduled", "no_show"},
        "rescheduled": {"confirmed", "in_progress", "completed", "cancelled", "no_show"},
        "in_progress": {"completed", "no_show"},
    }
    if payload.status not in allowed_transitions.get(booking.status, set()):
        raise ConflictError(
            f"Cannot transition booking from '{booking.status}' to '{payload.status}'"
        )

    coach_only_targets = {"confirmed", "rejected", "in_progress", "completed", "no_show"}
    if payload.status in coach_only_targets and role_name == "student":
        raise ForbiddenError("Only the assigned coach or an administrator can perform this transition")

    if payload.status == "rescheduled":
        now = datetime.now(timezone.utc)
        if payload.new_availability_id:
            new_slot = (
                db.query(CoachAvailability)
                .filter(
                    CoachAvailability.id == payload.new_availability_id,
                    CoachAvailability.coach_id == booking.coach_id,
                    CoachAvailability.is_active.is_(True),
                    CoachAvailability.is_booked.is_(False),
                )
                .with_for_update()
                .first()
            )
            if not new_slot:
                raise ConflictError("Requested reschedule slot is unavailable")
            new_start = ensure_utc(new_slot.start_time) or now
            new_end = ensure_utc(new_slot.end_time) or now
            if new_start <= now:
                raise AppError("Rescheduled slot must be in the future")
            if booking.availability_id:
                old_slot = db.query(CoachAvailability).filter(CoachAvailability.id == booking.availability_id).first()
                if old_slot:
                    old_slot.is_booked = False
            new_slot.is_booked = True
            booking.availability_id = new_slot.id
            booking.scheduled_start = new_start
            booking.scheduled_end = new_end
        elif payload.new_start_time and payload.new_end_time:
            new_start = _to_utc(payload.new_start_time)
            new_end = _to_utc(payload.new_end_time)
            if new_start <= now or new_end <= new_start:
                raise AppError("Invalid reschedule date range")
            if _has_overlapping_booking(db, booking.coach_id, True, new_start, new_end, booking.id):
                raise ConflictError("Coach has an overlapping booking at the new time")
            if _has_overlapping_booking(db, booking.student_id, False, new_start, new_end, booking.id):
                raise ConflictError("Student has an overlapping booking at the new time")
            booking.scheduled_start = new_start
            booking.scheduled_end = new_end
        else:
            raise AppError("Rescheduling requires new_availability_id or new_start_time and new_end_time")

    if payload.status in {"rejected", "cancelled"} and booking.availability_id:
        slot = db.query(CoachAvailability).filter(CoachAvailability.id == booking.availability_id).first()
        if slot:
            slot.is_booked = False

    booking.status = payload.status
    if payload.meeting_link is not None:
        booking.meeting_link = payload.meeting_link.strip() or None
    if payload.coach_notes is not None:
        booking.coach_notes = payload.coach_notes
    if payload.cancellation_reason is not None:
        booking.cancellation_reason = payload.cancellation_reason
    if payload.attendance_status is not None:
        booking.attendance_status = payload.attendance_status

    if payload.status == "completed":
        coach_prof = db.query(CoachProfile).filter(CoachProfile.user_id == booking.coach_id).first()
        if coach_prof:
            coach_prof.completed_sessions_count += 1
        student = db.query(User).filter(User.id == booking.student_id).first()
        if student:
            record_activity_and_xp(
                db,
                student,
                activity_type="coaching_completed",
                event_key=f"coaching_completed:{booking.id}",
                description=f"Completed coaching session: {booking.topic_focus}",
                xp_points=60,
            )

    # Notify the other party
    notify_user_id = booking.student_id if current_user.id == booking.coach_id else booking.coach_id
    create_notification(
        db,
        notify_user_id,
        category="booking",
        title=f"Coaching Session {payload.status.replace('_', ' ').title()}",
        message=f"Your coaching session '{booking.topic_focus}' is now {payload.status.replace('_', ' ')}.",
        action_url="/student/coaching" if notify_user_id == booking.student_id else "/coach/sessions",
        dedupe_key=f"booking_status:{booking.id}:{payload.status}",
    )

    db.commit()
    db.refresh(booking)
    return _serialize_booking(db, booking)


@router.post("/{booking_id}/review", status_code=status.HTTP_201_CREATED)
def submit_coach_review(
    booking_id: int,
    payload: CreateCoachReviewRequest,
    student_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Submit a student rating & review only after a coaching booking is completed."""
    booking = (
        db.query(CoachingBooking)
        .filter(CoachingBooking.id == booking_id, CoachingBooking.student_id == student_user.id)
        .first()
    )
    if not booking:
        raise NotFoundError("Booking not found")
    if booking.status != "completed":
        raise ConflictError("Reviews can only be submitted after a session is completed")
    if booking.review:
        raise ConflictError("A review has already been submitted for this session")

    review = CoachReview(
        booking_id=booking.id,
        student_id=student_user.id,
        coach_id=booking.coach_id,
        rating=payload.rating,
        review_text=payload.review_text.strip(),
    )
    db.add(review)
    db.flush()

    all_reviews = db.query(CoachReview).filter(CoachReview.coach_id == booking.coach_id).all()
    coach_prof = db.query(CoachProfile).filter(CoachProfile.user_id == booking.coach_id).first()
    if coach_prof and all_reviews:
        coach_prof.total_reviews = len(all_reviews)
        coach_prof.average_rating = round(sum(r.rating for r in all_reviews) / len(all_reviews), 2)

    db.commit()
    return {"message": "Review submitted successfully", "rating": review.rating}
