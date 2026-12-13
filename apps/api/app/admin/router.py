"""Administration dashboard, user/coach approval management, moderation, settings, and audit logs."""

import re
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.admin.models import AuditLog, SystemSetting
from app.assessments.models import Assessment, AssessmentAttempt, AssessmentResult
from app.bookings.models import CoachingBooking
from app.core.database import get_db
from app.core.dependencies import require_admin
from app.core.exceptions import AppError, ConflictError, NotFoundError
from app.core.pagination import build_paginated
from app.notifications.service import create_notification, ensure_utc, write_audit_log
from app.questions.models import Category, Question, QuestionAttempt, QuestionReport, Topic
from app.users.models import CoachApplication, CoachProfile, RefreshSession, Role, User

router = APIRouter(prefix="/admin", tags=["Administration"])


class UpdateUserStatusRequest(BaseModel):
    status: str = Field(..., pattern="^(active|suspended|deactivated)$")
    reason: Optional[str] = Field(default=None, max_length=500)


class ReviewCoachApplicationRequest(BaseModel):
    decision: str = Field(..., pattern="^(approved|rejected)$")
    review_notes: Optional[str] = Field(default=None, max_length=1500)


class CategoryCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    domain_type: str = Field(..., pattern="^(technical|aptitude|hr)$")
    description: Optional[str] = None


class TopicCreateRequest(BaseModel):
    category_id: int
    name: str = Field(..., min_length=2, max_length=150)
    description: Optional[str] = None


class ResolveReportRequest(BaseModel):
    status: str = Field(..., pattern="^(resolved|dismissed)$")
    resolution_notes: str = Field(..., min_length=3, max_length=1000)


class SystemSettingUpdateRequest(BaseModel):
    setting_value: dict
    description: Optional[str] = None


