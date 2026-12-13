"""Coach directory, coach profile management, and assigned students routes."""

from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.bookings.models import CoachAvailability, CoachReview, CoachingBooking
from app.core.database import get_db
from app.core.dependencies import get_current_user, require_coach
from app.core.exceptions import NotFoundError
from app.notifications.service import ensure_utc
from app.users.models import CoachProfile, Role, User

router = APIRouter(prefix="/coaches", tags=["Coaches"])


class CoachProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    designation: Optional[str] = Field(default=None, min_length=2, max_length=150)
    organization: Optional[str] = Field(default=None, max_length=150)
    years_of_experience: Optional[int] = Field(default=None, ge=0, le=60)
    expertise_areas: Optional[list[str]] = None
    qualifications: Optional[str] = Field(default=None, max_length=2000)
    biography: Optional[str] = Field(default=None, max_length=3000)
    meeting_link_default: Optional[str] = Field(default=None, max_length=500)
    is_accepting_bookings: Optional[bool] = None


def _serialize_coach(user: User, profile: CoachProfile) -> dict:
    return {
        "user_id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "timezone": user.timezone,
        "designation": profile.designation,
        "organization": profile.organization,
        "years_of_experience": profile.years_of_experience,
        "expertise_areas": profile.expertise_areas or [],
        "qualifications": profile.qualifications,
        "biography": profile.biography,
        "meeting_link_default": profile.meeting_link_default,
        "is_accepting_bookings": profile.is_accepting_bookings,
        "average_rating": float(profile.average_rating or 0),
        "total_reviews": profile.total_reviews,
        "completed_sessions_count": profile.completed_sessions_count,
    }


@router.get("")
def list_coaches(
    search: Optional[str] = Query(default=None, max_length=100),
    expertise: Optional[str] = Query(default=None, max_length=100),
    accepting_only: bool = Query(default=True),
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List approved active coaches for the coach directory."""
    query = (
        db.query(User)
        .join(Role, User.role_id == Role.id)
        .join(CoachProfile, CoachProfile.user_id == User.id)
        .options(joinedload(User.coach_profile))
        .filter(Role.name == "coach", User.status == "active")
    )
    if accepting_only:
        query = query.filter(CoachProfile.is_accepting_bookings.is_(True))
    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(
                User.full_name.ilike(pattern),
                CoachProfile.designation.ilike(pattern),
                CoachProfile.organization.ilike(pattern),
            )
        )

    coaches = query.order_by(CoachProfile.average_rating.desc(), User.full_name.asc()).all()
    results = []
    for c in coaches:
        if not c.coach_profile:
            continue
        if expertise:
            areas = [a.lower() for a in (c.coach_profile.expertise_areas or [])]
            if not any(expertise.lower() in a for a in areas):
                continue
        results.append(_serialize_coach(c, c.coach_profile))
    return {"items": results, "total": len(results)}


@router.get("/me/profile")
def get_my_coach_profile(
    current_user: User = Depends(require_coach),
    db: Session = Depends(get_db),
):
    """Get the authenticated coach's own profile."""
    profile = db.query(CoachProfile).filter(CoachProfile.user_id == current_user.id).first()
    if not profile:
        profile = CoachProfile(user_id=current_user.id)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return _serialize_coach(current_user, profile)


@router.put("/me/profile")
def update_my_coach_profile(
    payload: CoachProfileUpdate,
    current_user: User = Depends(require_coach),
    db: Session = Depends(get_db),
):
    """Update the authenticated coach's professional profile."""
    profile = db.query(CoachProfile).filter(CoachProfile.user_id == current_user.id).first()
    if not profile:
        profile = CoachProfile(user_id=current_user.id)
        db.add(profile)

    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()

    for field in (
        "designation",
        "organization",
        "years_of_experience",
        "expertise_areas",
        "qualifications",
        "biography",
        "meeting_link_default",
        "is_accepting_bookings",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(profile, field, val)

    db.commit()
    db.refresh(profile)
    db.refresh(current_user)
    return _serialize_coach(current_user, profile)


@router.get("/me/students")
def list_assigned_students(
    current_user: User = Depends(require_coach),
    db: Session = Depends(get_db),
):
    """List students who have booked sessions with this coach along with progress summaries."""
    bookings = (
        db.query(CoachingBooking)
        .filter(CoachingBooking.coach_id == current_user.id)
        .order_by(CoachingBooking.scheduled_start.desc())
        .all()
    )
    student_ids = list({b.student_id for b in bookings})
    if not student_ids:
        return {"items": []}

    students = (
        db.query(User)
        .options(joinedload(User.student_profile))
        .filter(User.id.in_(student_ids))
        .all()
    )
    from app.assessments.models import AssessmentResult
    from app.questions.models import QuestionAttempt

    items = []
    for stu in students:
        stu_bookings = [b for b in bookings if b.student_id == stu.id]
        completed_count = sum(1 for b in stu_bookings if b.status == "completed")
        attempts = db.query(QuestionAttempt).filter(QuestionAttempt.student_id == stu.id).count()
        results = db.query(AssessmentResult).filter(AssessmentResult.student_id == stu.id).all()
        avg_assessment = (
            round(sum(float(r.percentage) for r in results) / len(results), 2)
            if results
            else None
        )
        items.append(
            {
                "student_id": stu.id,
                "full_name": stu.full_name,
                "email": stu.email,
                "college_name": stu.student_profile.college_name if stu.student_profile else None,
                "experience_level": stu.student_profile.experience_level if stu.student_profile else "fresher",
                "total_bookings": len(stu_bookings),
                "completed_sessions": completed_count,
                "questions_attempted": attempts,
                "average_assessment_percentage": avg_assessment,
                "last_session_at": ensure_utc(stu_bookings[0].scheduled_start) if stu_bookings else None,
            }
        )
    return {"items": items}


@router.get("/{coach_id}")
def get_coach_details(
    coach_id: int,
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get detailed coach profile, open availability slots, and verified student reviews."""
    coach = (
        db.query(User)
        .join(Role, User.role_id == Role.id)
        .options(joinedload(User.coach_profile))
        .filter(User.id == coach_id, Role.name == "coach", User.status == "active")
        .first()
    )
    if not coach or not coach.coach_profile:
        raise NotFoundError("Coach not found")

    from datetime import datetime, timezone

    now = datetime.now(timezone.utc)
    slots = (
        db.query(CoachAvailability)
        .filter(
            CoachAvailability.coach_id == coach_id,
            CoachAvailability.is_active.is_(True),
            CoachAvailability.is_booked.is_(False),
            CoachAvailability.start_time > now,
        )
        .order_by(CoachAvailability.start_time.asc())
        .limit(50)
        .all()
    )
    reviews = (
        db.query(CoachReview)
        .filter(CoachReview.coach_id == coach_id)
        .order_by(CoachReview.created_at.desc())
        .limit(20)
        .all()
    )
    student_map = {}
    if reviews:
        reviewer_ids = [r.student_id for r in reviews]
        for u in db.query(User).filter(User.id.in_(reviewer_ids)).all():
            student_map[u.id] = u.full_name

    return {
        "coach": _serialize_coach(coach, coach.coach_profile),
        "available_slots": [
            {
                "id": s.id,
                "start_time": ensure_utc(s.start_time),
                "end_time": ensure_utc(s.end_time),
                "notes": s.notes,
            }
            for s in slots
        ],
        "reviews": [
            {
                "id": r.id,
                "student_name": student_map.get(r.student_id, "Student"),
                "rating": r.rating,
                "review_text": r.review_text,
                "created_at": ensure_utc(r.created_at),
            }
            for r in reviews
        ],
    }
