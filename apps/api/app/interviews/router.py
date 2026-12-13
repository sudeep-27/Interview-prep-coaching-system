"""Self-practice and coach-led mock interview endpoints (strictly deterministic, no AI)."""

import random
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.bookings.models import CoachingBooking
from app.companies.models import CompanyQuestion
from app.core.database import get_db
from app.core.dependencies import get_current_user, require_coach_or_admin, require_student
from app.core.exceptions import AppError, ForbiddenError, NotFoundError
from app.interviews.models import MockInterview, MockInterviewAnswer, MockInterviewQuestion
from app.notifications.service import ensure_utc, record_activity_and_xp
from app.questions.models import Category, Question
from app.questions.router import serialize_question
from app.users.models import User

router = APIRouter(prefix="/interviews", tags=["Mock Interviews"])


class StartSelfMockRequest(BaseModel):
    interview_type: str = Field(
        default="technical", pattern="^(technical|hr|behavioural|mixed)$"
    )
    target_job_role_id: Optional[int] = None
    target_company_id: Optional[int] = None
    difficulty: Optional[str] = Field(default=None, pattern="^(easy|medium|hard)$")
    question_count: int = Field(default=5, ge=2, le=15)
    duration_minutes: int = Field(default=30, ge=10, le=120)


class CoachMockSessionRequest(BaseModel):
    booking_id: int
    interview_type: str = Field(
        default="technical", pattern="^(technical|hr|behavioural|mixed)$"
    )
    question_ids: list[int] = Field(..., min_length=1, max_length=20)
    duration_minutes: int = Field(default=45, ge=15, le=120)


class MockAnswerSubmitRequest(BaseModel):
    mock_interview_question_id: int
    answer_text: str = Field(..., min_length=1, max_length=10000)
    time_spent_seconds: int = Field(default=0, ge=0, le=7200)
    self_rating: Optional[int] = Field(default=None, ge=1, le=5)
    request_coach_evaluation: bool = False


class CompleteMockRequest(BaseModel):
    self_evaluation_checklist: dict[str, bool] = Field(default_factory=dict)
    self_notes: Optional[str] = Field(default=None, max_length=3000)


def _serialize_mock(db: Session, mock: MockInterview, reveal_solutions: bool) -> dict:
    q_ids = [mq.question_id for mq in mock.questions]
    questions = (
        db.query(Question)
        .options(
            joinedload(Question.category),
            joinedload(Question.topic),
            joinedload(Question.options),
            joinedload(Question.tags),
        )
        .filter(Question.id.in_(q_ids or [-1]))
        .all()
    )
    q_map = {q.id: q for q in questions}

    items = []
    for mq in mock.questions:
        q = q_map.get(mq.question_id)
        if not q:
            continue
        q_data = serialize_question(q, include_answers=reveal_solutions)
        q_data["mock_interview_question_id"] = mq.id
        q_data["question_order"] = mq.question_order
        q_data["answer"] = (
            {
                "id": mq.answer.id,
                "answer_text": mq.answer.answer_text,
                "time_spent_seconds": mq.answer.time_spent_seconds,
                "self_rating": mq.answer.self_rating,
                "evaluation_status": mq.answer.evaluation_status,
            }
            if mq.answer
            else None
        )
        items.append(q_data)

    return {
        "id": mock.id,
        "student_id": mock.student_id,
        "coach_id": mock.coach_id,
        "booking_id": mock.booking_id,
        "mode": mock.mode,
        "interview_type": mock.interview_type,
        "difficulty": mock.difficulty,
        "duration_minutes": mock.duration_minutes,
        "status": mock.status,
        "started_at": ensure_utc(mock.started_at),
        "completed_at": ensure_utc(mock.completed_at),
        "self_evaluation_checklist": mock.self_evaluation_checklist,
        "self_notes": mock.self_notes,
        "evaluation_id": mock.evaluation.id if mock.evaluation else None,
        "questions": items,
    }


