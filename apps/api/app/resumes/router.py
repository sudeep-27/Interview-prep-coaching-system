"""Resume management, rule-based checklist, secure file downloads, and coach reviews."""

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_coach_or_admin, require_student
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.core.storage import (
    ALLOWED_RESUME_EXTENSIONS,
    delete_stored_file,
    resolve_stored_file,
    save_uploaded_file,
)
from app.notifications.service import create_notification, ensure_utc
from app.resumes.models import Resume, ResumeReview
from app.users.models import Role, User

router = APIRouter(prefix="/resumes", tags=["Resumes"])


class UpdateChecklistRequest(BaseModel):
    checklist_status: dict[str, bool]
    is_primary: Optional[bool] = None
    target_role: Optional[str] = Field(default=None, max_length=150)


class RequestResumeReviewBody(BaseModel):
    coach_id: Optional[int] = None
    student_notes: Optional[str] = Field(default=None, max_length=2000)


class CompleteResumeReviewBody(BaseModel):
    section_feedback: dict[str, str] = Field(default_factory=dict)
    overall_comments: str = Field(..., min_length=10, max_length=4000)
    status: str = Field(default="completed", pattern="^(in_review|completed)$")


def _serialize_resume(db: Session, r: Resume) -> dict:
    coach_ids = [rev.coach_id for rev in r.reviews if rev.coach_id]
    coach_map = (
        {u.id: u.full_name for u in db.query(User).filter(User.id.in_(coach_ids)).all()}
        if coach_ids
        else {}
    )
    checklist = r.checklist_status or {}
    checked_count = sum(1 for v in checklist.values() if v)
    total_items = max(1, len(checklist))
    return {
        "id": r.id,
        "student_id": r.student_id,
        "version_label": r.version_label,
        "target_role": r.target_role,
        "original_filename": r.original_filename,
        "mime_type": r.mime_type,
        "file_size_bytes": r.file_size_bytes,
        "is_primary": r.is_primary,
        "checklist_status": checklist,
        "checklist_completion_pct": round((checked_count / total_items) * 100.0, 1),
        "created_at": ensure_utc(r.created_at),
        "reviews": [
            {
                "id": rev.id,
                "coach_id": rev.coach_id,
                "coach_name": coach_map.get(rev.coach_id, "Any Available Coach") if rev.coach_id else "Coach Pool",
                "student_notes": rev.student_notes,
                "status": rev.status,
                "section_feedback": rev.section_feedback or {},
                "overall_comments": rev.overall_comments,
                "created_at": ensure_utc(rev.created_at),
                "completed_at": ensure_utc(rev.completed_at),
            }
            for rev in r.reviews
        ],
    }


