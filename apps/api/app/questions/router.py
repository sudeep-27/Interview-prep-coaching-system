"""Question bank, categories, topics, bookmarks, reports, and CSV/JSON import routes."""

import csv
import io
import json
from typing import Optional

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.companies.models import Company, CompanyQuestion
from app.core.database import get_db
from app.core.dependencies import get_current_user, require_admin
from app.core.exceptions import AppError, NotFoundError
from app.core.pagination import build_paginated
from app.notifications.service import ensure_utc, write_audit_log
from app.questions.models import (
    Bookmark,
    Category,
    Question,
    QuestionOption,
    QuestionReport,
    QuestionTag,
    Topic,
)
from app.users.models import User

router = APIRouter(prefix="/questions", tags=["Questions"])


class OptionInput(BaseModel):
    option_key: str = Field(..., min_length=1, max_length=10)
    option_text: str = Field(..., min_length=1)
    is_correct: bool = False
    option_order: int = 0


class QuestionCreateUpdate(BaseModel):
    title: str = Field(..., min_length=3, max_length=255)
    description: str = Field(..., min_length=5)
    category_id: int
    topic_id: int
    question_type: str = Field(default="mcq", max_length=40)
    difficulty: str = Field(default="medium", max_length=20)
    correct_answer_text: Optional[str] = None
    accepted_keywords: list[str] = Field(default_factory=list)
    explanation: str = Field(..., min_length=3)
    reference_solution: Optional[str] = None
    expected_time_seconds: int = Field(default=90, ge=10, le=3600)
    max_marks: float = Field(default=1.0, ge=0.5, le=100.0)
    job_role_tags: list[str] = Field(default_factory=list)
    company_ids: list[int] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    options: list[OptionInput] = Field(default_factory=list)
    status: str = Field(default="published", max_length=20)


class QuestionReportCreate(BaseModel):
    reason: str = Field(..., min_length=3, max_length=120)
    details: str = Field(..., min_length=5, max_length=2000)


class BookmarkNoteRequest(BaseModel):
    notes: Optional[str] = Field(default=None, max_length=500)


def serialize_question(
    q: Question,
    include_answers: bool = False,
    bookmarked_ids: set[int] | None = None,
) -> dict:
    """Serialize question; hides solutions/is_correct unless explicitly authorized."""
    data = {
        "id": q.id,
        "title": q.title,
        "description": q.description,
        "category_id": q.category_id,
        "category_name": q.category.name if q.category else None,
        "domain_type": q.category.domain_type if q.category else None,
        "topic_id": q.topic_id,
        "topic_name": q.topic.name if q.topic else None,
        "question_type": q.question_type,
        "difficulty": q.difficulty,
        "expected_time_seconds": q.expected_time_seconds,
        "max_marks": float(q.max_marks),
        "job_role_tags": q.job_role_tags or [],
        "tags": [t.tag_name for t in q.tags],
        "status": q.status,
        "is_bookmarked": (q.id in bookmarked_ids) if bookmarked_ids is not None else False,
        "options": [
            {
                "id": opt.id,
                "option_key": opt.option_key,
                "option_text": opt.option_text,
                "option_order": opt.option_order,
                **({"is_correct": opt.is_correct} if include_answers else {}),
            }
            for opt in q.options
        ],
        "created_at": ensure_utc(q.created_at),
    }
    if include_answers:
        data["correct_answer_text"] = q.correct_answer_text
        data["accepted_keywords"] = q.accepted_keywords or []
        data["explanation"] = q.explanation
        data["reference_solution"] = q.reference_solution
    return data


@router.get("/categories")
def list_categories(db: Session = Depends(get_db)):
    """Return all preparation categories and their nested topics."""
    cats = (
        db.query(Category)
        .options(joinedload(Category.topics))
        .order_by(Category.display_order.asc(), Category.name.asc())
        .all()
    )
    return {
        "items": [
            {
                "id": c.id,
                "name": c.name,
                "slug": c.slug,
                "domain_type": c.domain_type,
                "description": c.description,
                "topics": [
                    {"id": t.id, "name": t.name, "slug": t.slug, "description": t.description}
                    for t in sorted(c.topics, key=lambda x: x.name)
                ],
            }
            for c in cats
        ]
    }