@router.get("/dashboard")
def get_admin_dashboard(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Real database-derived system-wide analytics for administrators."""
    roles = {r.name: r.id for r in db.query(Role).all()}
    stu_role = roles.get("student", -1)
    coach_role = roles.get("coach", -1)

    total_students = db.query(User).filter(User.role_id == stu_role).count()
    active_students = db.query(User).filter(User.role_id == stu_role, User.status == "active").count()
    total_coaches = db.query(User).filter(User.role_id == coach_role, User.status == "active").count()
    pending_coach_approvals = (
        db.query(CoachApplication).filter(CoachApplication.status == "pending").count()
    )
    published_questions = db.query(Question).filter(Question.status == "published").count()
    total_assessments = db.query(Assessment).filter(Assessment.status == "published").count()
    total_assessment_attempts = db.query(AssessmentAttempt).count()
    results = db.query(AssessmentResult).all()
    avg_assessment_pct = (
        round(sum(float(r.percentage) for r in results) / len(results), 1) if results else None
    )

    total_bookings = db.query(CoachingBooking).count()
    completed_bookings = (
        db.query(CoachingBooking).filter(CoachingBooking.status == "completed").count()
    )
    completion_rate = (
        round((completed_bookings / total_bookings) * 100.0, 1) if total_bookings else None
    )

    # Most practised subjects & common weak topics
    attempts = db.query(QuestionAttempt).all()
    q_map = {}
    if attempts:
        q_map = {
            q.id: q
            for q in db.query(Question)
            .options(joinedload(Question.topic))
            .filter(Question.id.in_(list({a.question_id for a in attempts})))
            .all()
        }
    topic_agg: dict[str, dict] = {}
    for a in attempts:
        q = q_map.get(a.question_id)
        if not q or not q.topic:
            continue
        entry = topic_agg.setdefault(
            q.topic.name, {"topic": q.topic.name, "attempts": 0, "graded": 0, "correct": 0}
        )
        entry["attempts"] += 1
        if a.is_correct is not None:
            entry["graded"] += 1
            if a.is_correct:
                entry["correct"] += 1

    most_practised = sorted(topic_agg.values(), key=lambda x: x["attempts"], reverse=True)[:6]
    weak_topics = []
    for entry in topic_agg.values():
        if entry["graded"] >= 3:
            acc = round((entry["correct"] / entry["graded"]) * 100.0, 1)
            if acc < 65.0:
                weak_topics.append({"topic": entry["topic"], "accuracy": acc, "attempts": entry["graded"]})
    weak_topics.sort(key=lambda x: x["accuracy"])

    recent_audit = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(10).all()
    actor_ids = [a.actor_user_id for a in recent_audit if a.actor_user_id]
    actor_map = (
        {u.id: u.full_name for u in db.query(User).filter(User.id.in_(actor_ids)).all()}
        if actor_ids
        else {}
    )

    open_reports = db.query(QuestionReport).filter(QuestionReport.status == "open").count()

    return {
        "kpis": {
            "total_students": total_students,
            "active_students": active_students,
            "total_coaches": total_coaches,
            "pending_coach_approvals": pending_coach_approvals,
            "published_questions": published_questions,
            "total_assessments": total_assessments,
            "assessment_attempts": total_assessment_attempts,
            "average_assessment_percentage": avg_assessment_pct,
            "coaching_completion_rate": completion_rate,
            "open_question_reports": open_reports,
        },
        "most_practised_subjects": most_practised,
        "common_weak_topics": weak_topics[:6],
        "recent_activities": [
            {
                "id": log.id,
                "actor": actor_map.get(log.actor_user_id, "System"),
                "action": log.action,
                "entity_type": log.entity_type,
                "entity_id": log.entity_id,
                "created_at": ensure_utc(log.created_at),
            }
            for log in recent_audit
        ],
    }


@router.get("/users")
def list_users(
    search: Optional[str] = Query(default=None, max_length=120),
    role: Optional[str] = None,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Search, filter, and paginate all user accounts."""
    query = db.query(User).join(Role, User.role_id == Role.id).options(joinedload(User.role))
    if role:
        query = query.filter(Role.name == role)
    if status_filter:
        query = query.filter(User.status == status_filter)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(or_(User.full_name.ilike(pattern), User.email.ilike(pattern)))

    total = query.count()
    rows = query.order_by(User.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return build_paginated(
        [
            {
                "id": u.id,
                "full_name": u.full_name,
                "email": u.email,
                "role": u.role.name if u.role else "",
                "status": u.status,
                "xp_points": u.xp_points,
                "last_login_at": ensure_utc(u.last_login_at),
                "created_at": ensure_utc(u.created_at),
                "is_seed_data": u.is_seed_data,
            }
            for u in rows
        ],
        total,
        page,
        page_size,
    )


@router.patch("/users/{user_id}/status")
def update_user_status(
    user_id: int,
    payload: UpdateUserStatusRequest,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Activate, suspend, or deactivate a user account."""
    if user_id == admin_user.id and payload.status != "active":
        raise AppError("Administrators cannot suspend or deactivate their own active account")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise NotFoundError("User not found")
    user.status = payload.status
    if payload.status != "active":
        db.query(RefreshSession).filter(
            RefreshSession.user_id == user.id,
            RefreshSession.revoked_at.is_(None),
        ).update({"revoked_at": datetime.now(timezone.utc)})

    write_audit_log(
        db,
        actor_user_id=admin_user.id,
        action="user.status_updated",
        entity_type="user",
        entity_id=str(user.id),
        details={"status": payload.status, "reason": payload.reason},
    )
    db.commit()
    return {"id": user.id, "status": user.status}


@router.get("/roles")
def list_roles(_admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """List system roles and permissions."""
    roles = db.query(Role).order_by(Role.id.asc()).all()
    return {
        "items": [
            {"id": r.id, "name": r.name, "description": r.description, "permissions": r.permissions}
            for r in roles
        ]
    }


@router.get("/coach-applications")
def list_coach_applications(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """List coach applications for admin approval/rejection."""
    query = db.query(CoachApplication)
    if status_filter:
        query = query.filter(CoachApplication.status == status_filter)
    rows = query.order_by(CoachApplication.created_at.desc()).all()
    user_map = {
        u.id: u for u in db.query(User).filter(User.id.in_([r.user_id for r in rows] or [-1])).all()
    }
    return {
        "items": [
            {
                "id": app.id,
                "user_id": app.user_id,
                "full_name": user_map[app.user_id].full_name if app.user_id in user_map else "",
                "email": user_map[app.user_id].email if app.user_id in user_map else "",
                "designation": app.designation,
                "organization": app.organization,
                "years_of_experience": app.years_of_experience,
                "expertise_areas": app.expertise_areas or [],
                "qualifications": app.qualifications,
                "motivation": app.motivation,
                "linkedin_or_portfolio": app.linkedin_or_portfolio,
                "status": app.status,
                "review_notes": app.review_notes,
                "created_at": ensure_utc(app.created_at),
            }
            for app in rows
        ]
    }


@router.post("/coach-applications/{application_id}/review")
def review_coach_application(
    application_id: int,
    payload: ReviewCoachApplicationRequest,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Approve or reject a coach application."""
    app = db.query(CoachApplication).filter(CoachApplication.id == application_id).first()
    if not app:
        raise NotFoundError("Coach application not found")
    if app.status != "pending":
        raise ConflictError(f"Application has already been {app.status}")

    user = db.query(User).filter(User.id == app.user_id).one()
    app.status = payload.decision
    app.review_notes = payload.review_notes
    app.reviewed_by_id = admin_user.id
    app.reviewed_at = datetime.now(timezone.utc)

    if payload.decision == "approved":
        user.status = "active"
        profile = db.query(CoachProfile).filter(CoachProfile.user_id == user.id).first()
        if profile:
            profile.is_accepting_bookings = True
        create_notification(
            db,
            user.id,
            category="booking",
            title="Coach Application Approved",
            message="Your coach application has been approved. Configure your availability to begin mentoring.",
            action_url="/coach/availability",
            dedupe_key=f"coach_approved:{app.id}",
        )
    else:
        user.status = "deactivated"

    write_audit_log(
        db,
        actor_user_id=admin_user.id,
        action=f"coach_application.{payload.decision}",
        entity_type="coach_application",
        entity_id=str(app.id),
        details={"notes": payload.review_notes},
    )
    db.commit()
    return {"id": app.id, "status": app.status, "user_status": user.status}


@router.post("/categories", status_code=status.HTTP_201_CREATED)
def create_category(
    payload: CategoryCreateRequest,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    slug = re.sub(r"[^a-z0-9]+", "-", payload.name.lower()).strip("-")
    if db.query(Category).filter(Category.slug == slug).first():
        raise ConflictError("Category already exists")
    cat = Category(
        name=payload.name.strip(),
        slug=slug,
        domain_type=payload.domain_type,
        description=payload.description,
    )
    db.add(cat)
    db.flush()
    write_audit_log(db, admin_user.id, "category.created", "category", str(cat.id))
    db.commit()
    return {"id": cat.id, "name": cat.name, "slug": cat.slug}


@router.post("/topics", status_code=status.HTTP_201_CREATED)
def create_topic(
    payload: TopicCreateRequest,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if not db.query(Category).filter(Category.id == payload.category_id).first():
        raise NotFoundError("Category not found")
    slug = re.sub(r"[^a-z0-9]+", "-", payload.name.lower()).strip("-")
    topic = Topic(
        category_id=payload.category_id,
        name=payload.name.strip(),
        slug=slug,
        description=payload.description,
    )
    db.add(topic)
    db.flush()
    write_audit_log(db, admin_user.id, "topic.created", "topic", str(topic.id))
    db.commit()
    return {"id": topic.id, "name": topic.name, "slug": topic.slug}


@router.get("/question-reports")
def list_question_reports(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """List reported questions for moderation."""
    query = db.query(QuestionReport)
    if status_filter:
        query = query.filter(QuestionReport.status == status_filter)
    rows = query.order_by(QuestionReport.created_at.desc()).limit(100).all()
    q_map = {
        q.id: q.title
        for q in db.query(Question).filter(Question.id.in_([r.question_id for r in rows] or [-1])).all()
    }
    u_map = {
        u.id: u.full_name
        for u in db.query(User).filter(User.id.in_([r.reported_by_id for r in rows] or [-1])).all()
    }
    return {
        "items": [
            {
                "id": r.id,
                "question_id": r.question_id,
                "question_title": q_map.get(r.question_id, f"Question #{r.question_id}"),
                "reported_by_name": u_map.get(r.reported_by_id, "Student"),
                "reason": r.reason,
                "details": r.details,
                "status": r.status,
                "resolution_notes": r.resolution_notes,
                "created_at": ensure_utc(r.created_at),
            }
            for r in rows
        ]
    }


@router.post("/question-reports/{report_id}/resolve")
def resolve_question_report(
    report_id: int,
    payload: ResolveReportRequest,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Resolve or dismiss a student-reported question issue."""
    rep = db.query(QuestionReport).filter(QuestionReport.id == report_id).first()
    if not rep:
        raise NotFoundError("Report not found")
    rep.status = payload.status
    rep.resolution_notes = payload.resolution_notes.strip()
    rep.resolved_by_id = admin_user.id
    write_audit_log(
        db,
        admin_user.id,
        f"question_report.{payload.status}",
        "question_report",
        str(rep.id),
    )
    db.commit()
    return {"id": rep.id, "status": rep.status}


@router.get("/settings")
def list_system_settings(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """List configurable system settings (readiness weights, recommendation thresholds, etc.)."""
    rows = db.query(SystemSetting).order_by(SystemSetting.setting_key.asc()).all()
    return {
        "items": [
            {
                "setting_key": s.setting_key,
                "setting_value": s.setting_value,
                "description": s.description,
                "updated_at": ensure_utc(s.updated_at),
            }
            for s in rows
        ]
    }


@router.put("/settings/{setting_key}")
def update_system_setting(
    setting_key: str,
    payload: SystemSettingUpdateRequest,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Create or update a configurable system setting."""
    s = db.query(SystemSetting).filter(SystemSetting.setting_key == setting_key).first()
    if not s:
        s = SystemSetting(
            setting_key=setting_key,
            setting_value=payload.setting_value,
            description=payload.description or f"Setting {setting_key}",
            updated_by_id=admin_user.id,
        )
        db.add(s)
    else:
        s.setting_value = payload.setting_value
        if payload.description is not None:
            s.description = payload.description
        s.updated_by_id = admin_user.id

    write_audit_log(
        db,
        admin_user.id,
        "system_setting.updated",
        "system_setting",
        setting_key,
        details=payload.setting_value,
    )
    db.commit()
    return {"setting_key": s.setting_key, "setting_value": s.setting_value}


@router.get("/audit-logs")
def list_audit_logs(
    action: Optional[str] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=1, le=100),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Paginated audit log viewer for administrators."""
    query = db.query(AuditLog)
    if action:
        query = query.filter(AuditLog.action.ilike(f"%{action.strip()}%"))
    total = query.count()
    rows = query.order_by(AuditLog.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    actor_ids = [r.actor_user_id for r in rows if r.actor_user_id]
    actor_map = (
        {u.id: u.email for u in db.query(User).filter(User.id.in_(actor_ids)).all()}
        if actor_ids
        else {}
    )
    return build_paginated(
        [
            {
                "id": r.id,
                "actor_email": actor_map.get(r.actor_user_id, "system"),
                "action": r.action,
                "entity_type": r.entity_type,
                "entity_id": r.entity_id,
                "ip_address": r.ip_address,
                "details": r.details,
                "created_at": ensure_utc(r.created_at),
            }
            for r in rows
        ],
        total,
        page,
        page_size,
    )
