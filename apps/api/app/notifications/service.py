"""Shared notification creation, activity/XP tracking, streaks, and achievement unlocking."""

from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.admin.models import AuditLog
from app.assessments.models import AssessmentAttempt
from app.bookings.models import CoachingBooking
from app.coding.models import CodingSubmission
from app.notifications.models import Achievement, ActivityLog, Notification, UserAchievement
from app.questions.models import QuestionAttempt
from app.study_plans.models import StudyTask
from app.users.models import User


def ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    """Attach UTC tzinfo when MySQL returns a naive datetime."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def create_notification(
    db: Session,
    user_id: int,
    category: str,
    title: str,
    message: str,
    action_url: Optional[str] = None,
    dedupe_key: Optional[str] = None,
) -> Optional[Notification]:
    """Persist a notification if user preferences allow and dedupe_key isn't repeated."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        return None

    prefs = user.notification_preferences or {}
    pref_map = {
        "booking": "booking_updates",
        "reminder": "session_reminders",
        "feedback": "feedback_alerts",
        "study": "study_reminders",
        "achievement": "achievement_alerts",
    }
    pref_key = pref_map.get(category)
    if pref_key and prefs.get(pref_key) is False:
        return None

    if dedupe_key:
        existing = (
            db.query(Notification)
            .filter(Notification.user_id == user_id, Notification.dedupe_key == dedupe_key)
            .first()
        )
        if existing:
            return existing

    notif = Notification(
        user_id=user_id,
        category=category,
        title=title,
        message=message,
        action_url=action_url,
        dedupe_key=dedupe_key,
    )
    db.add(notif)
    db.flush()
    return notif


def _update_user_streak(user: User, now: datetime) -> None:
    """Update daily study streak based on calendar dates."""
    today = now.date()
    last_dt = ensure_utc(user.last_activity_date)
    if last_dt is None:
        user.current_streak = 1
    else:
        last_date = last_dt.date()
        if last_date == today:
            if user.current_streak == 0:
                user.current_streak = 1
        elif last_date == today - timedelta(days=1):
            user.current_streak += 1
        else:
            user.current_streak = 1
    if user.current_streak > user.longest_streak:
        user.longest_streak = user.current_streak
    user.last_activity_date = now


def check_and_unlock_achievements(db: Session, user: User) -> list[Achievement]:
    """Evaluate deterministic milestone criteria and unlock earned achievements once."""
    now = datetime.now(timezone.utc)
    unlocked_ids = {
        ua.achievement_id
        for ua in db.query(UserAchievement.achievement_id)
        .filter(UserAchievement.user_id == user.id)
        .all()
    }
    achievements = db.query(Achievement).all()
    if not achievements:
        return []

    questions_count = (
        db.query(QuestionAttempt).filter(QuestionAttempt.student_id == user.id).count()
    )
    assessments_count = (
        db.query(AssessmentAttempt)
        .filter(
            AssessmentAttempt.student_id == user.id,
            AssessmentAttempt.status.in_(["submitted", "auto_submitted"]),
        )
        .count()
    )
    coding_accepted = (
        db.query(CodingSubmission)
        .filter(CodingSubmission.student_id == user.id, CodingSubmission.verdict == "ACCEPTED")
        .count()
    )
    coaching_done = (
        db.query(CoachingBooking)
        .filter(CoachingBooking.student_id == user.id, CoachingBooking.status == "completed")
        .count()
    )
    tasks_done = (
        db.query(StudyTask)
        .filter(StudyTask.student_id == user.id, StudyTask.status == "completed")
        .count()
    )

    metrics = {
        "questions_attempted": questions_count,
        "assessments_completed": assessments_count,
        "coding_accepted": coding_accepted,
        "coaching_completed": coaching_done,
        "study_tasks_completed": tasks_done,
        "streak_days": user.current_streak,
        "xp_points": user.xp_points,
    }

    newly_unlocked: list[Achievement] = []
    for ach in achievements:
        if ach.id in unlocked_ids:
            continue
        val = metrics.get(ach.criteria_type, 0)
        if val >= ach.threshold:
            db.add(
                UserAchievement(
                    user_id=user.id,
                    achievement_id=ach.id,
                    unlocked_at=now,
                )
            )
            user.xp_points += ach.xp_reward
            create_notification(
                db,
                user.id,
                category="achievement",
                title=f"Achievement Unlocked: {ach.name}",
                message=f"{ach.description} (+{ach.xp_reward} XP)",
                action_url="/student/achievements",
                dedupe_key=f"ach:{ach.code}",
            )
            newly_unlocked.append(ach)
    if newly_unlocked:
        db.flush()
    return newly_unlocked


def record_activity_and_xp(
    db: Session,
    user: User,
    activity_type: str,
    event_key: Optional[str],
    description: str,
    xp_points: int,
    metadata: Optional[dict] = None,
) -> bool:
    """Record a genuine activity event and award XP at most once per unique event_key."""
    now = datetime.now(timezone.utc)
    if event_key:
        existing = (
            db.query(ActivityLog)
            .filter(ActivityLog.user_id == user.id, ActivityLog.event_key == event_key)
            .first()
        )
        if existing:
            return False

    try:
        with db.begin_nested():
            log = ActivityLog(
                user_id=user.id,
                activity_type=activity_type,
                event_key=event_key,
                description=description,
                xp_awarded=xp_points,
                metadata_json=metadata or {},
            )
            db.add(log)
            db.flush()
    except IntegrityError:
        return False

    user.xp_points += xp_points
    _update_user_streak(user, now)
    db.flush()
    check_and_unlock_achievements(db, user)
    return True


def write_audit_log(
    db: Session,
    actor_user_id: Optional[int],
    action: str,
    entity_type: str,
    entity_id: Optional[str] = None,
    ip_address: Optional[str] = None,
    details: Optional[dict] = None,
) -> None:
    """Append an immutable administrative or security audit entry."""
    db.add(
        AuditLog(
            actor_user_id=actor_user_id,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id is not None else None,
            ip_address=ip_address,
            details=details or {},
        )
    )
    db.flush()
