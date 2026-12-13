"""Structured coach interview evaluations, weighted scoring rubrics, and feedback."""

from typing import Optional

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.bookings.models import CoachingBooking
from app.core.database import get_db
from app.core.dependencies import get_current_user, require_admin, require_coach_or_admin
from app.core.exceptions import AppError, ConflictError, ForbiddenError, NotFoundError
from app.interviews.models import (
    CoachFeedback,
    EvaluationCriterion,
    InterviewEvaluation,
    MockInterview,
)
from app.notifications.service import create_notification, ensure_utc
from app.users.models import User

router = APIRouter(prefix="/evaluations", tags=["Evaluations & Feedback"])


class CriterionScoreInput(BaseModel):
    criterion_id: int
    score: float = Field(..., ge=0.0, le=100.0)
    comment: Optional[str] = Field(default=None, max_length=1000)


class CreateEvaluationRequest(BaseModel):
    student_id: int
    booking_id: Optional[int] = None
    mock_interview_id: Optional[int] = None
    criterion_scores: list[CriterionScoreInput] = Field(..., min_length=1)
    strengths: str = Field(..., min_length=5, max_length=3000)
    weaknesses: str = Field(..., min_length=5, max_length=3000)
    detailed_feedback: str = Field(..., min_length=10, max_length=5000)
    suggested_improvements: str = Field(..., min_length=5, max_length=3000)
    recommended_topics: list[str] = Field(default_factory=list)
    readiness_recommendation: str = Field(
        default="developing",
        pattern="^(interview_ready|almost_ready|developing|needs_foundation)$",
    )


class UpdateCriterionRequest(BaseModel):
    weight_percentage: float = Field(..., gt=0.0, le=100.0)
    max_score: int = Field(..., ge=1, le=100)
    is_active: bool = True


def _serialize_evaluation(db: Session, ev: InterviewEvaluation) -> dict:
    users = {
        u.id: u for u in db.query(User).filter(User.id.in_([ev.student_id, ev.coach_id])).all()
    }
    return {
        "id": ev.id,
        "student_id": ev.student_id,
        "student_name": users[ev.student_id].full_name if ev.student_id in users else "Student",
        "coach_id": ev.coach_id,
        "coach_name": users[ev.coach_id].full_name if ev.coach_id in users else "Coach",
        "booking_id": ev.booking_id,
        "mock_interview_id": ev.mock_interview_id,
        "overall_score": float(ev.overall_score),
        "strengths": ev.strengths,
        "weaknesses": ev.weaknesses,
        "detailed_feedback": ev.detailed_feedback,
        "suggested_improvements": ev.suggested_improvements,
        "recommended_topics": ev.recommended_topics or [],
        "readiness_recommendation": ev.readiness_recommendation,
        "created_at": ensure_utc(ev.created_at),
        "criterion_scores": [
            {
                "criterion_id": cf.criterion_id,
                "criterion_name": cf.criterion.name if cf.criterion else "Criterion",
                "score": float(cf.score),
                "max_score": cf.max_score,
                "weight_percentage": float(cf.weight_percentage),
                "comment": cf.comment,
            }
            for cf in ev.criterion_scores
        ],
    }


@router.get("/criteria")
def list_evaluation_criteria(db: Session = Depends(get_db)):
    """List active structured evaluation rubric criteria and weights."""
    rows = (
        db.query(EvaluationCriterion)
        .filter(EvaluationCriterion.is_active.is_(True))
        .order_by(EvaluationCriterion.display_order.asc())
        .all()
    )
    return {
        "items": [
            {
                "id": c.id,
                "name": c.name,
                "slug": c.slug,
                "description": c.description,
                "weight_percentage": float(c.weight_percentage),
                "max_score": c.max_score,
            }
            for c in rows
        ]
    }


