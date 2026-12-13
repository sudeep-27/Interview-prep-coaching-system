"""Student profile management and target role/company selection routes."""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.companies.models import Company, JobRole
from app.core.database import get_db
from app.core.dependencies import require_student
from app.core.exceptions import NotFoundError
from app.notifications.service import ensure_utc
from app.users.models import StudentProfile, User

router = APIRouter(prefix="/students", tags=["Students"])


class StudentProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    college_name: Optional[str] = Field(default=None, max_length=200)
    degree: Optional[str] = Field(default=None, max_length=120)
    graduation_year: Optional[int] = Field(default=None, ge=2000, le=2035)
    experience_level: Optional[str] = Field(default=None, max_length=40)
    target_job_role_id: Optional[int] = None
    target_company_id: Optional[int] = None
    target_interview_date: Optional[datetime] = None
    daily_study_minutes: Optional[int] = Field(default=None, ge=15, le=480)
    preferred_languages: Optional[list[str]] = None
    skills: Optional[list[str]] = None
    bio: Optional[str] = Field(default=None, max_length=2000)


def _serialize_student_profile(user: User, profile: StudentProfile, db: Session) -> dict:
    role_obj = (
        db.query(JobRole).filter(JobRole.id == profile.target_job_role_id).first()
        if profile.target_job_role_id
        else None
    )
    company_obj = (
        db.query(Company).filter(Company.id == profile.target_company_id).first()
        if profile.target_company_id
        else None
    )
    return {
        "user_id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "timezone": user.timezone,
        "college_name": profile.college_name,
        "degree": profile.degree,
        "graduation_year": profile.graduation_year,
        "experience_level": profile.experience_level,
        "target_job_role_id": profile.target_job_role_id,
        "target_job_role_title": role_obj.title if role_obj else None,
        "target_company_id": profile.target_company_id,
        "target_company_name": company_obj.name if company_obj else None,
        "target_interview_date": ensure_utc(profile.target_interview_date),
        "daily_study_minutes": profile.daily_study_minutes,
        "preferred_languages": profile.preferred_languages,
        "skills": profile.skills,
        "bio": profile.bio,
    }


@router.get("/profile")
def get_student_profile(
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Retrieve the authenticated student's preparation profile."""
    profile = (
        db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    )
    if not profile:
        profile = StudentProfile(user_id=current_user.id)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return _serialize_student_profile(current_user, profile, db)


@router.put("/profile")
def update_student_profile(
    payload: StudentProfileUpdate,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Update student academic details, target company, target job role, and study preferences."""
    profile = (
        db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    )
    if not profile:
        profile = StudentProfile(user_id=current_user.id)
        db.add(profile)

    if payload.target_job_role_id is not None:
        if not db.query(JobRole).filter(JobRole.id == payload.target_job_role_id).first():
            raise NotFoundError("Selected target job role does not exist")
    if payload.target_company_id is not None:
        if not db.query(Company).filter(Company.id == payload.target_company_id).first():
            raise NotFoundError("Selected target company does not exist")

    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()

    for field in (
        "college_name",
        "degree",
        "graduation_year",
        "experience_level",
        "target_job_role_id",
        "target_company_id",
        "target_interview_date",
        "daily_study_minutes",
        "preferred_languages",
        "skills",
        "bio",
    ):
        val = getattr(payload, field)
        if val is not None or field in payload.model_fields_set:
            setattr(profile, field, val)

    db.commit()
    db.refresh(profile)
    db.refresh(current_user)
    return _serialize_student_profile(current_user, profile, db)
