"""Learning resource library: notes, guides, cheat sheets, PDFs, bookmarks, and completion."""

import re
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_admin
from app.core.exceptions import NotFoundError
from app.core.pagination import build_paginated
from app.core.storage import ALLOWED_RESOURCE_EXTENSIONS, resolve_stored_file, save_uploaded_file
from app.notifications.service import ensure_utc, record_activity_and_xp, write_audit_log
from app.questions.models import Category, Topic
from app.resources.models import LearningResource, ResourceProgress
from app.users.models import User

router = APIRouter(prefix="/resources", tags=["Learning Resources"])


class ResourceCreateUpdate(BaseModel):
    title: str = Field(..., min_length=3, max_length=220)
    resource_type: str = Field(default="technical_note", max_length=40)
    category_id: Optional[int] = None
    topic_id: Optional[int] = None
    difficulty: str = Field(default="beginner", pattern="^(beginner|intermediate|advanced)$")
    summary: str = Field(..., min_length=5)
    content_markdown: Optional[str] = None
    external_url: Optional[str] = Field(default=None, max_length=500)
    tags: list[str] = Field(default_factory=list)
    estimated_read_minutes: int = Field(default=10, ge=1, le=180)
    status: str = Field(default="published", pattern="^(draft|published|archived)$")


def _serialize_resource(
    r: LearningResource,
    cat_map: dict[int, str],
    topic_map: dict[int, str],
    prog: Optional[ResourceProgress] = None,
) -> dict:
    return {
        "id": r.id,
        "title": r.title,
        "slug": r.slug,
        "resource_type": r.resource_type,
        "category_id": r.category_id,
        "category_name": cat_map.get(r.category_id) if r.category_id else None,
        "topic_id": r.topic_id,
        "topic_name": topic_map.get(r.topic_id) if r.topic_id else None,
        "difficulty": r.difficulty,
        "summary": r.summary,
        "content_markdown": r.content_markdown,
        "external_url": r.external_url,
        "has_pdf": bool(r.file_storage_path),
        "original_filename": r.original_filename,
        "tags": r.tags or [],
        "estimated_read_minutes": r.estimated_read_minutes,
        "status": r.status,
        "is_bookmarked": prog.is_bookmarked if prog else False,
        "is_completed": prog.is_completed if prog else False,
        "last_viewed_at": ensure_utc(prog.last_viewed_at) if prog else None,
        "created_at": ensure_utc(r.created_at),
    }