@router.post("/self-practice", status_code=status.HTTP_201_CREATED)
def start_self_practice_mock(
    payload: StartSelfMockRequest,
    student_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Generate a deterministic self-practice mock interview from predefined question banks."""
    query = db.query(Question).join(Category, Question.category_id == Category.id).filter(
        Question.status == "published",
        Question.question_type.notin_(["coding", "sql"]),
    )
    if payload.interview_type == "technical":
        query = query.filter(Category.domain_type == "technical")
    elif payload.interview_type in {"hr", "behavioural"}:
        query = query.filter(Category.domain_type == "hr")

    if payload.difficulty:
        query = query.filter(Question.difficulty == payload.difficulty)
    if payload.target_company_id:
        company_q_ids = [
            cq[0]
            for cq in db.query(CompanyQuestion.question_id)
            .filter(CompanyQuestion.company_id == payload.target_company_id)
            .all()
        ]
        if company_q_ids:
            query = query.filter(Question.id.in_(company_q_ids))

    candidates = query.all()
    if not candidates:
        # Fallback within interview_type without company filter if strict intersection was empty
        candidates = (
            db.query(Question)
            .filter(Question.status == "published", Question.question_type.notin_(["coding", "sql"]))
            .all()
        )
    if not candidates:
        raise AppError("No questions available to generate mock interview", status_code=404)

    random.shuffle(candidates)
    selected = candidates[: payload.question_count]

    mock = MockInterview(
        student_id=student_user.id,
        mode="self_practice",
        interview_type=payload.interview_type,
        target_job_role_id=payload.target_job_role_id,
        target_company_id=payload.target_company_id,
        difficulty=payload.difficulty or "mixed",
        duration_minutes=payload.duration_minutes,
        status="in_progress",
        started_at=datetime.now(timezone.utc),
    )
    db.add(mock)
    db.flush()

    for idx, q in enumerate(selected):
        db.add(
            MockInterviewQuestion(
                mock_interview_id=mock.id,
                question_id=q.id,
                question_order=idx + 1,
            )
        )
    db.commit()
    mock = (
        db.query(MockInterview)
        .options(joinedload(MockInterview.questions).joinedload(MockInterviewQuestion.answer), joinedload(MockInterview.evaluation))
        .filter(MockInterview.id == mock.id)
        .one()
    )
    return _serialize_mock(db, mock, reveal_solutions=False)


@router.post("/coach-session", status_code=status.HTTP_201_CREATED)
def start_coach_led_mock(
    payload: CoachMockSessionRequest,
    coach_user: User = Depends(require_coach_or_admin),
    db: Session = Depends(get_db),
):
    """Create or attach a structured mock interview question set to a confirmed coaching booking."""
    booking = db.query(CoachingBooking).filter(CoachingBooking.id == payload.booking_id).first()
    if not booking:
        raise NotFoundError("Coaching booking not found")
    role_name = coach_user.role.name if coach_user.role else "coach"
    if role_name == "coach" and booking.coach_id != coach_user.id:
        raise ForbiddenError("You can only create mock sessions for your own bookings")

    mock = MockInterview(
        student_id=booking.student_id,
        coach_id=booking.coach_id,
        booking_id=booking.id,
        mode="coach_led",
        interview_type=payload.interview_type,
        difficulty="mixed",
        duration_minutes=payload.duration_minutes,
        status="in_progress",
        started_at=datetime.now(timezone.utc),
    )
    db.add(mock)
    db.flush()
    for idx, qid in enumerate(payload.question_ids):
        db.add(
            MockInterviewQuestion(
                mock_interview_id=mock.id,
                question_id=qid,
                question_order=idx + 1,
            )
        )
    db.commit()
    mock = (
        db.query(MockInterview)
        .options(joinedload(MockInterview.questions).joinedload(MockInterviewQuestion.answer), joinedload(MockInterview.evaluation))
        .filter(MockInterview.id == mock.id)
        .one()
    )
    return _serialize_mock(db, mock, reveal_solutions=True)


@router.get("")
def list_mock_interviews(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List mock interviews visible to the current user."""
    role_name = current_user.role.name if current_user.role else "student"
    query = db.query(MockInterview).options(
        joinedload(MockInterview.questions),
        joinedload(MockInterview.evaluation),
    )
    if role_name == "student":
        query = query.filter(MockInterview.student_id == current_user.id)
    elif role_name == "coach":
        query = query.filter(MockInterview.coach_id == current_user.id)

    rows = query.order_by(MockInterview.started_at.desc()).limit(50).all()
    return {
        "items": [
            {
                "id": m.id,
                "mode": m.mode,
                "interview_type": m.interview_type,
                "difficulty": m.difficulty,
                "duration_minutes": m.duration_minutes,
                "status": m.status,
                "question_count": len(m.questions),
                "started_at": ensure_utc(m.started_at),
                "completed_at": ensure_utc(m.completed_at),
                "evaluation_id": m.evaluation.id if m.evaluation else None,
                "overall_score": float(m.evaluation.overall_score) if m.evaluation else None,
            }
            for m in rows
        ]
    }


@router.get("/{mock_id}")
def get_mock_interview(
    mock_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve a mock interview session; reveals reference answers only after completion."""
    mock = (
        db.query(MockInterview)
        .options(
            joinedload(MockInterview.questions).joinedload(MockInterviewQuestion.answer),
            joinedload(MockInterview.evaluation),
        )
        .filter(MockInterview.id == mock_id)
        .first()
    )
    if not mock:
        raise NotFoundError("Mock interview not found")
    role_name = current_user.role.name if current_user.role else "student"
    if (
        mock.student_id != current_user.id
        and mock.coach_id != current_user.id
        and role_name != "admin"
    ):
        raise ForbiddenError("Not authorized to view this mock interview")

    reveal = mock.status in {"completed", "evaluated"} or role_name in {"coach", "admin"}
    return _serialize_mock(db, mock, reveal_solutions=reveal)


@router.post("/{mock_id}/answers")
def submit_mock_answer(
    mock_id: int,
    payload: MockAnswerSubmitRequest,
    student_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Save or update a student's answer during a mock interview (no fabricated AI scoring)."""
    mock = (
        db.query(MockInterview)
        .filter(MockInterview.id == mock_id, MockInterview.student_id == student_user.id)
        .first()
    )
    if not mock:
        raise NotFoundError("Mock interview not found")
    if mock.status in {"completed", "evaluated"}:
        raise AppError("Cannot modify answers after completing the mock interview")

    mq = (
        db.query(MockInterviewQuestion)
        .filter(
            MockInterviewQuestion.id == payload.mock_interview_question_id,
            MockInterviewQuestion.mock_interview_id == mock.id,
        )
        .first()
    )
    if not mq:
        raise NotFoundError("Mock interview question not found")

    eval_status = (
        "pending_coach_evaluation"
        if (payload.request_coach_evaluation or mock.mode == "coach_led")
        else "self_reviewed"
    )
    ans = (
        db.query(MockInterviewAnswer)
        .filter(MockInterviewAnswer.mock_interview_question_id == mq.id)
        .first()
    )
    if not ans:
        ans = MockInterviewAnswer(
            mock_interview_question_id=mq.id,
            student_id=student_user.id,
            answer_text=payload.answer_text.strip(),
        )
        db.add(ans)
    else:
        ans.answer_text = payload.answer_text.strip()

    ans.time_spent_seconds = payload.time_spent_seconds
    ans.self_rating = payload.self_rating
    ans.evaluation_status = eval_status
    db.commit()
    return {"message": "Answer recorded", "evaluation_status": eval_status}


@router.post("/{mock_id}/complete")
def complete_mock_interview(
    mock_id: int,
    payload: CompleteMockRequest,
    student_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Complete a self-practice mock interview, reveal reference answers, and award XP."""
    mock = (
        db.query(MockInterview)
        .options(
            joinedload(MockInterview.questions).joinedload(MockInterviewQuestion.answer),
            joinedload(MockInterview.evaluation),
        )
        .filter(MockInterview.id == mock_id, MockInterview.student_id == student_user.id)
        .first()
    )
    if not mock:
        raise NotFoundError("Mock interview not found")

    mock.status = "completed"
    mock.completed_at = datetime.now(timezone.utc)
    mock.self_evaluation_checklist = payload.self_evaluation_checklist
    mock.self_notes = payload.self_notes
    record_activity_and_xp(
        db,
        student_user,
        activity_type="mock_interview_completed",
        event_key=f"mock_self:{mock.id}",
        description=f"Completed {mock.interview_type} self-practice mock interview",
        xp_points=35,
    )
    db.commit()
    return _serialize_mock(db, mock, reveal_solutions=True)
