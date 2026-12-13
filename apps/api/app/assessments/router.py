"""Timed assessment engine: templates, server-timed attempts, auto-save, scoring, and results."""

import random
import re
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.assessments.models import (
    Assessment,
    AssessmentAnswer,
    AssessmentAttempt,
    AssessmentQuestion,
    AssessmentResult,
)
from app.core.database import get_db
from app.core.dependencies import get_current_user, require_admin, require_student
from app.core.exceptions import AppError, ConflictError, ForbiddenError, NotFoundError
from app.core.pagination import build_paginated
from app.notifications.service import create_notification, ensure_utc, record_activity_and_xp, write_audit_log
from app.practice.router import evaluate_question_response
from app.questions.models import Category, Question
from app.questions.router import serialize_question
from app.users.models import User

router = APIRouter(prefix="/assessments", tags=["Assessments"])


class AssessmentQuestionItem(BaseModel):
    question_id: int
    marks: float = Field(default=1.0, ge=0.5, le=100.0)
    question_order: int = 0


class AssessmentCreateUpdate(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    description: str = Field(..., min_length=5)
    assessment_type: str = Field(
        default="technical",
        pattern="^(technical|aptitude|hr|subject|company|full_length|custom)$",
    )
    category_id: Optional[int] = None
    company_id: Optional[int] = None
    job_role_id: Optional[int] = None
    difficulty: str = Field(default="medium", pattern="^(easy|medium|hard)$")
    duration_minutes: int = Field(default=30, ge=5, le=240)
    passing_marks: float = Field(default=1.0, ge=0.0)
    negative_marking_ratio: float = Field(default=0.0, ge=0.0, le=1.0)
    max_attempts: int = Field(default=3, ge=1, le=20)
    shuffle_questions: bool = True
    release_answers_after_submit: bool = True
    status: str = Field(default="published", pattern="^(draft|published|archived)$")
    questions: list[AssessmentQuestionItem] = Field(..., min_length=1)


class SaveAssessmentAnswerRequest(BaseModel):
    question_id: int
    selected_option_ids: list[int] = Field(default_factory=list)
    submitted_text: Optional[str] = None
    is_marked_for_review: bool = False
    is_skipped: bool = False


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "assessment"


def _finalize_attempt(
    db: Session,
    attempt: AssessmentAttempt,
    assessment: Assessment,
    submission_mode: str,
) -> AssessmentResult:
    """Grade all saved answers inside a transaction and persist AssessmentResult."""
    now = datetime.now(timezone.utc)
    if attempt.status in {"submitted", "auto_submitted"}:
        if attempt.result:
            return attempt.result
        raise ConflictError("Assessment attempt has already been submitted", code="already_submitted")

    aq_rows = (
        db.query(AssessmentQuestion)
        .filter(AssessmentQuestion.assessment_id == assessment.id)
        .all()
    )
    aq_map = {aq.question_id: aq for aq in aq_rows}
    q_ids = attempt.question_order_ids or [aq.question_id for aq in aq_rows]
    questions = (
        db.query(Question)
        .options(joinedload(Question.topic), joinedload(Question.options))
        .filter(Question.id.in_(q_ids or [-1]))
        .all()
    )
    q_map = {q.id: q for q in questions}

    saved_answers = (
        db.query(AssessmentAnswer)
        .filter(AssessmentAnswer.attempt_id == attempt.id)
        .all()
    )
    ans_map = {a.question_id: a for a in saved_answers}

    total_questions = len(q_ids)
    attempted_questions = 0
    correct_count = 0
    incorrect_count = 0
    unanswered_count = 0
    score_obtained = 0.0
    max_score = 0.0
    neg_ratio = float(assessment.negative_marking_ratio or 0.0)

    topic_stats: dict[int, dict] = {}

    for qid in q_ids:
        q = q_map.get(qid)
        if not q:
            continue
        q_marks = float(aq_map[qid].marks) if qid in aq_map else float(q.max_marks)
        max_score += q_marks
        t_id = q.topic_id
        t_name = q.topic.name if q.topic else "General"
        if t_id not in topic_stats:
            topic_stats[t_id] = {
                "topic_id": t_id,
                "topic_name": t_name,
                "total": 0,
                "correct": 0,
                "score_obtained": 0.0,
                "max_score": 0.0,
            }
        topic_stats[t_id]["total"] += 1
        topic_stats[t_id]["max_score"] += q_marks

        ans = ans_map.get(qid)
        has_response = bool(
            ans
            and not ans.is_skipped
            and ((ans.selected_option_ids and len(ans.selected_option_ids) > 0) or (ans.submitted_text and ans.submitted_text.strip()))
        )
        if not has_response:
            unanswered_count += 1
            if ans:
                ans.is_correct = None
                ans.marks_awarded = 0.0
            continue

        attempted_questions += 1
        is_correct, awarded, _eval_mode = evaluate_question_response(
            q,
            ans.selected_option_ids or [],
            ans.submitted_text,
            marks_override=q_marks,
        )
        if is_correct is True:
            correct_count += 1
            score_obtained += awarded
            ans.is_correct = True
            ans.marks_awarded = awarded
            topic_stats[t_id]["correct"] += 1
            topic_stats[t_id]["score_obtained"] += awarded
        elif is_correct is False:
            incorrect_count += 1
            penalty = round(q_marks * neg_ratio, 2)
            net_marks = -penalty
            score_obtained += net_marks
            ans.is_correct = False
            ans.marks_awarded = net_marks
            topic_stats[t_id]["score_obtained"] += net_marks
        else:
            # Non-objective question inside an assessment
            ans.is_correct = None
            ans.marks_awarded = 0.0

    score_obtained = round(max(0.0, score_obtained), 2)
    max_score = round(max_score, 2)
    percentage = round((score_obtained / max_score) * 100.0, 2) if max_score > 0 else 0.0
    passed = score_obtained >= float(assessment.passing_marks)

    started_utc = ensure_utc(attempt.started_at) or now
    expires_utc = ensure_utc(attempt.expires_at) or now
    effective_end = min(now, expires_utc) if submission_mode == "auto_expired" else now
    time_taken = max(0, int((effective_end - started_utc).total_seconds()))

    topic_breakdown = []
    for entry in topic_stats.values():
        m = entry["max_score"]
        acc = round((entry["correct"] / entry["total"]) * 100.0, 2) if entry["total"] else 0.0
        topic_breakdown.append(
            {
                "topic_id": entry["topic_id"],
                "topic_name": entry["topic_name"],
                "total": entry["total"],
                "correct": entry["correct"],
                "accuracy": acc,
                "score_obtained": round(max(0.0, entry["score_obtained"]), 2),
                "max_score": round(m, 2),
            }
        )

    attempt.submitted_at = effective_end
    attempt.status = "auto_submitted" if submission_mode == "auto_expired" else "submitted"
    attempt.submission_mode = submission_mode

    result = AssessmentResult(
        attempt_id=attempt.id,
        student_id=attempt.student_id,
        assessment_id=assessment.id,
        total_questions=total_questions,
        attempted_questions=attempted_questions,
        correct_count=correct_count,
        incorrect_count=incorrect_count,
        unanswered_count=unanswered_count,
        score_obtained=score_obtained,
        max_score=max_score,
        percentage=percentage,
        passed=passed,
        time_taken_seconds=time_taken,
        topic_breakdown=topic_breakdown,
    )
    db.add(result)
    db.flush()

    student = db.query(User).filter(User.id == attempt.student_id).first()
    if student:
        record_activity_and_xp(
            db,
            student,
            activity_type="assessment_completed",
            event_key=f"assessment_attempt:{attempt.id}",
            description=f"Completed assessment '{assessment.title}' ({percentage}%)",
            xp_points=50 if passed else 20,
            metadata={"assessment_id": assessment.id, "percentage": percentage},
        )
        create_notification(
            db,
            student.id,
            category="study",
            title=f"Assessment Result Ready: {assessment.title}",
            message=f"You scored {score_obtained}/{max_score} ({percentage}%) — {'Passed' if passed else 'Needs Review'}.",
            action_url=f"/student/assessments/results/{attempt.id}",
            dedupe_key=f"assessment_result:{attempt.id}",
        )
    return result


@router.get("")
def list_assessments(
    search: Optional[str] = Query(default=None, max_length=150),
    assessment_type: Optional[str] = None,
    category_id: Optional[int] = None,
    company_id: Optional[int] = None,
    job_role_id: Optional[int] = None,
    difficulty: Optional[str] = None,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List assessments with attempt count metadata for the current student."""
    role_name = current_user.role.name if current_user.role else "student"
    is_staff = role_name in {"admin", "coach"}
    query = db.query(Assessment).options(joinedload(Assessment.assessment_questions))

    if is_staff and status_filter:
        query = query.filter(Assessment.status == status_filter)
    elif not is_staff:
        query = query.filter(Assessment.status == "published")

    if assessment_type:
        query = query.filter(Assessment.assessment_type == assessment_type)
    if category_id:
        query = query.filter(Assessment.category_id == category_id)
    if company_id:
        query = query.filter(Assessment.company_id == company_id)
    if job_role_id:
        query = query.filter(Assessment.job_role_id == job_role_id)
    if difficulty:
        query = query.filter(Assessment.difficulty == difficulty)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(Assessment.title.ilike(pattern))

    total = query.count()
    rows = query.order_by(Assessment.id.desc()).offset((page - 1) * page_size).limit(page_size).all()

    attempts = (
        db.query(AssessmentAttempt)
        .filter(AssessmentAttempt.student_id == current_user.id)
        .all()
    )
    attempts_by_assmt: dict[int, list[AssessmentAttempt]] = {}
    for att in attempts:
        attempts_by_assmt.setdefault(att.assessment_id, []).append(att)

    items = []
    for a in rows:
        my_atts = attempts_by_assmt.get(a.id, [])
        active_att = next((x for x in my_atts if x.status == "in_progress"), None)
        items.append(
            {
                "id": a.id,
                "title": a.title,
                "slug": a.slug,
                "description": a.description,
                "assessment_type": a.assessment_type,
                "category_id": a.category_id,
                "company_id": a.company_id,
                "job_role_id": a.job_role_id,
                "difficulty": a.difficulty,
                "duration_minutes": a.duration_minutes,
                "total_marks": float(a.total_marks),
                "passing_marks": float(a.passing_marks),
                "negative_marking_ratio": float(a.negative_marking_ratio),
                "max_attempts": a.max_attempts,
                "question_count": len(a.assessment_questions),
                "status": a.status,
                "my_attempts_used": len(my_atts),
                "active_attempt_id": active_att.id if active_att else None,
            }
        )
    return build_paginated(items, total, page, page_size)


@router.get("/history/me")
def get_my_assessment_history(
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Return student's assessment attempt history and scores."""
    attempts = (
        db.query(AssessmentAttempt)
        .options(joinedload(AssessmentAttempt.result))
        .filter(AssessmentAttempt.student_id == current_user.id)
        .order_by(AssessmentAttempt.started_at.desc())
        .all()
    )
    assmt_ids = list({a.assessment_id for a in attempts})
    assmt_map = {
        a.id: a
        for a in db.query(Assessment).filter(Assessment.id.in_(assmt_ids or [-1])).all()
    }
    return {
        "items": [
            {
                "attempt_id": att.id,
                "assessment_id": att.assessment_id,
                "assessment_title": assmt_map[att.assessment_id].title if att.assessment_id in assmt_map else "Assessment",
                "assessment_type": assmt_map[att.assessment_id].assessment_type if att.assessment_id in assmt_map else "technical",
                "attempt_number": att.attempt_number,
                "status": att.status,
                "started_at": ensure_utc(att.started_at),
                "expires_at": ensure_utc(att.expires_at),
                "submitted_at": ensure_utc(att.submitted_at),
                "score_obtained": float(att.result.score_obtained) if att.result else None,
                "max_score": float(att.result.max_score) if att.result else None,
                "percentage": float(att.result.percentage) if att.result else None,
                "passed": att.result.passed if att.result else None,
            }
            for att in attempts
        ]
    }


@router.post("/{assessment_id}/start", status_code=status.HTTP_201_CREATED)
def start_assessment(
    assessment_id: int,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Start a new server-timed assessment attempt or resume an active unexpired attempt."""
    assessment = (
        db.query(Assessment)
        .options(joinedload(Assessment.assessment_questions))
        .filter(Assessment.id == assessment_id, Assessment.status == "published")
        .first()
    )
    if not assessment:
        raise NotFoundError("Assessment not found or not published")

    now = datetime.now(timezone.utc)
    existing_attempts = (
        db.query(AssessmentAttempt)
        .filter(
            AssessmentAttempt.assessment_id == assessment_id,
            AssessmentAttempt.student_id == current_user.id,
        )
        .order_by(AssessmentAttempt.attempt_number.asc())
        .all()
    )

    for att in existing_attempts:
        if att.status == "in_progress":
            exp = ensure_utc(att.expires_at) or now
            if exp <= now:
                _finalize_attempt(db, att, assessment, "auto_expired")
                db.commit()
            else:
                return get_attempt_state(att.id, current_user=current_user, db=db)

    if len(existing_attempts) >= assessment.max_attempts:
        raise ForbiddenError(
            f"Maximum attempt limit ({assessment.max_attempts}) reached for this assessment",
            code="attempt_limit_reached",
        )

    q_ids = [aq.question_id for aq in assessment.assessment_questions]
    if not q_ids:
        raise AppError("Assessment has no questions configured", status_code=400)
    if assessment.shuffle_questions:
        random.shuffle(q_ids)

    attempt = AssessmentAttempt(
        assessment_id=assessment.id,
        student_id=current_user.id,
        attempt_number=len(existing_attempts) + 1,
        question_order_ids=q_ids,
        started_at=now,
        expires_at=now + timedelta(minutes=assessment.duration_minutes),
        status="in_progress",
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)
    return get_attempt_state(attempt.id, current_user=current_user, db=db)


@router.get("/attempts/{attempt_id}")
def get_attempt_state(
    attempt_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Fetch assessment attempt state; auto-submits if expired and hides answers while active."""
    attempt = db.query(AssessmentAttempt).filter(AssessmentAttempt.id == attempt_id).first()
    if not attempt:
        raise NotFoundError("Assessment attempt not found")
    role_name = current_user.role.name if current_user.role else "student"
    if attempt.student_id != current_user.id and role_name != "admin":
        raise ForbiddenError("You are not authorized to access this assessment attempt")

    assessment = db.query(Assessment).filter(Assessment.id == attempt.assessment_id).one()
    now = datetime.now(timezone.utc)
    expires_utc = ensure_utc(attempt.expires_at) or now

    if attempt.status == "in_progress" and expires_utc <= now:
        _finalize_attempt(db, attempt, assessment, "auto_expired")
        db.commit()
        db.refresh(attempt)

    q_ids = attempt.question_order_ids or []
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
    aq_map = {
        aq.question_id: aq
        for aq in db.query(AssessmentQuestion)
        .filter(AssessmentQuestion.assessment_id == assessment.id)
        .all()
    }
    ans_map = {
        a.question_id: a
        for a in db.query(AssessmentAnswer).filter(AssessmentAnswer.attempt_id == attempt.id).all()
    }

    remaining_seconds = max(0, int((expires_utc - now).total_seconds())) if attempt.status == "in_progress" else 0
    ordered_questions = []
    for idx, qid in enumerate(q_ids):
        q = q_map.get(qid)
        if not q:
            continue
        q_dict = serialize_question(q, include_answers=False)
        q_dict["question_order"] = idx + 1
        q_dict["assessment_marks"] = float(aq_map[qid].marks) if qid in aq_map else float(q.max_marks)
        ans = ans_map.get(qid)
        q_dict["saved_answer"] = (
            {
                "selected_option_ids": ans.selected_option_ids,
                "submitted_text": ans.submitted_text,
                "is_marked_for_review": ans.is_marked_for_review,
                "is_skipped": ans.is_skipped,
            }
            if ans
            else None
        )
        ordered_questions.append(q_dict)

    return {
        "attempt_id": attempt.id,
        "assessment_id": assessment.id,
        "assessment_title": assessment.title,
        "duration_minutes": assessment.duration_minutes,
        "negative_marking_ratio": float(assessment.negative_marking_ratio),
        "status": attempt.status,
        "started_at": ensure_utc(attempt.started_at),
        "expires_at": expires_utc,
        "remaining_seconds": remaining_seconds,
        "questions": ordered_questions,
    }


@router.put("/attempts/{attempt_id}/answer")
def save_assessment_answer(
    attempt_id: int,
    payload: SaveAssessmentAnswerRequest,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Auto-save answer, skip, or mark-for-review state during an active attempt."""
    attempt = (
        db.query(AssessmentAttempt)
        .filter(AssessmentAttempt.id == attempt_id, AssessmentAttempt.student_id == current_user.id)
        .first()
    )
    if not attempt:
        raise NotFoundError("Assessment attempt not found")
    assessment = db.query(Assessment).filter(Assessment.id == attempt.assessment_id).one()
    now = datetime.now(timezone.utc)
    expires_utc = ensure_utc(attempt.expires_at) or now

    if attempt.status != "in_progress":
        raise ConflictError("Cannot modify answers after assessment submission", code="attempt_closed")
    if expires_utc <= now:
        _finalize_attempt(db, attempt, assessment, "auto_expired")
        db.commit()
        raise ConflictError("Assessment time has expired and your attempt was auto-submitted", code="attempt_expired")
    if payload.question_id not in (attempt.question_order_ids or []):
        raise AppError("Question does not belong to this assessment attempt", status_code=400)

    ans = (
        db.query(AssessmentAnswer)
        .filter(
            AssessmentAnswer.attempt_id == attempt.id,
            AssessmentAnswer.question_id == payload.question_id,
        )
        .first()
    )
    if not ans:
        ans = AssessmentAnswer(
            attempt_id=attempt.id,
            question_id=payload.question_id,
        )
        db.add(ans)

    ans.selected_option_ids = payload.selected_option_ids
    ans.submitted_text = payload.submitted_text
    ans.is_marked_for_review = payload.is_marked_for_review
    ans.is_skipped = payload.is_skipped
    db.commit()
    return {"message": "Answer saved", "question_id": payload.question_id}


@router.post("/attempts/{attempt_id}/submit")
def submit_assessment_attempt(
    attempt_id: int,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Atomically finalize and grade an assessment attempt."""
    attempt = (
        db.query(AssessmentAttempt)
        .filter(AssessmentAttempt.id == attempt_id, AssessmentAttempt.student_id == current_user.id)
        .with_for_update()
        .first()
    )
    if not attempt:
        raise NotFoundError("Assessment attempt not found")
    if attempt.status != "in_progress":
        raise ConflictError("Assessment attempt has already been submitted", code="already_submitted")

    assessment = db.query(Assessment).filter(Assessment.id == attempt.assessment_id).one()
    now = datetime.now(timezone.utc)
    expires_utc = ensure_utc(attempt.expires_at) or now
    mode = "auto_expired" if expires_utc <= now else "manual"

    result = _finalize_attempt(db, attempt, assessment, mode)
    db.commit()
    return get_attempt_result(attempt.id, current_user=current_user, db=db)


@router.get("/attempts/{attempt_id}/result")
def get_attempt_result(
    attempt_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return finalized assessment result and detailed answer review when permitted."""
    attempt = (
        db.query(AssessmentAttempt)
        .options(joinedload(AssessmentAttempt.result))
        .filter(AssessmentAttempt.id == attempt_id)
        .first()
    )
    if not attempt:
        raise NotFoundError("Assessment attempt not found")
    role_name = current_user.role.name if current_user.role else "student"
    if attempt.student_id != current_user.id and role_name not in {"admin", "coach"}:
        raise ForbiddenError("Not authorized to view this assessment result")

    assessment = db.query(Assessment).filter(Assessment.id == attempt.assessment_id).one()
    if attempt.status == "in_progress":
        now = datetime.now(timezone.utc)
        if (ensure_utc(attempt.expires_at) or now) <= now:
            _finalize_attempt(db, attempt, assessment, "auto_expired")
            db.commit()
            db.refresh(attempt)
        else:
            raise AppError("Assessment is still in progress", status_code=400)

    res = attempt.result
    if not res:
        raise NotFoundError("Assessment result record not found")

    can_review = assessment.release_answers_after_submit or role_name in {"admin", "coach"}
    review_items = []
    if can_review:
        q_ids = attempt.question_order_ids or []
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
        ans_map = {
            a.question_id: a
            for a in db.query(AssessmentAnswer).filter(AssessmentAnswer.attempt_id == attempt.id).all()
        }
        for qid in q_ids:
            q = q_map.get(qid)
            if not q:
                continue
            ans = ans_map.get(qid)
            q_data = serialize_question(q, include_answers=True)
            q_data["student_answer"] = (
                {
                    "selected_option_ids": ans.selected_option_ids,
                    "submitted_text": ans.submitted_text,
                    "is_correct": ans.is_correct,
                    "marks_awarded": float(ans.marks_awarded),
                    "is_skipped": ans.is_skipped,
                }
                if ans
                else None
            )
            review_items.append(q_data)

    return {
        "attempt_id": attempt.id,
        "assessment_id": assessment.id,
        "assessment_title": assessment.title,
        "assessment_type": assessment.assessment_type,
        "attempt_number": attempt.attempt_number,
        "submission_mode": attempt.submission_mode,
        "started_at": ensure_utc(attempt.started_at),
        "submitted_at": ensure_utc(attempt.submitted_at),
        "total_questions": res.total_questions,
        "attempted_questions": res.attempted_questions,
        "correct_count": res.correct_count,
        "incorrect_count": res.incorrect_count,
        "unanswered_count": res.unanswered_count,
        "score_obtained": float(res.score_obtained),
        "max_score": float(res.max_score),
        "percentage": float(res.percentage),
        "passed": res.passed,
        "passing_marks": float(assessment.passing_marks),
        "time_taken_seconds": res.time_taken_seconds,
        "topic_breakdown": res.topic_breakdown,
        "answers_released": can_review,
        "review": review_items,
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_assessment(
    payload: AssessmentCreateUpdate,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin endpoint to create an assessment template."""
    q_ids = [item.question_id for item in payload.questions]
    found_qs = db.query(Question.id).filter(Question.id.in_(q_ids)).all()
    if len(found_qs) != len(set(q_ids)):
        raise AppError("One or more referenced questions do not exist", status_code=400)

    base_slug = _slugify(payload.title)
    slug = base_slug
    counter = 1
    while db.query(Assessment.id).filter(Assessment.slug == slug).first():
        slug = f"{base_slug}-{counter}"
        counter += 1

    total_marks = round(sum(item.marks for item in payload.questions), 2)
    assessment = Assessment(
        title=payload.title.strip(),
        slug=slug,
        description=payload.description.strip(),
        assessment_type=payload.assessment_type,
        category_id=payload.category_id,
        company_id=payload.company_id,
        job_role_id=payload.job_role_id,
        difficulty=payload.difficulty,
        duration_minutes=payload.duration_minutes,
        total_marks=total_marks,
        passing_marks=min(payload.passing_marks, total_marks),
        negative_marking_ratio=payload.negative_marking_ratio,
        max_attempts=payload.max_attempts,
        shuffle_questions=payload.shuffle_questions,
        release_answers_after_submit=payload.release_answers_after_submit,
        status=payload.status,
        created_by_id=admin_user.id,
    )
    db.add(assessment)
    db.flush()

    for idx, item in enumerate(payload.questions):
        db.add(
            AssessmentQuestion(
                assessment_id=assessment.id,
                question_id=item.question_id,
                question_order=item.question_order or idx + 1,
                marks=item.marks,
            )
        )
    write_audit_log(
        db,
        actor_user_id=admin_user.id,
        action="assessment.created",
        entity_type="assessment",
        entity_id=str(assessment.id),
    )
    db.commit()
    return {"id": assessment.id, "title": assessment.title, "status": assessment.status, "total_marks": total_marks}


@router.patch("/{assessment_id}/status")
def update_assessment_status(
    assessment_id: int,
    new_status: str = Query(..., pattern="^(draft|published|archived)$"),
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin endpoint to publish, draft, or archive an assessment."""
    assessment = db.query(Assessment).filter(Assessment.id == assessment_id).first()
    if not assessment:
        raise NotFoundError("Assessment not found")
    assessment.status = new_status
    write_audit_log(
        db,
        actor_user_id=admin_user.id,
        action="assessment.status_changed",
        entity_type="assessment",
        entity_id=str(assessment.id),
        details={"status": new_status},
    )
    db.commit()
    return {"id": assessment.id, "status": assessment.status}
