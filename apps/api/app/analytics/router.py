"""Student dashboard summary and comprehensive performance analytics (100% database-derived)."""

from datetime import date, datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session, joinedload

from app.admin.models import SystemSetting
from app.assessments.models import Assessment, AssessmentAttempt, AssessmentResult
from app.bookings.models import CoachingBooking
from app.coding.models import CodingSubmission
from app.core.database import get_db
from app.core.dependencies import require_student
from app.interviews.models import InterviewEvaluation, MockInterview
from app.notifications.models import ActivityLog
from app.notifications.service import ensure_utc
from app.questions.models import Category, Question, QuestionAttempt
from app.recommendations.router import compute_student_recommendations
from app.study_plans.models import Assignment, PreparationGoal, StudyTask
from app.users.models import StudentProfile, User

router = APIRouter(prefix="/analytics", tags=["Analytics & Dashboard"])

DEFAULT_READINESS_WEIGHTS = {
    "technical_assessments": 35.0,
    "aptitude": 20.0,
    "coding": 20.0,
    "coach_mock_interviews": 15.0,
    "study_goals": 10.0,
}


def get_readiness_weights(db: Session) -> dict[str, float]:
    setting = (
        db.query(SystemSetting)
        .filter(SystemSetting.setting_key == "readiness_weights")
        .first()
    )
    if not setting or not isinstance(setting.setting_value, dict):
        return dict(DEFAULT_READINESS_WEIGHTS)
    merged = dict(DEFAULT_READINESS_WEIGHTS)
    for k, v in setting.setting_value.items():
        if k in merged:
            merged[k] = float(v)
    return merged


def compute_readiness_breakdown(db: Session, user_id: int) -> dict:
    """Compute weighted interview readiness score, handling missing components transparently."""
    weights = get_readiness_weights(db)

    # 1. Technical assessments + technical practice
    tech_results = (
        db.query(AssessmentResult)
        .join(Assessment, AssessmentResult.assessment_id == Assessment.id)
        .filter(
            AssessmentResult.student_id == user_id,
            Assessment.assessment_type.in_(["technical", "subject", "company", "full_length"]),
        )
        .all()
    )
    tech_score = (
        round(sum(float(r.percentage) for r in tech_results) / len(tech_results), 2)
        if tech_results
        else None
    )

    # 2. Aptitude performance (assessments + practice attempts)
    apt_results = (
        db.query(AssessmentResult)
        .join(Assessment, AssessmentResult.assessment_id == Assessment.id)
        .filter(
            AssessmentResult.student_id == user_id,
            Assessment.assessment_type == "aptitude",
        )
        .all()
    )
    apt_attempts = (
        db.query(QuestionAttempt)
        .join(Question, QuestionAttempt.question_id == Question.id)
        .join(Category, Question.category_id == Category.id)
        .filter(
            QuestionAttempt.student_id == user_id,
            Category.domain_type == "aptitude",
            QuestionAttempt.is_correct.is_not(None),
        )
        .all()
    )
    if apt_results:
        apt_score = round(sum(float(r.percentage) for r in apt_results) / len(apt_results), 2)
    elif apt_attempts:
        apt_score = round(
            (sum(1 for a in apt_attempts if a.is_correct) / len(apt_attempts)) * 100.0, 2
        )
    else:
        apt_score = None

    # 3. Coding performance (unique problems accepted / attempted automated submissions)
    coding_subs = (
        db.query(CodingSubmission)
        .filter(
            CodingSubmission.student_id == user_id,
            CodingSubmission.verdict.notin_(["EXECUTION_UNAVAILABLE", "PENDING_COACH_REVIEW"]),
        )
        .all()
    )
    if coding_subs:
        accepted = sum(1 for s in coding_subs if s.verdict == "ACCEPTED")
        coding_score = round((accepted / len(coding_subs)) * 100.0, 2)
    else:
        coding_score = None

    # 4. Coach-evaluated mock interviews
    evals = db.query(InterviewEvaluation).filter(InterviewEvaluation.student_id == user_id).all()
    coach_score = (
        round(sum(float(e.overall_score) for e in evals) / len(evals), 2) if evals else None
    )

    # 5. Study goal & task completion
    tasks = db.query(StudyTask).filter(StudyTask.student_id == user_id).all()
    goals = db.query(PreparationGoal).filter(PreparationGoal.student_id == user_id).all()
    if tasks or goals:
        total_items = len(tasks) + len(goals)
        done_items = sum(1 for t in tasks if t.status == "completed") + sum(
            1 for g in goals if g.is_completed
        )
        goal_score = round((done_items / total_items) * 100.0, 2)
    else:
        goal_score = None

    components = [
        {
            "key": "technical_assessments",
            "label": "Technical Assessments",
            "weight": weights["technical_assessments"],
            "score": tech_score,
            "status": "measured" if tech_score is not None else "insufficient_data",
        },
        {
            "key": "aptitude",
            "label": "Aptitude Performance",
            "weight": weights["aptitude"],
            "score": apt_score,
            "status": "measured" if apt_score is not None else "insufficient_data",
        },
        {
            "key": "coding",
            "label": "Coding & SQL Practice",
            "weight": weights["coding"],
            "score": coding_score,
            "status": "measured" if coding_score is not None else "insufficient_data",
        },
        {
            "key": "coach_mock_interviews",
            "label": "Coach-Evaluated Mock Interviews",
            "weight": weights["coach_mock_interviews"],
            "score": coach_score,
            "status": "measured" if coach_score is not None else "insufficient_data",
        },
        {
            "key": "study_goals",
            "label": "Study Goals & Tasks",
            "weight": weights["study_goals"],
            "score": goal_score,
            "status": "measured" if goal_score is not None else "insufficient_data",
        },
    ]

    measured = [c for c in components if c["score"] is not None]
    if not measured:
        overall = None
        note = "Insufficient data: complete practice questions, assessments, or study goals to generate your preparation readiness indicator."
    else:
        active_weight = sum(c["weight"] for c in measured)
        overall = round(sum(c["score"] * c["weight"] for c in measured) / active_weight, 1)
        missing_count = len(components) - len(measured)
        note = (
            f"Normalized across {len(measured)}/{len(components)} measured components "
            f"({missing_count} component(s) currently have insufficient data and are excluded rather than treated as zero). "
            "This indicator reflects recorded preparation progress, not a guarantee of hiring outcomes."
        )

    return {
        "overall_score": overall,
        "measured_components": len(measured),
        "total_components": len(components),
        "components": components,
        "methodology_note": note,
    }


