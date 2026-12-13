"""Interactive practice sessions, deterministic answer grading, history, and revision queue."""

import random
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.companies.models import CompanyQuestion
from app.core.database import get_db
from app.core.dependencies import require_student
from app.core.exceptions import AppError, NotFoundError
from app.core.pagination import build_paginated
from app.notifications.service import ensure_utc, record_activity_and_xp
from app.questions.models import (
    Bookmark,
    Category,
    PracticeSession,
    Question,
    QuestionAttempt,
)
from app.questions.router import serialize_question
from app.users.models import User

router = APIRouter(prefix="/practice", tags=["Practice"])


class StartPracticeSessionRequest(BaseModel):
    mode: str = Field(
        default="topic",
        pattern="^(topic|difficulty|random|company|job_role|incorrect|bookmarked|unattempted|custom)$",
    )
    title: Optional[str] = Field(default=None, max_length=200)
    category_id: Optional[int] = None
    topic_id: Optional[int] = None
    difficulty: Optional[str] = None
    question_type: Optional[str] = None
    company_id: Optional[int] = None
    job_role: Optional[str] = None
    question_count: int = Field(default=10, ge=1, le=50)
    hide_answers_until_submit: bool = True


class SubmitPracticeAttemptRequest(BaseModel):
    question_id: int
    practice_session_id: Optional[int] = None
    selected_option_ids: list[int] = Field(default_factory=list)
    submitted_text: Optional[str] = None
    time_taken_seconds: int = Field(default=0, ge=0, le=7200)


def evaluate_question_response(
    q: Question,
    selected_option_ids: list[int],
    submitted_text: Optional[str],
    marks_override: float | None = None,
) -> tuple[Optional[bool], float, str]:
    """Deterministically grade objective/short answers; mark descriptive/behavioural for self/coach review."""
    max_marks = float(marks_override if marks_override is not None else q.max_marks)
    qtype = q.question_type

    if qtype in {"mcq", "msq", "true_false"}:
        correct_ids = {opt.id for opt in q.options if opt.is_correct}
        chosen_ids = set(selected_option_ids)
        if not chosen_ids:
            return False, 0.0, "auto_graded"
        is_correct = chosen_ids == correct_ids
        return is_correct, (max_marks if is_correct else 0.0), "auto_graded"

    if qtype == "short_answer":
        text = (submitted_text or "").strip().lower()
        if not text:
            return False, 0.0, "auto_graded"
        exact = (q.correct_answer_text or "").strip().lower()
        keywords = [k.strip().lower() for k in (q.accepted_keywords or []) if k.strip()]
        is_correct = False
        if exact and text == exact:
            is_correct = True
        elif keywords and all(k in text for k in keywords):
            is_correct = True
        return is_correct, (max_marks if is_correct else 0.0), "auto_graded"

    # descriptive, behavioural, coding/sql text inside general practice
    return None, 0.0, "self_reviewed"


