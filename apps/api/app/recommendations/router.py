"""Deterministic rule-based preparation recommendation engine (no AI or ML)."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload

from app.admin.models import SystemSetting
from app.companies.models import Company, JobRole, JobRoleTopic
from app.core.database import get_db
from app.core.dependencies import require_student
from app.notifications.service import ensure_utc
from app.questions.models import Category, Question, QuestionAttempt, Topic
from app.resources.models import LearningResource
from app.study_plans.models import Assignment
from app.users.models import StudentProfile, User

router = APIRouter(prefix="/recommendations", tags=["Recommendations"])

DEFAULT_RULE_CONFIG = {
    "low_accuracy_threshold": 50.0,
    "medium_accuracy_threshold": 75.0,
    "min_attempts_for_advancement": 5,
    "repeated_wrong_threshold": 2,
    "upcoming_interview_days": 14,
}


def get_recommendation_rules(db: Session) -> dict:
    setting = (
        db.query(SystemSetting)
        .filter(SystemSetting.setting_key == "recommendation_rules")
        .first()
    )
    if not setting or not isinstance(setting.setting_value, dict):
        return dict(DEFAULT_RULE_CONFIG)
    merged = dict(DEFAULT_RULE_CONFIG)
    merged.update(setting.setting_value)
    return merged


def compute_student_recommendations(db: Session, user: User) -> dict:
    """Compute transparent rule-based recommendations with explicit explanations."""
    rules = get_recommendation_rules(db)
    low_th = float(rules["low_accuracy_threshold"])
    med_th = float(rules["medium_accuracy_threshold"])
    min_att = int(rules["min_attempts_for_advancement"])
    repeat_wrong = int(rules["repeated_wrong_threshold"])
    upcoming_days = int(rules["upcoming_interview_days"])

    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    attempts = (
        db.query(QuestionAttempt)
        .filter(QuestionAttempt.student_id == user.id, QuestionAttempt.is_correct.is_not(None))
        .all()
    )

    q_ids = list({a.question_id for a in attempts})
    questions = (
        db.query(Question)
        .options(joinedload(Question.topic), joinedload(Question.category))
        .filter(Question.id.in_(q_ids or [-1]))
        .all()
    )
    q_map = {q.id: q for q in questions}

    topic_stats: dict[int, dict] = {}
    wrong_by_question: dict[int, int] = {}
    for att in attempts:
        q = q_map.get(att.question_id)
        if not q:
            continue
        tid = q.topic_id
        if tid not in topic_stats:
            topic_stats[tid] = {
                "topic_id": tid,
                "topic_name": q.topic.name if q.topic else "General",
                "domain_type": q.category.domain_type if q.category else "technical",
                "attempts": 0,
                "correct": 0,
            }
        topic_stats[tid]["attempts"] += 1
        if att.is_correct:
            topic_stats[tid]["correct"] += 1
        else:
            wrong_by_question[att.question_id] = wrong_by_question.get(att.question_id, 0) + 1

    recommendations: list[dict] = []

    # Rule 1: Coach-assigned pending tasks get highest priority
    pending_assignments = (
        db.query(Assignment)
        .filter(Assignment.student_id == user.id, Assignment.status.in_(["assigned", "submitted"]))
        .order_by(Assignment.due_date.asc())
        .all()
    )
    for task in pending_assignments:
        recommendations.append(
            {
                "priority": "high",
                "rule_code": "COACH_ASSIGNMENT",
                "title": f"Complete Coach Assignment: {task.title}",
                "recommended_level": "assigned",
                "action_label": "View Assignments",
                "action_url": "/student/planner",
                "reason": f"Your coach assigned this preparation task (status: {task.status}). Coach-assigned tasks are prioritized until completed.",
                "topic_id": task.topic_id,
            }
        )

    # Rule 2: Upcoming interview date -> prioritize target company/job role topics
    now = datetime.now(timezone.utc)
    target_date = ensure_utc(profile.target_interview_date) if profile else None
    if target_date and target_date >= now and (target_date - now) <= timedelta(days=upcoming_days):
        days_left = max(1, (target_date - now).days)
        company = (
            db.query(Company).filter(Company.id == profile.target_company_id).first()
            if profile and profile.target_company_id
            else None
        )
        role = (
            db.query(JobRole).filter(JobRole.id == profile.target_job_role_id).first()
            if profile and profile.target_job_role_id
            else None
        )
        target_label = " & ".join(x for x in [company.name if company else None, role.title if role else None] if x) or "target interview"
        recommendations.append(
            {
                "priority": "high",
                "rule_code": "UPCOMING_INTERVIEW_PRIORITY",
                "title": f"Focused Sprint for {target_label}",
                "recommended_level": "targeted",
                "action_label": "Open Company Prep",
                "action_url": "/student/companies" if company else "/student/roles",
                "reason": f"Your target interview is in {days_left} day(s) (within the {upcoming_days}-day sprint window). Prioritizing role and company topics.",
            }
        )

    # Rule 3: Repeated incorrect questions -> revision queue
    repeated_q_ids = [qid for qid, cnt in wrong_by_question.items() if cnt >= repeat_wrong]
    if repeated_q_ids:
        recommendations.append(
            {
                "priority": "high",
                "rule_code": "REPEATED_INCORRECT_REVISION",
                "title": f"Revise {len(repeated_q_ids)} Repeatedly Missed Question(s)",
                "recommended_level": "revision",
                "action_label": "Open Revision Queue",
                "action_url": "/student/revision",
                "reason": f"You answered {len(repeated_q_ids)} question(s) incorrectly {repeat_wrong} or more times. Adding them to active revision improves retention.",
            }
        )

    # Rule 4: Insufficient practice data -> foundational topics
    if len(attempts) < min_att:
        foundational_topics = (
            db.query(Topic)
            .join(Category, Topic.category_id == Category.id)
            .filter(Category.domain_type.in_(["technical", "aptitude"]))
            .limit(4)
            .all()
        )
        for t in foundational_topics:
            recommendations.append(
                {
                    "priority": "medium",
                    "rule_code": "INSUFFICIENT_PRACTICE_FOUNDATION",
                    "title": f"Build Baseline in {t.name}",
                    "recommended_level": "beginner",
                    "action_label": "Start Practice",
                    "action_url": f"/student/practice?topic_id={t.id}",
                    "reason": f"You currently have {len(attempts)} graded attempt(s) (below {min_att}). Starting with foundational topics establishes a reliable skill baseline.",
                    "topic_id": t.id,
                }
            )
    else:
        # Rule 5, 6, 7: Accuracy-tiered topic recommendations
        for stats in sorted(
            topic_stats.values(),
            key=lambda s: (s["correct"] / s["attempts"]) if s["attempts"] else 0,
        ):
            acc = round((stats["correct"] / stats["attempts"]) * 100.0, 1)
            tid = stats["topic_id"]
            tname = stats["topic_name"]
            if acc < low_th:
                res = (
                    db.query(LearningResource)
                    .filter(LearningResource.topic_id == tid, LearningResource.status == "published")
                    .first()
                )
                recommendations.append(
                    {
                        "priority": "high",
                        "rule_code": "LOW_ACCURACY_BEGINNER",
                        "title": f"Strengthen {tname} Fundamentals ({acc}% accuracy)",
                        "recommended_level": "beginner",
                        "action_label": "Study Resource & Practise",
                        "action_url": f"/student/resources?topic_id={tid}" if res else f"/student/practice?topic_id={tid}&difficulty=easy",
                        "reason": f"Your accuracy in {tname} is {acc}% across {stats['attempts']} attempt(s), which is below {low_th}%. Recommending beginner resources and easy questions.",
                        "topic_id": tid,
                    }
                )
            elif acc <= med_th:
                recommendations.append(
                    {
                        "priority": "medium",
                        "rule_code": "MEDIUM_ACCURACY_INTERMEDIATE",
                        "title": f"Advance {tname} with Intermediate Drills ({acc}% accuracy)",
                        "recommended_level": "intermediate",
                        "action_label": "Practise Medium Questions",
                        "action_url": f"/student/practice?topic_id={tid}&difficulty=medium",
                        "reason": f"Your accuracy in {tname} is {acc}% (between {low_th}% and {med_th}%). Intermediate practice builds consistency.",
                        "topic_id": tid,
                    }
                )
            elif stats["attempts"] >= min_att:
                recommendations.append(
                    {
                        "priority": "low",
                        "rule_code": "HIGH_ACCURACY_ADVANCED",
                        "title": f"Master {tname} with Hard Challenges ({acc}% accuracy)",
                        "recommended_level": "advanced",
                        "action_label": "Attempt Hard Questions",
                        "action_url": f"/student/practice?topic_id={tid}&difficulty=hard",
                        "reason": f"Your accuracy in {tname} is {acc}% across {stats['attempts']} attempt(s) (exceeds {med_th}%). Ready for advanced problems.",
                        "topic_id": tid,
                    }
                )

    # Also suggest missing target job-role topics not yet attempted
    if profile and profile.target_job_role_id:
        role_topics = (
            db.query(JobRoleTopic, Topic)
            .join(Topic, JobRoleTopic.topic_id == Topic.id)
            .filter(JobRoleTopic.job_role_id == profile.target_job_role_id)
            .order_by(JobRoleTopic.priority_weight.desc())
            .all()
        )
        for _jrt, topic in role_topics:
            if topic.id not in topic_stats:
                recommendations.append(
                    {
                        "priority": "medium",
                        "rule_code": "TARGET_ROLE_COVERAGE_GAP",
                        "title": f"Cover Target Role Topic: {topic.name}",
                        "recommended_level": "beginner",
                        "action_label": "Practise Topic",
                        "action_url": f"/student/practice?topic_id={topic.id}",
                        "reason": f"{topic.name} is mapped to your selected target job role and has not been practised yet.",
                        "topic_id": topic.id,
                    }
                )

    return {
        "rules_applied": rules,
        "total_recommendations": len(recommendations),
        "items": recommendations[:12],
    }


@router.get("")
def get_my_recommendations(
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Return personalized deterministic preparation recommendations with transparent explanations."""
    return compute_student_recommendations(db, current_user)
