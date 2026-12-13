"""Local background scheduler for upcoming interview reminders and overdue goal alerts."""

import logging
from datetime import date, datetime, timedelta, timezone

from apscheduler.schedulers.background import BackgroundScheduler

from app.bookings.models import CoachingBooking
from app.core.database import SessionLocal
from app.notifications.service import create_notification, ensure_utc
from app.study_plans.models import StudyTask

logger = logging.getLogger("interviewprep.scheduler")

_scheduler: BackgroundScheduler | None = None


def run_reminder_sweep() -> None:
    """Scan upcoming sessions (next 24h) and overdue study tasks, creating deduped reminders."""
    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc)
        soon = now + timedelta(hours=24)

        upcoming = (
            db.query(CoachingBooking)
            .filter(
                CoachingBooking.status.in_(["confirmed", "rescheduled"]),
                CoachingBooking.scheduled_start >= now - timedelta(minutes=15),
                CoachingBooking.scheduled_start <= soon,
            )
            .all()
        )
        for booking in upcoming:
            start_utc = ensure_utc(booking.scheduled_start) or now
            time_label = start_utc.strftime("%Y-%m-%d %H:%M UTC")
            create_notification(
                db,
                booking.student_id,
                category="reminder",
                title="Upcoming Coaching Session Reminder",
                message=f"Reminder: '{booking.topic_focus}' is scheduled for {time_label}.",
                action_url="/student/coaching",
                dedupe_key=f"session_rem_stu:{booking.id}",
            )
            create_notification(
                db,
                booking.coach_id,
                category="reminder",
                title="Upcoming Coaching Session Reminder",
                message=f"Reminder: Coaching session '{booking.topic_focus}' starts at {time_label}.",
                action_url="/coach/sessions",
                dedupe_key=f"session_rem_coach:{booking.id}",
            )

        today = date.today()
        overdue_tasks = (
            db.query(StudyTask)
            .filter(StudyTask.status == "pending", StudyTask.scheduled_date < today)
            .limit(100)
            .all()
        )
        by_student: dict[int, int] = {}
        for task in overdue_tasks:
            by_student[task.student_id] = by_student.get(task.student_id, 0) + 1

        for student_id, count in by_student.items():
            create_notification(
                db,
                student_id,
                category="study",
                title="Pending Study Plan Tasks",
                message=f"You have {count} unfinished study task(s) from earlier dates. Reschedule or complete them in your planner.",
                action_url="/student/planner",
                dedupe_key=f"overdue_tasks:{today.isoformat()}",
            )

        db.commit()
    except Exception as exc:
        logger.warning("Reminder sweep skipped or failed: %s", exc)
        db.rollback()
    finally:
        db.close()


def start_scheduler() -> None:
    """Start local background reminder scheduler and perform initial catch-up sweep."""
    global _scheduler
    if _scheduler is not None:
        return
    run_reminder_sweep()
    _scheduler = BackgroundScheduler(timezone="UTC")
    _scheduler.add_job(run_reminder_sweep, "interval", minutes=15, id="reminder_sweep")
    _scheduler.start()
    logger.info("Local background reminder scheduler started")


def stop_scheduler() -> None:
    """Gracefully shut down background scheduler."""
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