@router.post("/sessions", status_code=status.HTTP_201_CREATED)
def start_practice_session(
    payload: StartPracticeSessionRequest,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Create a deterministic practice session filtered by mode and preferences."""
    query = db.query(Question).filter(
        Question.status == "published",
        Question.question_type.notin_(["coding", "sql"]),
    )
    if payload.category_id:
        query = query.filter(Question.category_id == payload.category_id)
    if payload.topic_id:
        query = query.filter(Question.topic_id == payload.topic_id)
    if payload.difficulty:
        query = query.filter(Question.difficulty == payload.difficulty)
    if payload.question_type:
        query = query.filter(Question.question_type == payload.question_type)
    if payload.company_id:
        query = query.join(CompanyQuestion, CompanyQuestion.question_id == Question.id).filter(
            CompanyQuestion.company_id == payload.company_id
        )

    if payload.mode == "bookmarked":
        bm_ids = [
            b[0]
            for b in db.query(Bookmark.question_id)
            .filter(Bookmark.user_id == current_user.id)
            .all()
        ]
        query = query.filter(Question.id.in_(bm_ids or [-1]))
    elif payload.mode == "incorrect":
        inc_ids = [
            a[0]
            for a in db.query(QuestionAttempt.question_id)
            .filter(QuestionAttempt.student_id == current_user.id, QuestionAttempt.is_correct.is_(False))
            .distinct()
            .all()
        ]
        query = query.filter(Question.id.in_(inc_ids or [-1]))
    elif payload.mode == "unattempted":
        att_ids = [
            a[0]
            for a in db.query(QuestionAttempt.question_id)
            .filter(QuestionAttempt.student_id == current_user.id)
            .distinct()
            .all()
        ]
        if att_ids:
            query = query.filter(Question.id.notin_(att_ids))

    candidates = query.all()
    if payload.job_role:
        jr = payload.job_role.strip().lower()
        candidates = [
            q for q in candidates if any(jr in str(t).lower() for t in (q.job_role_tags or []))
        ]

    if not candidates:
        raise AppError(
            "No published questions match the selected practice filters.",
            status_code=404,
            code="no_matching_questions",
        )

    random.shuffle(candidates)
    selected = candidates[: payload.question_count]
    q_ids = [q.id for q in selected]

    session = PracticeSession(
        student_id=current_user.id,
        mode=payload.mode,
        title=payload.title or f"{payload.mode.replace('_', ' ').title()} Practice",
        filters_json=payload.model_dump(exclude_none=True),
        question_ids=q_ids,
        hide_answers_until_submit=payload.hide_answers_until_submit,
        total_questions=len(q_ids),
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    return get_practice_session(session.id, current_user=current_user, db=db)


@router.get("/sessions/{session_id}")
def get_practice_session(
    session_id: int,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Return practice session questions (hiding answers for unattempted questions)."""
    session = (
        db.query(PracticeSession)
        .filter(PracticeSession.id == session_id, PracticeSession.student_id == current_user.id)
        .first()
    )
    if not session:
        raise NotFoundError("Practice session not found")

    q_ids = session.question_ids or []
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
    attempts = (
        db.query(QuestionAttempt)
        .filter(QuestionAttempt.practice_session_id == session.id)
        .order_by(QuestionAttempt.submitted_at.asc())
        .all()
    )
    attempt_by_q = {a.question_id: a for a in attempts}
    bookmarked_ids = {
        b[0]
        for b in db.query(Bookmark.question_id).filter(Bookmark.user_id == current_user.id).all()
    }

    ordered_questions = []
    for qid in q_ids:
        q = q_map.get(qid)
        if not q:
            continue
        attempt = attempt_by_q.get(qid)
        reveal = attempt is not None or not session.hide_answers_until_submit
        q_dict = serialize_question(q, include_answers=reveal, bookmarked_ids=bookmarked_ids)
        q_dict["attempt"] = (
            {
                "id": attempt.id,
                "selected_option_ids": attempt.selected_option_ids,
                "submitted_text": attempt.submitted_text,
                "is_correct": attempt.is_correct,
                "marks_awarded": float(attempt.marks_awarded),
                "evaluation_status": attempt.evaluation_status,
                "submitted_at": ensure_utc(attempt.submitted_at),
            }
            if attempt
            else None
        )
        ordered_questions.append(q_dict)

    return {
        "id": session.id,
        "mode": session.mode,
        "title": session.title,
        "status": session.status,
        "total_questions": session.total_questions,
        "attempted_count": session.attempted_count,
        "correct_count": session.correct_count,
        "created_at": ensure_utc(session.created_at),
        "completed_at": ensure_utc(session.completed_at),
        "questions": ordered_questions,
    }


@router.post("/attempt")
def submit_practice_attempt(
    payload: SubmitPracticeAttemptRequest,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Submit an answer for a practice question, persist attempt, and reveal explanation."""
    q = (
        db.query(Question)
        .options(
            joinedload(Question.category),
            joinedload(Question.topic),
            joinedload(Question.options),
            joinedload(Question.tags),
        )
        .filter(Question.id == payload.question_id, Question.status == "published")
        .first()
    )
    if not q:
        raise NotFoundError("Question not found")

    session = None
    if payload.practice_session_id is not None:
        session = (
            db.query(PracticeSession)
            .filter(
                PracticeSession.id == payload.practice_session_id,
                PracticeSession.student_id == current_user.id,
            )
            .first()
        )
        if not session:
            raise NotFoundError("Practice session not found")

    is_correct, marks_awarded, eval_status = evaluate_question_response(
        q, payload.selected_option_ids, payload.submitted_text
    )
    now = datetime.now(timezone.utc)
    attempt = QuestionAttempt(
        student_id=current_user.id,
        question_id=q.id,
        practice_session_id=session.id if session else None,
        selected_option_ids=payload.selected_option_ids,
        submitted_text=payload.submitted_text,
        is_correct=is_correct,
        marks_awarded=marks_awarded,
        time_taken_seconds=payload.time_taken_seconds,
        evaluation_status=eval_status,
        submitted_at=now,
    )
    db.add(attempt)
    db.flush()

    if session:
        session_attempts = (
            db.query(QuestionAttempt)
            .filter(QuestionAttempt.practice_session_id == session.id)
            .all()
        )
        unique_attempted = {a.question_id: a for a in session_attempts}
        session.attempted_count = len(unique_attempted)
        session.correct_count = sum(1 for a in unique_attempted.values() if a.is_correct is True)
        if session.attempted_count >= session.total_questions and session.status != "completed":
            session.status = "completed"
            session.completed_at = now
            record_activity_and_xp(
                db,
                current_user,
                activity_type="practice_session_completed",
                event_key=f"practice_session:{session.id}",
                description=f"Completed practice session: {session.title}",
                xp_points=25,
            )

    if is_correct:
        record_activity_and_xp(
            db,
            current_user,
            activity_type="question_solved",
            event_key=f"question_solved:{q.id}",
            description=f"Solved question: {q.title}",
            xp_points=10,
        )
    else:
        record_activity_and_xp(
            db,
            current_user,
            activity_type="question_attempted",
            event_key=f"question_attempted:{q.id}",
            description=f"Practised question: {q.title}",
            xp_points=3,
        )

    db.commit()
    return {
        "attempt_id": attempt.id,
        "question_id": q.id,
        "is_correct": is_correct,
        "marks_awarded": float(marks_awarded),
        "evaluation_status": eval_status,
        "submitted_at": now,
        "question_review": serialize_question(q, include_answers=True),
    }


@router.get("/history")
def get_practice_history(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=15, ge=1, le=100),
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Return student's practice sessions and recent individual attempts."""
    sessions_q = (
        db.query(PracticeSession)
        .filter(PracticeSession.student_id == current_user.id)
        .order_by(PracticeSession.created_at.desc())
    )
    total = sessions_q.count()
    rows = sessions_q.offset((page - 1) * page_size).limit(page_size).all()
    items = [
        {
            "id": s.id,
            "mode": s.mode,
            "title": s.title,
            "total_questions": s.total_questions,
            "attempted_count": s.attempted_count,
            "correct_count": s.correct_count,
            "status": s.status,
            "created_at": ensure_utc(s.created_at),
            "completed_at": ensure_utc(s.completed_at),
        }
        for s in rows
    ]
    return build_paginated(items, total, page, page_size)


@router.get("/revision-queue")
def get_revision_queue(
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Return questions the student most recently answered incorrectly and has not yet mastered."""
    attempts = (
        db.query(QuestionAttempt)
        .filter(QuestionAttempt.student_id == current_user.id)
        .order_by(QuestionAttempt.submitted_at.desc())
        .all()
    )
    latest_by_q: dict[int, QuestionAttempt] = {}
    wrong_counts: dict[int, int] = {}
    for att in attempts:
        if att.question_id not in latest_by_q:
            latest_by_q[att.question_id] = att
        if att.is_correct is False:
            wrong_counts[att.question_id] = wrong_counts.get(att.question_id, 0) + 1

    revision_q_ids = [
        qid for qid, att in latest_by_q.items() if att.is_correct is False
    ]
    if not revision_q_ids:
        return {"items": [], "total": 0}

    questions = (
        db.query(Question)
        .options(
            joinedload(Question.category),
            joinedload(Question.topic),
            joinedload(Question.options),
            joinedload(Question.tags),
        )
        .filter(Question.id.in_(revision_q_ids), Question.status == "published")
        .all()
    )
    items = []
    for q in questions:
        data = serialize_question(q, include_answers=True)
        data["incorrect_attempts"] = wrong_counts.get(q.id, 1)
        data["last_attempted_at"] = ensure_utc(latest_by_q[q.id].submitted_at)
        items.append(data)
    items.sort(key=lambda x: x["incorrect_attempts"], reverse=True)
    return {"items": items, "total": len(items)}