@router.get("")
def list_resources(
    search: Optional[str] = Query(default=None, max_length=150),
    resource_type: Optional[str] = None,
    category_id: Optional[int] = None,
    topic_id: Optional[int] = None,
    difficulty: Optional[str] = None,
    bookmarked_only: bool = False,
    completed_only: bool = False,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Search and filter learning resources with per-student progress."""
    role_name = current_user.role.name if current_user.role else "student"
    query = db.query(LearningResource)
    if role_name != "admin":
        query = query.filter(LearningResource.status == "published")
    if resource_type:
        query = query.filter(LearningResource.resource_type == resource_type)
    if category_id:
        query = query.filter(LearningResource.category_id == category_id)
    if topic_id:
        query = query.filter(LearningResource.topic_id == topic_id)
    if difficulty:
        query = query.filter(LearningResource.difficulty == difficulty)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(LearningResource.title.ilike(pattern), LearningResource.summary.ilike(pattern))
        )

    prog_rows = (
        db.query(ResourceProgress)
        .filter(ResourceProgress.student_id == current_user.id)
        .all()
    )
    prog_map = {p.resource_id: p for p in prog_rows}

    if bookmarked_only:
        bm_ids = [rid for rid, p in prog_map.items() if p.is_bookmarked]
        query = query.filter(LearningResource.id.in_(bm_ids or [-1]))
    if completed_only:
        comp_ids = [rid for rid, p in prog_map.items() if p.is_completed]
        query = query.filter(LearningResource.id.in_(comp_ids or [-1]))

    total = query.count()
    rows = query.order_by(LearningResource.id.asc()).offset((page - 1) * page_size).limit(page_size).all()
    cat_map = {c.id: c.name for c in db.query(Category).all()}
    topic_map = {t.id: t.name for t in db.query(Topic).all()}
    items = [
        _serialize_resource(r, cat_map, topic_map, prog_map.get(r.id))
        for r in rows
    ]
    return build_paginated(items, total, page, page_size)


@router.get("/{resource_id}")
def get_resource_detail(
    resource_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get full resource content and record last_viewed_at in student history."""
    r = db.query(LearningResource).filter(LearningResource.id == resource_id).first()
    if not r:
        raise NotFoundError("Learning resource not found")
    prog = (
        db.query(ResourceProgress)
        .filter(
            ResourceProgress.student_id == current_user.id,
            ResourceProgress.resource_id == r.id,
        )
        .first()
    )
    if not prog:
        prog = ResourceProgress(
            student_id=current_user.id,
            resource_id=r.id,
            last_viewed_at=datetime.now(timezone.utc),
        )
        db.add(prog)
    else:
        prog.last_viewed_at = datetime.now(timezone.utc)
    db.commit()
    cat_map = {c.id: c.name for c in db.query(Category).all()}
    topic_map = {t.id: t.name for t in db.query(Topic).all()}
    return _serialize_resource(r, cat_map, topic_map, prog)


@router.post("/{resource_id}/progress")
def update_resource_progress(
    resource_id: int,
    is_bookmarked: Optional[bool] = None,
    is_completed: Optional[bool] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Toggle resource bookmark or completion state."""
    r = db.query(LearningResource).filter(LearningResource.id == resource_id).first()
    if not r:
        raise NotFoundError("Learning resource not found")
    prog = (
        db.query(ResourceProgress)
        .filter(
            ResourceProgress.student_id == current_user.id,
            ResourceProgress.resource_id == r.id,
        )
        .first()
    )
    if not prog:
        prog = ResourceProgress(student_id=current_user.id, resource_id=r.id)
        db.add(prog)

    if is_bookmarked is not None:
        prog.is_bookmarked = is_bookmarked
    if is_completed is not None:
        prog.is_completed = is_completed
        if is_completed:
            prog.completed_at = datetime.now(timezone.utc)
            record_activity_and_xp(
                db,
                current_user,
                activity_type="resource_completed",
                event_key=f"resource:{r.id}",
                description=f"Completed learning resource: {r.title}",
                xp_points=10,
            )
    db.commit()
    return {"is_bookmarked": prog.is_bookmarked, "is_completed": prog.is_completed}


@router.get("/{resource_id}/download")
def download_resource_pdf(
    resource_id: int,
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Download an attached resource PDF file."""
    r = db.query(LearningResource).filter(LearningResource.id == resource_id).first()
    if not r or not r.file_storage_path:
        raise NotFoundError("PDF attachment not found for this resource")
    path = resolve_stored_file(r.file_storage_path)
    return FileResponse(
        path=str(path),
        media_type="application/pdf",
        filename=r.original_filename or f"{r.slug}.pdf",
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def create_resource(
    payload: ResourceCreateUpdate,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin endpoint to create a learning resource."""
    base_slug = re.sub(r"[^a-z0-9]+", "-", payload.title.lower()).strip("-") or "resource"
    slug = base_slug
    idx = 1
    while db.query(LearningResource.id).filter(LearningResource.slug == slug).first():
        slug = f"{base_slug}-{idx}"
        idx += 1

    r = LearningResource(
        title=payload.title.strip(),
        slug=slug,
        resource_type=payload.resource_type,
        category_id=payload.category_id,
        topic_id=payload.topic_id,
        difficulty=payload.difficulty,
        summary=payload.summary.strip(),
        content_markdown=payload.content_markdown,
        external_url=payload.external_url,
        tags=payload.tags,
        estimated_read_minutes=payload.estimated_read_minutes,
        status=payload.status,
        created_by_id=admin_user.id,
    )
    db.add(r)
    db.flush()
    write_audit_log(db, admin_user.id, "resource.created", "learning_resource", str(r.id))
    db.commit()
    db.refresh(r)
    return {"id": r.id, "title": r.title, "slug": r.slug, "status": r.status}


@router.post("/{resource_id}/upload-pdf")
def attach_resource_pdf(
    resource_id: int,
    file: UploadFile = File(...),
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin endpoint to attach a validated PDF file to a learning resource."""
    r = db.query(LearningResource).filter(LearningResource.id == resource_id).first()
    if not r:
        raise NotFoundError("Learning resource not found")
    rel_path, orig_name, _size, _mime = save_uploaded_file(
        file, subfolder="resources", allowed_extensions=ALLOWED_RESOURCE_EXTENSIONS, max_mb=10
    )
    r.file_storage_path = rel_path
    r.original_filename = orig_name
    write_audit_log(db, admin_user.id, "resource.pdf_uploaded", "learning_resource", str(r.id))
    db.commit()
    return {"id": r.id, "original_filename": orig_name}