@router.get("/bookmarks")
def list_bookmarks(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List questions bookmarked by the current user."""
    base_q = (
        db.query(Bookmark, Question)
        .join(Question, Bookmark.question_id == Question.id)
        .options(
            joinedload(Question.category),
            joinedload(Question.topic),
            joinedload(Question.options),
            joinedload(Question.tags),
        )
        .filter(Bookmark.user_id == current_user.id, Question.status == "published")
        .order_by(Bookmark.created_at.desc())
    )
    total = base_q.count()
    rows = base_q.offset((page - 1) * page_size).limit(page_size).all()
    items = []
    for bm, q in rows:
        q_data = serialize_question(q, include_answers=False, bookmarked_ids={q.id})
        q_data["bookmark_notes"] = bm.notes
        q_data["bookmarked_at"] = ensure_utc(bm.created_at)
        items.append(q_data)
    return build_paginated(items, total, page, page_size)


@router.get("")
def list_questions(
    search: Optional[str] = Query(default=None, max_length=150),
    category_id: Optional[int] = None,
    topic_id: Optional[int] = None,
    domain_type: Optional[str] = None,
    difficulty: Optional[str] = None,
    question_type: Optional[str] = None,
    company_id: Optional[int] = None,
    job_role: Optional[str] = None,
    tag: Optional[str] = None,
    bookmarked_only: bool = False,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    sort_by: str = Query(default="newest"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Search, filter, sort, and paginate questions with answer-hiding for students."""
    role_name = current_user.role.name if current_user.role else "student"
    is_staff = role_name in {"admin", "coach"}

    query = db.query(Question).options(
        joinedload(Question.category),
        joinedload(Question.topic),
        joinedload(Question.options),
        joinedload(Question.tags),
    )

    if is_staff and status_filter:
        query = query.filter(Question.status == status_filter)
    elif not is_staff:
        query = query.filter(Question.status == "published")

    if category_id:
        query = query.filter(Question.category_id == category_id)
    if topic_id:
        query = query.filter(Question.topic_id == topic_id)
    if domain_type:
        query = query.join(Category, Question.category_id == Category.id).filter(
            Category.domain_type == domain_type
        )
    if difficulty:
        query = query.filter(Question.difficulty == difficulty)
    if question_type:
        query = query.filter(Question.question_type == question_type)
    if company_id:
        query = query.join(CompanyQuestion, CompanyQuestion.question_id == Question.id).filter(
            CompanyQuestion.company_id == company_id
        )
    if tag:
        query = query.join(QuestionTag, QuestionTag.question_id == Question.id).filter(
            QuestionTag.tag_name.ilike(f"%{tag.strip()}%")
        )
    if bookmarked_only:
        query = query.join(
            Bookmark, (Bookmark.question_id == Question.id) & (Bookmark.user_id == current_user.id)
        )
    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(or_(Question.title.ilike(pattern), Question.description.ilike(pattern)))

    if sort_by == "difficulty_asc":
        query = query.order_by(Question.difficulty.asc(), Question.id.asc())
    elif sort_by == "title":
        query = query.order_by(Question.title.asc())
    else:
        query = query.order_by(Question.id.desc())

    # Filter job_role in Python safely across MySQL/SQLite JSON columns if specified
    if job_role:
        all_rows = query.all()
        jr_lower = job_role.strip().lower()
        filtered = [
            q
            for q in all_rows
            if any(jr_lower in str(r).lower() for r in (q.job_role_tags or []))
        ]
        total = len(filtered)
        page_rows = filtered[(page - 1) * page_size : page * page_size]
    else:
        total = query.count()
        page_rows = query.offset((page - 1) * page_size).limit(page_size).all()

    bookmarked_ids = {
        b[0]
        for b in db.query(Bookmark.question_id).filter(Bookmark.user_id == current_user.id).all()
    }
    items = [
        serialize_question(q, include_answers=is_staff, bookmarked_ids=bookmarked_ids)
        for q in page_rows
    ]
    return build_paginated(items, total, page, page_size)


@router.get("/{question_id}")
def get_question(
    question_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get a single question (students never receive answers before submitting)."""
    role_name = current_user.role.name if current_user.role else "student"
    is_staff = role_name in {"admin", "coach"}
    q = (
        db.query(Question)
        .options(
            joinedload(Question.category),
            joinedload(Question.topic),
            joinedload(Question.options),
            joinedload(Question.tags),
        )
        .filter(Question.id == question_id)
        .first()
    )
    if not q or (not is_staff and q.status != "published"):
        raise NotFoundError("Question not found")
    bookmarked = (
        db.query(Bookmark)
        .filter(Bookmark.user_id == current_user.id, Bookmark.question_id == q.id)
        .first()
        is not None
    )
    return serialize_question(q, include_answers=is_staff, bookmarked_ids={q.id} if bookmarked else set())


@router.post("/{question_id}/bookmark", status_code=status.HTTP_201_CREATED)
def add_bookmark(
    question_id: int,
    payload: BookmarkNoteRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Bookmark a question for quick review."""
    q = db.query(Question).filter(Question.id == question_id, Question.status == "published").first()
    if not q:
        raise NotFoundError("Question not found")
    existing = (
        db.query(Bookmark)
        .filter(Bookmark.user_id == current_user.id, Bookmark.question_id == question_id)
        .first()
    )
    if existing:
        if payload and payload.notes is not None:
            existing.notes = payload.notes
            db.commit()
        return {"message": "Question bookmarked", "bookmarked": True}
    db.add(
        Bookmark(
            user_id=current_user.id,
            question_id=question_id,
            notes=payload.notes if payload else None,
        )
    )
    db.commit()
    return {"message": "Question bookmarked", "bookmarked": True}


@router.delete("/{question_id}/bookmark")
def remove_bookmark(
    question_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Remove a question bookmark."""
    deleted = (
        db.query(Bookmark)
        .filter(Bookmark.user_id == current_user.id, Bookmark.question_id == question_id)
        .delete()
    )
    db.commit()
    return {"message": "Bookmark removed" if deleted else "Bookmark was not present", "bookmarked": False}


@router.post("/{question_id}/report", status_code=status.HTTP_201_CREATED)
def report_question(
    question_id: int,
    payload: QuestionReportCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Report a factual, formatting, or answer error in a question for admin moderation."""
    q = db.query(Question).filter(Question.id == question_id).first()
    if not q:
        raise NotFoundError("Question not found")
    report = QuestionReport(
        question_id=question_id,
        reported_by_id=current_user.id,
        reason=payload.reason.strip(),
        details=payload.details.strip(),
        status="open",
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return {"message": "Question report submitted for administrator review", "report_id": report.id}


def _create_question_record(db: Session, payload: QuestionCreateUpdate, actor_id: int) -> Question:
    topic = db.query(Topic).filter(Topic.id == payload.topic_id).first()
    if not topic:
        raise NotFoundError("Topic not found")
    q = Question(
        title=payload.title.strip(),
        description=payload.description.strip(),
        category_id=payload.category_id,
        topic_id=payload.topic_id,
        question_type=payload.question_type,
        difficulty=payload.difficulty,
        correct_answer_text=payload.correct_answer_text,
        accepted_keywords=payload.accepted_keywords,
        explanation=payload.explanation.strip(),
        reference_solution=payload.reference_solution,
        expected_time_seconds=payload.expected_time_seconds,
        max_marks=payload.max_marks,
        job_role_tags=payload.job_role_tags,
        status=payload.status,
        created_by_id=actor_id,
    )
    db.add(q)
    db.flush()
    for idx, opt in enumerate(payload.options):
        db.add(
            QuestionOption(
                question_id=q.id,
                option_key=opt.option_key.strip(),
                option_text=opt.option_text.strip(),
                is_correct=opt.is_correct,
                option_order=opt.option_order or idx,
            )
        )
    for t in {tag.strip().lower() for tag in payload.tags if tag.strip()}:
        db.add(QuestionTag(question_id=q.id, tag_name=t))
    for cid in set(payload.company_ids):
        if db.query(Company.id).filter(Company.id == cid).first():
            db.add(CompanyQuestion(company_id=cid, question_id=q.id))
    return q


@router.post("", status_code=status.HTTP_201_CREATED)
def create_question(
    payload: QuestionCreateUpdate,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin endpoint to create a question."""
    q = _create_question_record(db, payload, admin_user.id)
    write_audit_log(
        db,
        actor_user_id=admin_user.id,
        action="question.created",
        entity_type="question",
        entity_id=str(q.id),
    )
    db.commit()
    q = (
        db.query(Question)
        .options(joinedload(Question.category), joinedload(Question.topic), joinedload(Question.options), joinedload(Question.tags))
        .filter(Question.id == q.id)
        .one()
    )
    return serialize_question(q, include_answers=True)


@router.put("/{question_id}")
def update_question(
    question_id: int,
    payload: QuestionCreateUpdate,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin endpoint to update a question and its options/tags."""
    q = db.query(Question).filter(Question.id == question_id).first()
    if not q:
        raise NotFoundError("Question not found")
    q.title = payload.title.strip()
    q.description = payload.description.strip()
    q.category_id = payload.category_id
    q.topic_id = payload.topic_id
    q.question_type = payload.question_type
    q.difficulty = payload.difficulty
    q.correct_answer_text = payload.correct_answer_text
    q.accepted_keywords = payload.accepted_keywords
    q.explanation = payload.explanation.strip()
    q.reference_solution = payload.reference_solution
    q.expected_time_seconds = payload.expected_time_seconds
    q.max_marks = payload.max_marks
    q.job_role_tags = payload.job_role_tags
    q.status = payload.status

    db.query(QuestionOption).filter(QuestionOption.question_id == q.id).delete()
    db.query(QuestionTag).filter(QuestionTag.question_id == q.id).delete()
    db.query(CompanyQuestion).filter(CompanyQuestion.question_id == q.id).delete()
    db.flush()

    for idx, opt in enumerate(payload.options):
        db.add(
            QuestionOption(
                question_id=q.id,
                option_key=opt.option_key.strip(),
                option_text=opt.option_text.strip(),
                is_correct=opt.is_correct,
                option_order=opt.option_order or idx,
            )
        )
    for t in {tag.strip().lower() for tag in payload.tags if tag.strip()}:
        db.add(QuestionTag(question_id=q.id, tag_name=t))
    for cid in set(payload.company_ids):
        if db.query(Company.id).filter(Company.id == cid).first():
            db.add(CompanyQuestion(company_id=cid, question_id=q.id))

    write_audit_log(
        db,
        actor_user_id=admin_user.id,
        action="question.updated",
        entity_type="question",
        entity_id=str(q.id),
    )
    db.commit()
    q = (
        db.query(Question)
        .options(joinedload(Question.category), joinedload(Question.topic), joinedload(Question.options), joinedload(Question.tags))
        .filter(Question.id == q.id)
        .one()
    )
    return serialize_question(q, include_answers=True)


@router.patch("/{question_id}/status")
def update_question_status(
    question_id: int,
    new_status: str = Query(..., pattern="^(draft|published|archived)$"),
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Publish, draft, or archive a question."""
    q = db.query(Question).filter(Question.id == question_id).first()
    if not q:
        raise NotFoundError("Question not found")
    q.status = new_status
    write_audit_log(
        db,
        actor_user_id=admin_user.id,
        action="question.status_changed",
        entity_type="question",
        entity_id=str(q.id),
        details={"status": new_status},
    )
    db.commit()
    return {"id": q.id, "status": q.status}


@router.post("/import")
def import_questions(
    file: UploadFile = File(...),
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Import validated questions from JSON or CSV upload."""
    filename = (file.filename or "").lower()
    raw = file.file.read(2 * 1024 * 1024)
    if not raw:
        raise AppError("Uploaded import file is empty", status_code=400)

    categories_by_slug = {c.slug: c for c in db.query(Category).all()}
    topics_by_slug = {t.slug: t for t in db.query(Topic).all()}
    imported = 0

    try:
        if filename.endswith(".json"):
            items = json.loads(raw.decode("utf-8"))
            if not isinstance(items, list):
                raise AppError("JSON import must contain an array of question objects")
            for idx, item in enumerate(items):
                cat = categories_by_slug.get(item.get("category_slug", "")) or db.query(Category).filter(Category.id == item.get("category_id")).first()
                top = topics_by_slug.get(item.get("topic_slug", "")) or db.query(Topic).filter(Topic.id == item.get("topic_id")).first()
                if not cat or not top:
                    raise AppError(f"Row {idx + 1}: invalid category or topic reference")
                payload = QuestionCreateUpdate(
                    title=item["title"],
                    description=item["description"],
                    category_id=cat.id,
                    topic_id=top.id,
                    question_type=item.get("question_type", "mcq"),
                    difficulty=item.get("difficulty", "medium"),
                    correct_answer_text=item.get("correct_answer_text"),
                    accepted_keywords=item.get("accepted_keywords", []),
                    explanation=item["explanation"],
                    reference_solution=item.get("reference_solution"),
                    expected_time_seconds=int(item.get("expected_time_seconds", 90)),
                    max_marks=float(item.get("max_marks", 1.0)),
                    job_role_tags=item.get("job_role_tags", []),
                    tags=item.get("tags", []),
                    options=[OptionInput(**opt) for opt in item.get("options", [])],
                    status=item.get("status", "published"),
                )
                _create_question_record(db, payload, admin_user.id)
                imported += 1
        elif filename.endswith(".csv"):
            reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
            for idx, row in enumerate(reader):
                cat = categories_by_slug.get((row.get("category_slug") or "").strip())
                top = topics_by_slug.get((row.get("topic_slug") or "").strip())
                if not cat or not top:
                    raise AppError(f"CSV row {idx + 1}: unknown category_slug or topic_slug")
                correct_key = (row.get("correct_option") or "A").strip().upper()
                options = []
                for key_idx, key in enumerate(["A", "B", "C", "D"]):
                    text = (row.get(f"option_{key.lower()}") or "").strip()
                    if text:
                        options.append(
                            OptionInput(
                                option_key=key,
                                option_text=text,
                                is_correct=(key in [k.strip() for k in correct_key.split(",")]),
                                option_order=key_idx,
                            )
                        )
                payload = QuestionCreateUpdate(
                    title=row["title"].strip(),
                    description=row["description"].strip(),
                    category_id=cat.id,
                    topic_id=top.id,
                    question_type=(row.get("question_type") or "mcq").strip(),
                    difficulty=(row.get("difficulty") or "medium").strip(),
                    correct_answer_text=row.get("correct_answer_text"),
                    explanation=row["explanation"].strip(),
                    reference_solution=row.get("reference_solution"),
                    tags=[t.strip() for t in (row.get("tags") or "").split(",") if t.strip()],
                    options=options,
                    status=(row.get("status") or "published").strip(),
                )
                _create_question_record(db, payload, admin_user.id)
                imported += 1
        else:
            raise AppError("Import file must be .json or .csv")
    except (KeyError, ValueError, json.JSONDecodeError) as exc:
        db.rollback()
        raise AppError(f"Invalid import payload: {exc}") from exc

    write_audit_log(
        db,
        actor_user_id=admin_user.id,
        action="question.bulk_imported",
        entity_type="question",
        details={"imported_count": imported, "filename": file.filename},
    )
    db.commit()
    return {"message": f"Successfully imported {imported} questions", "imported_count": imported}
