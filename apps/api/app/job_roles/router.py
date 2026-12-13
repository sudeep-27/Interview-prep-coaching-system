"""Job-role-specific preparation tracks with progress calculation."""

import re
from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.assessments.models import Assessment
from app.coding.models import CodingProblem
from app.companies.models import JobRole, JobRoleTopic
from app.core.database import get_db
from app.core.dependencies import get_current_user, require_admin
from app.core.exceptions import NotFoundError
from app.notifications.service import write_audit_log
from app.questions.models import Question, QuestionAttempt, Topic
from app.questions.router import serialize_question
from app.resources.models import LearningResource
from app.users.models import User

router = APIRouter(prefix="/job-roles", tags=["Job Roles"])


class JobRoleCreateUpdate(BaseModel):
    title: str = Field(..., min_length=2, max_length=150)
    overview: str = Field(..., min_length=10)
    required_skills: list[str] = Field(default_factory=list)
    recommended_subjects: list[str] = Field(default_factory=list)
    preparation_milestones: list[dict] = Field(default_factory=list)
    topic_ids: list[int] = Field(default_factory=list)
    is_active: bool = True


@router.get("")
def list_job_roles(
    search: Optional[str] = Query(default=None, max_length=100),
    include_inactive: bool = False,
    db: Session = Depends(get_db),
):
    """List configurable job-role preparation tracks."""
    query = db.query(JobRole)
    if not include_inactive:
        query = query.filter(JobRole.is_active.is_(True))
    if search:
        query = query.filter(JobRole.title.ilike(f"%{search.strip()}%"))
    rows = query.order_by(JobRole.title.asc()).all()
    return {
        "items": [
            {
                "id": r.id,
                "title": r.title,
                "slug": r.slug,
                "overview": r.overview,
                "required_skills": r.required_skills or [],
                "recommended_subjects": r.recommended_subjects or [],
                "preparation_milestones": r.preparation_milestones or [],
                "is_active": r.is_active,
            }
            for r in rows
        ]
    }


@router.get("/{role_id}")
def get_job_role_detail(
    role_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get role track details, mapped subjects, assessments, resources, and student progress."""
    jr = db.query(JobRole).filter(JobRole.id == role_id).first()
    if not jr:
        raise NotFoundError("Job role track not found")

    topic_links = (
        db.query(JobRoleTopic, Topic)
        .join(Topic, JobRoleTopic.topic_id == Topic.id)
        .filter(JobRoleTopic.job_role_id == jr.id)
        .all()
    )
    topic_ids = [t.id for _l, t in topic_links]

    # Compute student progress across mapped topics
    topic_progress = []
    if topic_ids:
        attempts = (
            db.query(QuestionAttempt, Question.topic_id)
            .join(Question, QuestionAttempt.question_id == Question.id)
            .filter(
                QuestionAttempt.student_id == current_user.id,
                Question.topic_id.in_(topic_ids),
            )
            .all()
        )
        for _l, t in topic_links:
            t_atts = [a for a, tid in attempts if tid == t.id]
            correct = sum(1 for a in t_atts if a.is_correct is True)
            acc = round((correct / len(t_atts)) * 100.0, 1) if t_atts else None
            topic_progress.append(
                {
                    "topic_id": t.id,
                    "topic_name": t.name,
                    "attempts": len(t_atts),
                    "accuracy": acc,
                }
            )

    questions = (
        db.query(Question)
        .filter(Question.topic_id.in_(topic_ids or [-1]), Question.status == "published")
        .limit(15)
        .all()
    )
    assessments = (
        db.query(Assessment)
        .filter(Assessment.job_role_id == jr.id, Assessment.status == "published")
        .all()
    )
    resources = (
        db.query(LearningResource)
        .filter(LearningResource.topic_id.in_(topic_ids or [-1]), LearningResource.status == "published")
        .limit(12)
        .all()
    )
    coding_problems = (
        db.query(CodingProblem)
        .filter(CodingProblem.topic_id.in_(topic_ids or [-1]), CodingProblem.status == "published")
        .limit(10)
        .all()
    )

    covered_topics = sum(1 for tp in topic_progress if tp["attempts"] > 0)
    overall_coverage = round((covered_topics / len(topic_progress)) * 100.0, 1) if topic_progress else 0.0

    return {
        "id": jr.id,
        "title": jr.title,
        "slug": jr.slug,
        "overview": jr.overview,
        "required_skills": jr.required_skills or [],
        "recommended_subjects": jr.recommended_subjects or [],
        "preparation_milestones": jr.preparation_milestones or [],
        "coverage_percentage": overall_coverage,
        "topic_progress": topic_progress,
        "sample_questions": [serialize_question(q, include_answers=False) for q in questions],
        "assessments": [
            {"id": a.id, "title": a.title, "duration_minutes": a.duration_minutes, "difficulty": a.difficulty}
            for a in assessments
        ],
        "resources": [
            {"id": r.id, "title": r.title, "resource_type": r.resource_type, "difficulty": r.difficulty}
            for r in resources
        ],
        "coding_problems": [
            {"id": cp.id, "title": cp.title, "problem_type": cp.problem_type, "difficulty": cp.difficulty}
            for cp in coding_problems
        ],
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_job_role(
    payload: JobRoleCreateUpdate,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    slug = re.sub(r"[^a-z0-9]+", "-", payload.title.lower()).strip("-")
    jr = JobRole(
        title=payload.title.strip(),
        slug=slug,
        overview=payload.overview.strip(),
        required_skills=payload.required_skills,
        recommended_subjects=payload.recommended_subjects,
        preparation_milestones=payload.preparation_milestones,
        is_active=payload.is_active,
    )
    db.add(jr)
    db.flush()
    for tid in set(payload.topic_ids):
        db.add(JobRoleTopic(job_role_id=jr.id, topic_id=tid))
    write_audit_log(db, admin_user.id, "job_role.created", "job_role", str(jr.id))
    db.commit()
    return {"id": jr.id, "title": jr.title, "slug": jr.slug}


@router.put("/{role_id}")
def update_job_role(
    role_id: int,
    payload: JobRoleCreateUpdate,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    jr = db.query(JobRole).filter(JobRole.id == role_id).first()
    if not jr:
        raise NotFoundError("Job role track not found")
    jr.title = payload.title.strip()
    jr.overview = payload.overview.strip()
    jr.required_skills = payload.required_skills
    jr.recommended_subjects = payload.recommended_subjects
    jr.preparation_milestones = payload.preparation_milestones
    jr.is_active = payload.is_active
    db.query(JobRoleTopic).filter(JobRoleTopic.job_role_id == jr.id).delete()
    for tid in set(payload.topic_ids):
        db.add(JobRoleTopic(job_role_id=jr.id, topic_id=tid))
    write_audit_log(db, admin_user.id, "job_role.updated", "job_role", str(jr.id))
    db.commit()
    return {"id": jr.id, "title": jr.title, "is_active": jr.is_active}