@router.put("/criteria/{criterion_id}")
def update_evaluation_criterion(
    criterion_id: int,
    payload: UpdateCriterionRequest,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin endpoint to adjust scoring rubric weights."""
    crit = db.query(EvaluationCriterion).filter(EvaluationCriterion.id == criterion_id).first()
    if not crit:
        raise NotFoundError("Evaluation criterion not found")
    crit.weight_percentage = payload.weight_percentage
    crit.max_score = payload.max_score
    crit.is_active = payload.is_active
    db.commit()
    return {"id": crit.id, "weight_percentage": float(crit.weight_percentage)}


@router.post("", status_code=status.HTTP_201_CREATED)
def submit_interview_evaluation(
    payload: CreateEvaluationRequest,
    coach_user: User = Depends(require_coach_or_admin),
    db: Session = Depends(get_db),
):
    """Submit a weighted coach interview evaluation report."""
    if payload.booking_id:
        booking = db.query(CoachingBooking).filter(CoachingBooking.id == payload.booking_id).first()
        if not booking:
            raise NotFoundError("Linked coaching booking not found")
        if booking.student_id != payload.student_id:
            raise AppError("Booking does not belong to the specified student")
        if coach_user.role.name == "coach" and booking.coach_id != coach_user.id:
            raise ForbiddenError("You can only evaluate sessions assigned to you")

    if payload.mock_interview_id:
        mock = db.query(MockInterview).filter(MockInterview.id == payload.mock_interview_id).first()
        if not mock:
            raise NotFoundError("Linked mock interview not found")
        if mock.evaluation:
            raise ConflictError("This mock interview has already been evaluated")

    criteria_map = {
        c.id: c
        for c in db.query(EvaluationCriterion)
        .filter(EvaluationCriterion.id.in_([cs.criterion_id for cs in payload.criterion_scores]))
        .all()
    }
    if len(criteria_map) != len({cs.criterion_id for cs in payload.criterion_scores}):
        raise AppError("One or more evaluation criteria are invalid")

    weighted_sum = 0.0
    total_weight = 0.0
    for cs in payload.criterion_scores:
        crit = criteria_map[cs.criterion_id]
        if cs.score > crit.max_score:
            raise AppError(f"Score for '{crit.name}' exceeds max score {crit.max_score}")
        ratio = cs.score / crit.max_score
        w = float(crit.weight_percentage)
        weighted_sum += ratio * w
        total_weight += w

    overall_score = round((weighted_sum / total_weight) * 100.0, 2) if total_weight > 0 else 0.0

    ev = InterviewEvaluation(
        mock_interview_id=payload.mock_interview_id,
        booking_id=payload.booking_id,
        student_id=payload.student_id,
        coach_id=coach_user.id,
        overall_score=overall_score,
        strengths=payload.strengths.strip(),
        weaknesses=payload.weaknesses.strip(),
        detailed_feedback=payload.detailed_feedback.strip(),
        suggested_improvements=payload.suggested_improvements.strip(),
        recommended_topics=payload.recommended_topics,
        readiness_recommendation=payload.readiness_recommendation,
    )
    db.add(ev)
    db.flush()

    for cs in payload.criterion_scores:
        crit = criteria_map[cs.criterion_id]
        db.add(
            CoachFeedback(
                evaluation_id=ev.id,
                criterion_id=crit.id,
                score=cs.score,
                max_score=crit.max_score,
                weight_percentage=float(crit.weight_percentage),
                comment=cs.comment,
            )
        )

    if payload.mock_interview_id:
        mock = db.query(MockInterview).filter(MockInterview.id == payload.mock_interview_id).first()
        if mock:
            mock.status = "evaluated"

    create_notification(
        db,
        payload.student_id,
        category="feedback",
        title="New Interview Evaluation Available",
        message=f"{coach_user.full_name} published your interview evaluation (Overall Score: {overall_score}%).",
        action_url="/student/feedback",
        dedupe_key=f"evaluation:{ev.id}",
    )
    db.commit()
    ev = (
        db.query(InterviewEvaluation)
        .options(joinedload(InterviewEvaluation.criterion_scores).joinedload(CoachFeedback.criterion))
        .filter(InterviewEvaluation.id == ev.id)
        .one()
    )
    return _serialize_evaluation(db, ev)


@router.get("")
def list_evaluations(
    student_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List evaluations scoped by role."""
    role_name = current_user.role.name if current_user.role else "student"
    query = db.query(InterviewEvaluation).options(
        joinedload(InterviewEvaluation.criterion_scores).joinedload(CoachFeedback.criterion)
    )
    if role_name == "student":
        query = query.filter(InterviewEvaluation.student_id == current_user.id)
    elif role_name == "coach":
        query = query.filter(InterviewEvaluation.coach_id == current_user.id)
        if student_id:
            query = query.filter(InterviewEvaluation.student_id == student_id)
    elif student_id:
        query = query.filter(InterviewEvaluation.student_id == student_id)

    rows = query.order_by(InterviewEvaluation.created_at.desc()).limit(50).all()
    return {"items": [_serialize_evaluation(db, ev) for ev in rows]}


@router.get("/{evaluation_id}")
def get_evaluation_detail(
    evaluation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve a single structured interview evaluation with ownership enforcement."""
    ev = (
        db.query(InterviewEvaluation)
        .options(joinedload(InterviewEvaluation.criterion_scores).joinedload(CoachFeedback.criterion))
        .filter(InterviewEvaluation.id == evaluation_id)
        .first()
    )
    if not ev:
        raise NotFoundError("Interview evaluation not found")
    role_name = current_user.role.name if current_user.role else "student"
    if ev.student_id != current_user.id and ev.coach_id != current_user.id and role_name != "admin":
        raise ForbiddenError("You are not authorized to view this evaluation")
    return _serialize_evaluation(db, ev)
