"""Company-specific preparation profiles and admin pattern management routes."""

import re
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.assessments.models import Assessment
from app.companies.models import Company, CompanyQuestion
from app.core.database import get_db
from app.core.dependencies import get_current_user, require_admin
from app.core.exceptions import NotFoundError
from app.notifications.service import ensure_utc, write_audit_log
from app.questions.models import Question
from app.questions.router import serialize_question
from app.users.models import User

router = APIRouter(prefix="/companies", tags=["Companies"])


class CompanyCreateUpdate(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    industry: str = Field(default="Technology", max_length=120)
    overview: str = Field(..., min_length=10)
    available_roles: list[str] = Field(default_factory=list)
    recruitment_stages: list[dict] = Field(default_factory=list)
    technical_topics: list[str] = Field(default_factory=list)
    aptitude_topics: list[str] = Field(default_factory=list)
    hr_focus_areas: list[str] = Field(default_factory=list)
    preparation_checklist: list[str] = Field(default_factory=list)
    reference_links: list[dict] = Field(default_factory=list)
    official_info_note: str = Field(
        default="General preparation guidance curated for practice; verify official job postings for current hiring stages."
    )
    is_active: bool = True


def _serialize_company(c: Company) -> dict:
    return {
        "id": c.id,
        "name": c.name,
        "slug": c.slug,
        "industry": c.industry,
        "overview": c.overview,
        "available_roles": c.available_roles or [],
        "recruitment_stages": c.recruitment_stages or [],
        "technical_topics": c.technical_topics or [],
        "aptitude_topics": c.aptitude_topics or [],
        "hr_focus_areas": c.hr_focus_areas or [],
        "preparation_checklist": c.preparation_checklist or [],
        "reference_links": c.reference_links or [],
        "official_info_note": c.official_info_note,
        "pattern_verified_at": ensure_utc(c.pattern_verified_at),
        "updated_at": ensure_utc(c.updated_at),
        "is_active": c.is_active,
    }


@router.get("")
def list_companies(
    search: Optional[str] = Query(default=None, max_length=100),
    include_inactive: bool = False,
    db: Session = Depends(get_db),
):
    """List company preparation profiles."""
    query = db.query(Company)
    if not include_inactive:
        query = query.filter(Company.is_active.is_(True))
    if search:
        query = query.filter(Company.name.ilike(f"%{search.strip()}%"))
    rows = query.order_by(Company.name.asc()).all()
    return {"items": [_serialize_company(c) for c in rows]}


@router.get("/{company_id}")
def get_company_detail(
    company_id: int,
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return company preparation profile, linked practice questions, and assessments."""
    c = db.query(Company).filter(Company.id == company_id).first()
    if not c:
        raise NotFoundError("Company profile not found")

    q_ids = [
        cq[0]
        for cq in db.query(CompanyQuestion.question_id)
        .filter(CompanyQuestion.company_id == c.id)
        .all()
    ]
    questions = (
        db.query(Question)
        .filter(Question.id.in_(q_ids or [-1]), Question.status == "published")
        .limit(20)
        .all()
    )
    assessments = (
        db.query(Assessment)
        .filter(Assessment.company_id == c.id, Assessment.status == "published")
        .all()
    )

    data = _serialize_company(c)
    data["practice_questions"] = [serialize_question(q, include_answers=False) for q in questions]
    data["recommended_assessments"] = [
        {
            "id": a.id,
            "title": a.title,
            "duration_minutes": a.duration_minutes,
            "difficulty": a.difficulty,
        }
        for a in assessments
    ]
    return data


@router.post("", status_code=status.HTTP_201_CREATED)
def create_company(
    payload: CompanyCreateUpdate,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin endpoint to create a company preparation profile."""
    slug = re.sub(r"[^a-z0-9]+", "-", payload.name.lower()).strip("-")
    c = Company(
        name=payload.name.strip(),
        slug=slug,
        industry=payload.industry.strip(),
        overview=payload.overview.strip(),
        available_roles=payload.available_roles,
        recruitment_stages=payload.recruitment_stages,
        technical_topics=payload.technical_topics,
        aptitude_topics=payload.aptitude_topics,
        hr_focus_areas=payload.hr_focus_areas,
        preparation_checklist=payload.preparation_checklist,
        reference_links=payload.reference_links,
        official_info_note=payload.official_info_note,
        pattern_verified_at=datetime.now(timezone.utc),
        is_active=payload.is_active,
    )
    db.add(c)
    db.flush()
    write_audit_log(db, admin_user.id, "company.created", "company", str(c.id))
    db.commit()
    db.refresh(c)
    return _serialize_company(c)


@router.put("/{company_id}")
def update_company(
    company_id: int,
    payload: CompanyCreateUpdate,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin endpoint to update a company profile and recruitment stages."""
    c = db.query(Company).filter(Company.id == company_id).first()
    if not c:
        raise NotFoundError("Company profile not found")
    c.name = payload.name.strip()
    c.industry = payload.industry.strip()
    c.overview = payload.overview.strip()
    c.available_roles = payload.available_roles
    c.recruitment_stages = payload.recruitment_stages
    c.technical_topics = payload.technical_topics
    c.aptitude_topics = payload.aptitude_topics
    c.hr_focus_areas = payload.hr_focus_areas
    c.preparation_checklist = payload.preparation_checklist
    c.reference_links = payload.reference_links
    c.official_info_note = payload.official_info_note
    c.pattern_verified_at = datetime.now(timezone.utc)
    c.is_active = payload.is_active
    write_audit_log(db, admin_user.id, "company.updated", "company", str(c.id))
    db.commit()
    db.refresh(c)
    return _serialize_company(c)