@router.get("")
def list_my_resumes(
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """List student's uploaded resumes and coach reviews."""
    resumes = (
        db.query(Resume)
        .options(joinedload(Resume.reviews))
        .filter(Resume.student_id == current_user.id)
        .order_by(Resume.is_primary.desc(), Resume.created_at.desc())
        .all()
    )
    return {"items": [_serialize_resume(db, r) for r in resumes]}


@router.post("", status_code=status.HTTP_201_CREATED)
def upload_resume(
    version_label: str = Form(..., min_length=2, max_length=100),
    target_role: Optional[str] = Form(default=None, max_length=150),
    is_primary: bool = Form(default=False),
    file: UploadFile = File(...),
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Upload a PDF or DOCX resume safely outside web root."""
    rel_path, orig_name, size_bytes, mime_type = save_uploaded_file(
        file, subfolder="resumes", allowed_extensions=ALLOWED_RESUME_EXTENSIONS
    )
    if is_primary:
        db.query(Resume).filter(Resume.student_id == current_user.id).update({"is_primary": False})

    resume = Resume(
        student_id=current_user.id,
        version_label=version_label.strip(),
        target_role=target_role.strip() if target_role else None,
        original_filename=orig_name,
        storage_path=rel_path,
        mime_type=mime_type,
        file_size_bytes=size_bytes,
        is_primary=is_primary,
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)
    return _serialize_resume(db, resume)


@router.patch("/{resume_id}/checklist")
def update_resume_checklist(
    resume_id: int,
    payload: UpdateChecklistRequest,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Update student's rule-based resume self-audit checklist."""
    resume = (
        db.query(Resume)
        .options(joinedload(Resume.reviews))
        .filter(Resume.id == resume_id, Resume.student_id == current_user.id)
        .first()
    )
    if not resume:
        raise NotFoundError("Resume not found")
    merged = dict(resume.checklist_status or {})
    for k, v in payload.checklist_status.items():
        if k in merged:
            merged[k] = bool(v)
    resume.checklist_status = merged
    if payload.target_role is not None:
        resume.target_role = payload.target_role.strip() or None
    if payload.is_primary is True:
        db.query(Resume).filter(Resume.student_id == current_user.id).update({"is_primary": False})
        resume.is_primary = True
    db.commit()
    db.refresh(resume)
    return _serialize_resume(db, resume)


@router.get("/{resume_id}/download")
def download_resume(
    resume_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Authorize ownership or assigned coach/admin access and stream stored resume file."""
    resume = (
        db.query(Resume)
        .options(joinedload(Resume.reviews))
        .filter(Resume.id == resume_id)
        .first()
    )
    if not resume:
        raise NotFoundError("Resume not found")

    role_name = current_user.role.name if current_user.role else "student"
    is_assigned_coach = role_name == "coach" and any(
        rev.coach_id in (current_user.id, None) for rev in resume.reviews
    )
    if resume.student_id != current_user.id and role_name != "admin" and not is_assigned_coach:
        raise ForbiddenError("You are not authorized to download this resume")

    file_path = resolve_stored_file(resume.storage_path)
    return FileResponse(
        path=str(file_path),
        media_type=resume.mime_type,
        filename=resume.original_filename,
    )


@router.delete("/{resume_id}")
def delete_resume(
    resume_id: int,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Delete a student resume record and its underlying local file."""
    resume = (
        db.query(Resume)
        .filter(Resume.id == resume_id, Resume.student_id == current_user.id)
        .first()
    )
    if not resume:
        raise NotFoundError("Resume not found")
    storage_path = resume.storage_path
    db.delete(resume)
    db.commit()
    delete_stored_file(storage_path)
    return {"message": "Resume deleted successfully"}


@router.post("/{resume_id}/request-review", status_code=status.HTTP_201_CREATED)
def request_resume_review(
    resume_id: int,
    payload: RequestResumeReviewBody,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Request a manual coach review for an uploaded resume."""
    resume = (
        db.query(Resume)
        .filter(Resume.id == resume_id, Resume.student_id == current_user.id)
        .first()
    )
    if not resume:
        raise NotFoundError("Resume not found")

    if payload.coach_id is not None:
        coach = (
            db.query(User)
            .join(Role, User.role_id == Role.id)
            .filter(User.id == payload.coach_id, Role.name == "coach", User.status == "active")
            .first()
        )
        if not coach:
            raise NotFoundError("Selected coach not found")

    pending = (
        db.query(ResumeReview)
        .filter(
            ResumeReview.resume_id == resume.id,
            ResumeReview.status.in_(["requested", "in_review"]),
        )
        .first()
    )
    if pending:
        raise ConflictError("A review request is already active for this resume")

    rev = ResumeReview(
        resume_id=resume.id,
        student_id=current_user.id,
        coach_id=payload.coach_id,
        student_notes=payload.student_notes,
        status="requested",
    )
    db.add(rev)
    db.flush()

    if payload.coach_id:
        create_notification(
            db,
            payload.coach_id,
            category="feedback",
            title="New Resume Review Request",
            message=f"{current_user.full_name} requested a review for resume '{resume.version_label}'.",
            action_url="/coach/resume-reviews",
            dedupe_key=f"resume_req:{rev.id}",
        )
    db.commit()
    db.refresh(rev)
    return {"review_id": rev.id, "status": rev.status}


@router.get("/reviews/queue")
def list_coach_resume_reviews(
    status_filter: Optional[str] = None,
    coach_user: User = Depends(require_coach_or_admin),
    db: Session = Depends(get_db),
):
    """List resume review requests assigned to this coach (or open pool)."""
    query = db.query(ResumeReview)
    if coach_user.role.name == "coach":
        query = query.filter(
            (ResumeReview.coach_id == coach_user.id) | (ResumeReview.coach_id.is_(None))
        )
    if status_filter:
        query = query.filter(ResumeReview.status == status_filter)

    rows = query.order_by(ResumeReview.created_at.desc()).limit(50).all()
    resume_map = {
        r.id: r
        for r in db.query(Resume).filter(Resume.id.in_([x.resume_id for x in rows] or [-1])).all()
    }
    stu_map = {
        u.id: u
        for u in db.query(User).filter(User.id.in_([x.student_id for x in rows] or [-1])).all()
    }
    return {
        "items": [
            {
                "id": rev.id,
                "resume_id": rev.resume_id,
                "resume_label": resume_map[rev.resume_id].version_label if rev.resume_id in resume_map else "Resume",
                "original_filename": resume_map[rev.resume_id].original_filename if rev.resume_id in resume_map else "",
                "target_role": resume_map[rev.resume_id].target_role if rev.resume_id in resume_map else None,
                "student_id": rev.student_id,
                "student_name": stu_map[rev.student_id].full_name if rev.student_id in stu_map else "Student",
                "coach_id": rev.coach_id,
                "student_notes": rev.student_notes,
                "status": rev.status,
                "section_feedback": rev.section_feedback or {},
                "overall_comments": rev.overall_comments,
                "created_at": ensure_utc(rev.created_at),
                "completed_at": ensure_utc(rev.completed_at),
            }
            for rev in rows
        ]
    }


@router.post("/reviews/{review_id}/complete")
def complete_resume_review(
    review_id: int,
    payload: CompleteResumeReviewBody,
    coach_user: User = Depends(require_coach_or_admin),
    db: Session = Depends(get_db),
):
    """Submit manual section-wise coach feedback for a student resume."""
    rev = db.query(ResumeReview).filter(ResumeReview.id == review_id).first()
    if not rev:
        raise NotFoundError("Resume review request not found")
    if coach_user.role.name == "coach" and rev.coach_id not in (None, coach_user.id):
        raise ForbiddenError("This resume review is assigned to another coach")

    rev.coach_id = coach_user.id
    rev.section_feedback = payload.section_feedback
    rev.overall_comments = payload.overall_comments.strip()
    rev.status = payload.status
    if payload.status == "completed":
        rev.completed_at = datetime.now(timezone.utc)
        create_notification(
            db,
            rev.student_id,
            category="feedback",
            title="Resume Review Completed",
            message=f"{coach_user.full_name} completed a detailed review of your resume.",
            action_url="/student/resumes",
            dedupe_key=f"resume_done:{rev.id}",
        )
    db.commit()
    return {"id": rev.id, "status": rev.status}
