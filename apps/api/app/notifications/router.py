"""Notifications, achievements, personal records, and privacy-controlled leaderboard routes."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.assessments.models import AssessmentResult
from app.core.database import get_db
from app.core.dependencies import get_current_user, require_student
from app.core.exceptions import NotFoundError
from app.notifications.models import Achievement, Notification, UserAchievement
from app.notifications.service import check_and_unlock_achievements, ensure_utc
from app.questions.models import QuestionAttempt
from app.users.models import Role, User

router = APIRouter(prefix="/notifications", tags=["Notifications & Achievements"])


@router.get("")
def list_notifications(
    unread_only: bool = False,
    limit: int = Query(default=30, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List persistent notifications and unread count for the authenticated user."""
    query = db.query(Notification).filter(Notification.user_id == current_user.id)
    if unread_only:
        query = query.filter(Notification.is_read.is_(False))
    rows = query.order_by(Notification.created_at.desc()).limit(limit).all()
    unread_count = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id, Notification.is_read.is_(False))
        .count()
    )
    return {
        "unread_count": unread_count,
        "items": [
            {
                "id": n.id,
                "category": n.category,
                "title": n.title,
                "message": n.message,
                "action_url": n.action_url,
                "is_read": n.is_read,
                "read_at": ensure_utc(n.read_at),
                "created_at": ensure_utc(n.created_at),
            }
            for n in rows
        ],
    }


@router.post("/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Mark a single notification as read."""
    notif = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.user_id == current_user.id)
        .first()
    )
    if not notif:
        raise NotFoundError("Notification not found")
    if not notif.is_read:
        notif.is_read = True
        notif.read_at = datetime.now(timezone.utc)
        db.commit()
    return {"id": notif.id, "is_read": True}


@router.post("/read-all")
def mark_all_notifications_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Mark all unread notifications as read."""
    now = datetime.now(timezone.utc)
    db.query(Notification).filter(
        Notification.user_id == current_user.id, Notification.is_read.is_(False)
    ).update({"is_read": True, "read_at": now})
    db.commit()
    return {"message": "All notifications marked as read"}


@router.get("/achievements/me")
def get_my_achievements(
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Return student's unlocked badges, locked milestones, personal records, and optional leaderboard."""
    check_and_unlock_achievements(db, current_user)
    db.commit()

    all_ach = db.query(Achievement).order_by(Achievement.threshold.asc()).all()
    unlocked_map = {
        ua.achievement_id: ua
        for ua in db.query(UserAchievement)
        .filter(UserAchievement.user_id == current_user.id)
        .all()
    }
    best_assmt = (
        db.query(AssessmentResult)
        .filter(AssessmentResult.student_id == current_user.id)
        .order_by(AssessmentResult.percentage.desc())
        .first()
    )
    total_solved = (
        db.query(QuestionAttempt)
        .filter(QuestionAttempt.student_id == current_user.id, QuestionAttempt.is_correct.is_(True))
        .count()
    )

    leaderboard = []
    if current_user.leaderboard_opt_in:
        top_students = (
            db.query(User)
            .join(Role, User.role_id == Role.id)
            .filter(
                Role.name == "student",
                User.status == "active",
                User.leaderboard_opt_in.is_(True),
            )
            .order_by(User.xp_points.desc(), User.longest_streak.desc())
            .limit(15)
            .all()
        )
        leaderboard = [
            {
                "rank": idx + 1,
                "user_id": u.id,
                "full_name": u.full_name,
                "xp_points": u.xp_points,
                "current_streak": u.current_streak,
                "is_current_user": u.id == current_user.id,
            }
            for idx, u in enumerate(top_students)
        ]

    return {
        "xp_points": current_user.xp_points,
        "current_streak": current_user.current_streak,
        "longest_streak": current_user.longest_streak,
        "leaderboard_opt_in": current_user.leaderboard_opt_in,
        "personal_records": {
            "longest_streak_days": current_user.longest_streak,
            "best_assessment_percentage": float(best_assmt.percentage) if best_assmt else None,
            "total_correct_answers": total_solved,
        },
        "achievements": [
            {
                "id": a.id,
                "code": a.code,
                "name": a.name,
                "description": a.description,
                "badge_icon": a.badge_icon,
                "xp_reward": a.xp_reward,
                "unlocked": a.id in unlocked_map,
                "unlocked_at": ensure_utc(unlocked_map[a.id].unlocked_at) if a.id in unlocked_map else None,
            }
            for a in all_ach
        ],
        "leaderboard": leaderboard,
    }