@router.get("/student/dashboard")
def get_student_dashboard(
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Real database-derived personalized student dashboard payload."""
    now = datetime.now(timezone.utc)
    attempts = (
        db.query(QuestionAttempt)
        .filter(QuestionAttempt.student_id == current_user.id)
        .all()
    )
    graded_attempts = [a for a in attempts if a.is_correct is not None]
    correct_attempts = sum(1 for a in graded_attempts if a.is_correct)
    accuracy_pct = (
        round((correct_attempts / len(graded_attempts)) * 100.0, 1) if graded_attempts else None
    )

    completed_assessments = (
        db.query(AssessmentAttempt)
        .filter(
            AssessmentAttempt.student_id == current_user.id,
            AssessmentAttempt.status.in_(["submitted", "auto_submitted"]),
        )
        .count()
    )
    upcoming_sessions = (
        db.query(CoachingBooking)
        .filter(
            CoachingBooking.student_id == current_user.id,
            CoachingBooking.status.in_(["requested", "confirmed", "rescheduled"]),
            CoachingBooking.scheduled_start >= now,
        )
        .order_by(CoachingBooking.scheduled_start.asc())
        .limit(5)
        .all()
    )
    completed_mocks = (
        db.query(MockInterview)
        .filter(
            MockInterview.student_id == current_user.id,
            MockInterview.status.in_(["completed", "evaluated"]),
        )
        .count()
    )
    goals = db.query(PreparationGoal).filter(PreparationGoal.student_id == current_user.id).all()
    pending_assignments = (
        db.query(Assignment)
        .filter(Assignment.student_id == current_user.id, Assignment.status == "assigned")
        .count()
    )

    # Topic-wise performance
    q_map = {}
    if graded_attempts:
        q_map = {
            q.id: q
            for q in db.query(Question)
            .options(joinedload(Question.topic))
            .filter(Question.id.in_(list({a.question_id for a in graded_attempts})))
            .all()
        }
    topic_agg: dict[str, dict] = {}
    for a in graded_attempts:
        q = q_map.get(a.question_id)
        t_name = q.topic.name if q and q.topic else "General"
        entry = topic_agg.setdefault(t_name, {"topic": t_name, "attempts": 0, "correct": 0})
        entry["attempts"] += 1
        if a.is_correct:
            entry["correct"] += 1
    topic_performance = [
        {
            "topic": v["topic"],
            "attempts": v["attempts"],
            "correct": v["correct"],
            "accuracy": round((v["correct"] / v["attempts"]) * 100.0, 1),
        }
        for v in topic_agg.values()
    ]
    topic_performance.sort(key=lambda x: x["accuracy"])
    weak_topics = [t for t in topic_performance if t["accuracy"] < 60.0][:5]

    # Weekly activity trend (last 7 days)
    seven_days_ago = now - timedelta(days=6)
    daily_counts: dict[str, int] = {
        (seven_days_ago + timedelta(days=i)).date().isoformat(): 0 for i in range(7)
    }
    for a in attempts:
        sub_dt = ensure_utc(a.submitted_at)
        if sub_dt and sub_dt.date().isoformat() in daily_counts:
            daily_counts[sub_dt.date().isoformat()] += 1
    weekly_progress = [{"date": d, "attempts": c} for d, c in daily_counts.items()]

    # Assessment score trend
    recent_results = (
        db.query(AssessmentResult, Assessment.title)
        .join(Assessment, AssessmentResult.assessment_id == Assessment.id)
        .filter(AssessmentResult.student_id == current_user.id)
        .order_by(AssessmentResult.created_at.asc())
        .limit(10)
        .all()
    )
    assessment_trend = [
        {
            "assessment": title,
            "percentage": float(r.percentage),
            "date": ensure_utc(r.created_at).date().isoformat() if r.created_at else "",
        }
        for r, title in recent_results
    ]

    recent_activities = (
        db.query(ActivityLog)
        .filter(ActivityLog.user_id == current_user.id)
        .order_by(ActivityLog.created_at.desc())
        .limit(8)
        .all()
    )
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    coach_names = {}
    if upcoming_sessions:
        coach_names = {
            u.id: u.full_name
            for u in db.query(User)
            .filter(User.id.in_([s.coach_id for s in upcoming_sessions]))
            .all()
        }

    readiness = compute_readiness_breakdown(db, current_user.id)
    recommendations = compute_student_recommendations(db, current_user)

    return {
        "readiness": readiness,
        "kpis": {
            "total_questions_attempted": len(attempts),
            "correct_percentage": accuracy_pct,
            "completed_assessments": completed_assessments,
            "upcoming_coaching_sessions": len(upcoming_sessions),
            "completed_mock_interviews": completed_mocks,
            "study_streak": current_user.current_streak,
            "xp_points": current_user.xp_points,
            "pending_assignments": pending_assignments,
            "goals_completed": sum(1 for g in goals if g.is_completed),
            "goals_total": len(goals),
        },
        "target_interview_date": ensure_utc(profile.target_interview_date) if profile else None,
        "upcoming_sessions": [
            {
                "id": b.id,
                "coach_name": coach_names.get(b.coach_id, "Coach"),
                "topic_focus": b.topic_focus,
                "status": b.status,
                "scheduled_start": ensure_utc(b.scheduled_start),
            }
            for b in upcoming_sessions
        ],
        "goals": [
            {
                "id": g.id,
                "title": g.title,
                "target_value": g.target_value,
                "current_value": g.current_value,
                "is_completed": g.is_completed,
            }
            for g in goals[:5]
        ],
        "topic_performance": topic_performance,
        "weak_topics": weak_topics,
        "weekly_progress": weekly_progress,
        "assessment_trend": assessment_trend,
        "recent_activities": [
            {
                "id": act.id,
                "activity_type": act.activity_type,
                "description": act.description,
                "xp_awarded": act.xp_awarded,
                "created_at": ensure_utc(act.created_at),
            }
            for act in recent_activities
        ],
        "recommendations": recommendations["items"][:5],
    }


@router.get("/student/performance")
def get_student_performance_analytics(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    category_id: Optional[int] = None,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Detailed student performance analytics filtered by date range and subject category."""
    att_query = db.query(QuestionAttempt).filter(QuestionAttempt.student_id == current_user.id)
    if start_date:
        att_query = att_query.filter(
            QuestionAttempt.submitted_at >= datetime.combine(start_date, datetime.min.time(), tzinfo=timezone.utc)
        )
    if end_date:
        att_query = att_query.filter(
            QuestionAttempt.submitted_at <= datetime.combine(end_date, datetime.max.time(), tzinfo=timezone.utc)
        )

    attempts = att_query.order_by(QuestionAttempt.submitted_at.asc()).all()
    q_ids = list({a.question_id for a in attempts})
    questions = (
        db.query(Question)
        .options(joinedload(Question.topic), joinedload(Question.category))
        .filter(Question.id.in_(q_ids or [-1]))
        .all()
    )
    q_map = {q.id: q for q in questions}

    if category_id:
        attempts = [a for a in attempts if a.question_id in q_map and q_map[a.question_id].category_id == category_id]

    graded = [a for a in attempts if a.is_correct is not None]
    correct = sum(1 for a in graded if a.is_correct)
    overall_accuracy = round((correct / len(graded)) * 100.0, 1) if graded else None
    avg_time_sec = (
        round(sum(a.time_taken_seconds for a in attempts) / len(attempts), 1) if attempts else None
    )

    topic_map: dict[str, dict] = {}
    diff_map: dict[str, dict] = {
        "easy": {"difficulty": "Easy", "attempts": 0, "correct": 0},
        "medium": {"difficulty": "Medium", "attempts": 0, "correct": 0},
        "hard": {"difficulty": "Hard", "attempts": 0, "correct": 0},
    }
    daily_accuracy: dict[str, dict] = {}

    for a in graded:
        q = q_map.get(a.question_id)
        if not q:
            continue
        t_name = q.topic.name if q.topic else "General"
        t_entry = topic_map.setdefault(t_name, {"topic": t_name, "attempts": 0, "correct": 0})
        t_entry["attempts"] += 1
        if a.is_correct:
            t_entry["correct"] += 1

        d_entry = diff_map.get(q.difficulty)
        if d_entry:
            d_entry["attempts"] += 1
            if a.is_correct:
                d_entry["correct"] += 1

        day = (ensure_utc(a.submitted_at) or datetime.now(timezone.utc)).date().isoformat()
        d_acc = daily_accuracy.setdefault(day, {"date": day, "attempts": 0, "correct": 0})
        d_acc["attempts"] += 1
        if a.is_correct:
            d_acc["correct"] += 1

    topic_stats = [
        {
            "topic": v["topic"],
            "attempts": v["attempts"],
            "correct": v["correct"],
            "accuracy": round((v["correct"] / v["attempts"]) * 100.0, 1),
        }
        for v in topic_map.values()
    ]
    weak_topics = [t for t in sorted(topic_stats, key=lambda x: x["accuracy"]) if t["accuracy"] < 60.0]
    strong_topics = [t for t in sorted(topic_stats, key=lambda x: x["accuracy"], reverse=True) if t["accuracy"] >= 75.0]

    difficulty_stats = [
        {
            "difficulty": v["difficulty"],
            "attempts": v["attempts"],
            "accuracy": round((v["correct"] / v["attempts"]) * 100.0, 1) if v["attempts"] else 0.0,
        }
        for v in diff_map.values()
    ]
    improvement_trend = [
        {
            "date": v["date"],
            "attempts": v["attempts"],
            "accuracy": round((v["correct"] / v["attempts"]) * 100.0, 1),
        }
        for v in sorted(daily_accuracy.values(), key=lambda x: x["date"])
    ]

    # Coding success rate
    coding_subs = db.query(CodingSubmission).filter(CodingSubmission.student_id == current_user.id).all()
    coding_accepted = sum(1 for s in coding_subs if s.verdict == "ACCEPTED")
    coding_rate = round((coding_accepted / len(coding_subs)) * 100.0, 1) if coding_subs else None

    # Study tasks & time
    completed_tasks = (
        db.query(StudyTask)
        .filter(StudyTask.student_id == current_user.id, StudyTask.status == "completed")
        .all()
    )
    total_tasks = db.query(StudyTask).filter(StudyTask.student_id == current_user.id).count()
    study_minutes = sum(t.estimated_minutes for t in completed_tasks)
    goal_completion_pct = round((len(completed_tasks) / total_tasks) * 100.0, 1) if total_tasks else None

    evals = (
        db.query(InterviewEvaluation)
        .filter(InterviewEvaluation.student_id == current_user.id)
        .order_by(InterviewEvaluation.created_at.desc())
        .all()
    )
    assmt_results = (
        db.query(AssessmentResult, Assessment.title)
        .join(Assessment, AssessmentResult.assessment_id == Assessment.id)
        .filter(AssessmentResult.student_id == current_user.id)
        .order_by(AssessmentResult.created_at.asc())
        .all()
    )

    return {
        "readiness": compute_readiness_breakdown(db, current_user.id),
        "summary": {
            "total_attempts": len(attempts),
            "overall_accuracy": overall_accuracy,
            "average_response_time_seconds": avg_time_sec,
            "coding_submissions": len(coding_subs),
            "coding_success_rate": coding_rate,
            "completed_study_minutes": study_minutes,
            "task_completion_percentage": goal_completion_pct,
            "study_streak": current_user.current_streak,
        },
        "topic_accuracy": topic_stats,
        "difficulty_performance": difficulty_stats,
        "weak_topics": weak_topics,
        "strong_topics": strong_topics,
        "improvement_trend": improvement_trend,
        "assessment_trends": [
            {
                "title": title,
                "percentage": float(r.percentage),
                "passed": r.passed,
                "date": ensure_utc(r.created_at).date().isoformat() if r.created_at else "",
            }
            for r, title in assmt_results
        ],
        "mock_evaluations": [
            {
                "id": e.id,
                "overall_score": float(e.overall_score),
                "readiness_recommendation": e.readiness_recommendation,
                "created_at": ensure_utc(e.created_at),
            }
            for e in evals
        ],
    }
