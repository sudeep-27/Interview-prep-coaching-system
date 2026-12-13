"""Personalised rule-based study planner, preparation goals, and coach-assigned tasks."""

from datetime import date, datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_coach_or_admin, require_student
from app.core.exceptions import AppError, ForbiddenError, NotFoundError
from app.notifications.service import create_notification, ensure_utc, record_activity_and_xp
from app.questions.models import Question, QuestionAttempt, Topic
from app.study_plans.models import (
    Assignment,
    AssignmentSubmission,
    PreparationGoal,
    StudyPlan,
    StudyTask,
)
from app.users.models import User

router = APIRouter(prefix="/planner", tags=["Study Planner & Assignments"])


class CreateGoalRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    goal_type: str = Field(default="weekly", pattern="^(daily|weekly)$")
    metric_type: str = Field(
        default="questions",
        pattern="^(questions|study_minutes|assessments|coding_problems)$",
    )
    target_value: int = Field(..., ge=1, le=500)
    start_date: date
    end_date: date


class UpdateGoalProgressRequest(BaseModel):
    current_value: int = Field(..., ge=0, le=1000)


class GenerateStudyPlanRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    target_interview_date: date
    target_job_role_id: Optional[int] = None
    target_company_id: Optional[int] = None
    daily_study_minutes: int = Field(default=60, ge=20, le=360)
    selected_subjects: list[str] = Field(..., min_length=1)


class UpdateStudyTaskRequest(BaseModel):
    status: Optional[str] = Field(
        default=None, pattern="^(pending|completed|rescheduled|skipped)$"
    )
    scheduled_date: Optional[date] = None
    estimated_minutes: Optional[int] = Field(default=None, ge=10, le=240)
    title: Optional[str] = Field(default=None, min_length=3, max_length=200)


class CreateAssignmentRequest(BaseModel):
    student_id: int
    topic_id: Optional[int] = None
    title: str = Field(..., min_length=3, max_length=200)
    description: str = Field(..., min_length=5, max_length=3000)
    due_date: Optional[date] = None
    priority: str = Field(default="medium", pattern="^(low|medium|high)$")


class SubmitAssignmentRequest(BaseModel):
    submission_notes: str = Field(..., min_length=5, max_length=3000)
    reference_url: Optional[str] = Field(default=None, max_length=500)


class ReviewAssignmentRequest(BaseModel):
    coach_review_notes: str = Field(..., min_length=5, max_length=3000)
    mark_completed: bool = True


@router.get("/goals")
def list_goals(
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """List student's daily and weekly preparation goals."""
    goals = (
        db.query(PreparationGoal)
        .filter(PreparationGoal.student_id == current_user.id)
        .order_by(PreparationGoal.end_date.asc())
        .all()
    )
    return {
        "items": [
            {
                "id": g.id,
                "title": g.title,
                "goal_type": g.goal_type,
                "metric_type": g.metric_type,
                "target_value": g.target_value,
                "current_value": g.current_value,
                "start_date": g.start_date,
                "end_date": g.end_date,
                "is_completed": g.is_completed,
            }
            for g in goals
        ]
    }


@router.post("/goals", status_code=status.HTTP_201_CREATED)
def create_goal(
    payload: CreateGoalRequest,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Create a measurable daily or weekly preparation goal."""
    if payload.end_date < payload.start_date:
        raise AppError("End date must be on or after start date")
    goal = PreparationGoal(
        student_id=current_user.id,
        title=payload.title.strip(),
        goal_type=payload.goal_type,
        metric_type=payload.metric_type,
        target_value=payload.target_value,
        start_date=payload.start_date,
        end_date=payload.end_date,
    )
    db.add(goal)
    db.commit()
    db.refresh(goal)
    return {
        "id": goal.id,
        "title": goal.title,
        "goal_type": goal.goal_type,
        "metric_type": goal.metric_type,
        "target_value": goal.target_value,
        "current_value": goal.current_value,
        "start_date": goal.start_date,
        "end_date": goal.end_date,
        "is_completed": goal.is_completed,
    }


@router.patch("/goals/{goal_id}")
def update_goal_progress(
    goal_id: int,
    payload: UpdateGoalProgressRequest,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Update progress on a preparation goal."""
    goal = (
        db.query(PreparationGoal)
        .filter(PreparationGoal.id == goal_id, PreparationGoal.student_id == current_user.id)
        .first()
    )
    if not goal:
        raise NotFoundError("Preparation goal not found")
    goal.current_value = payload.current_value
    goal.is_completed = goal.current_value >= goal.target_value
    if goal.is_completed:
        record_activity_and_xp(
            db,
            current_user,
            activity_type="goal_completed",
            event_key=f"goal:{goal.id}",
            description=f"Achieved preparation goal: {goal.title}",
            xp_points=25,
        )
    db.commit()
    return {
        "id": goal.id,
        "current_value": goal.current_value,
        "is_completed": goal.is_completed,
    }


@router.delete("/goals/{goal_id}")
def delete_goal(
    goal_id: int,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    deleted = (
        db.query(PreparationGoal)
        .filter(PreparationGoal.id == goal_id, PreparationGoal.student_id == current_user.id)
        .delete()
    )
    db.commit()
    if not deleted:
        raise NotFoundError("Goal not found")
    return {"message": "Goal deleted"}


@router.post("/study-plans/generate", status_code=status.HTTP_201_CREATED)
def generate_study_plan(
    payload: GenerateStudyPlanRequest,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Generate a realistic rule-based study schedule prioritized by weak topics and remaining days."""
    today = date.today()
    if payload.target_interview_date <= today:
        raise AppError("Target interview date must be in the future")

    total_days = (payload.target_interview_date - today).days
    schedule_days = min(total_days, 28)  # Schedule next 4 weeks cleanly without overload

    # Identify weak topics from historical attempts
    attempts = (
        db.query(QuestionAttempt)
        .filter(QuestionAttempt.student_id == current_user.id, QuestionAttempt.is_correct.is_not(None))
        .all()
    )
    topic_accuracy: dict[str, float] = {}
    if attempts:
        q_map = {
            q.id: q
            for q in db.query(Question)
            .options(joinedload(Question.topic))
            .filter(Question.id.in_([a.question_id for a in attempts]))
            .all()
        }
        agg: dict[str, list[bool]] = {}
        for a in attempts:
            q = q_map.get(a.question_id)
            if q and q.topic:
                agg.setdefault(q.topic.name, []).append(bool(a.is_correct))
        for t_name, results in agg.items():
            topic_accuracy[t_name] = (sum(1 for r in results if r) / len(results)) * 100.0

    # Sort selected subjects: weakest known subjects first, then unattempted subjects
    ordered_subjects = sorted(
        payload.selected_subjects,
        key=lambda subj: topic_accuracy.get(subj, 55.0),
    )

    topic_by_name = {t.name.lower(): t for t in db.query(Topic).all()}
    plan = StudyPlan(
        student_id=current_user.id,
        title=payload.title.strip(),
        target_job_role_id=payload.target_job_role_id,
        target_company_id=payload.target_company_id,
        target_interview_date=payload.target_interview_date,
        daily_study_minutes=payload.daily_study_minutes,
        selected_subjects=ordered_subjects,
        generation_summary=(
            f"Generated a {schedule_days}-day balanced schedule at {payload.daily_study_minutes} min/day "
            f"prioritizing subjects with lowest historical accuracy first."
        ),
    )
    db.add(plan)
    db.flush()

    # Distribute realistic 1-2 tasks per day fitting within daily_study_minutes
    daily_cap = payload.daily_study_minutes
    task_types_cycle = ["learning", "practice", "coding", "revision", "assessment"]

    for day_offset in range(schedule_days):
        scheduled = today + timedelta(days=day_offset)
        subj = ordered_subjects[day_offset % len(ordered_subjects)]
        t_obj = topic_by_name.get(subj.lower())
        acc = topic_accuracy.get(subj)

        if day_offset % 7 == 6:
            # Weekly review & assessment checkpoint
            db.add(
                StudyTask(
                    study_plan_id=plan.id,
                    student_id=current_user.id,
                    topic_id=t_obj.id if t_obj else None,
                    title=f"Weekly Timed Review & Assessment ({subj})",
                    description=f"Complete a timed quiz and review incorrect answers across {subj}.",
                    task_type="assessment",
                    priority="high",
                    scheduled_date=scheduled,
                    estimated_minutes=min(daily_cap, 45),
                )
            )
            continue

        primary_minutes = min(daily_cap, max(20, int(daily_cap * 0.65)))
        secondary_minutes = daily_cap - primary_minutes
        priority = "high" if (acc is not None and acc < 50.0) else "medium"
        mode = task_types_cycle[day_offset % len(task_types_cycle)]

        db.add(
            StudyTask(
                study_plan_id=plan.id,
                student_id=current_user.id,
                topic_id=t_obj.id if t_obj else None,
                title=f"{subj}: Core {mode.title()} Session",
                description=(
                    f"Focus on {subj} ({'prioritized due to <50% accuracy' if priority == 'high' else 'scheduled progression'})."
                ),
                task_type=mode,
                priority=priority,
                scheduled_date=scheduled,
                estimated_minutes=primary_minutes,
            )
        )
        if secondary_minutes >= 20 and len(ordered_subjects) > 1:
            next_subj = ordered_subjects[(day_offset + 1) % len(ordered_subjects)]
            next_t = topic_by_name.get(next_subj.lower())
            db.add(
                StudyTask(
                    study_plan_id=plan.id,
                    student_id=current_user.id,
                    topic_id=next_t.id if next_t else None,
                    title=f"{next_subj}: Quick Revision Drill",
                    description=f"Solve 5-10 targeted practice questions or flashcards in {next_subj}.",
                    task_type="revision",
                    priority="medium",
                    scheduled_date=scheduled,
                    estimated_minutes=secondary_minutes,
                )
            )

    db.commit()
    return get_study_plan(plan.id, current_user=current_user, db=db)


@router.get("/study-plans")
def list_study_plans(
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """List student's study plans with task completion counts."""
    plans = (
        db.query(StudyPlan)
        .options(joinedload(StudyPlan.tasks))
        .filter(StudyPlan.student_id == current_user.id)
        .order_by(StudyPlan.created_at.desc())
        .all()
    )
    return {
        "items": [
            {
                "id": p.id,
                "title": p.title,
                "target_interview_date": p.target_interview_date,
                "daily_study_minutes": p.daily_study_minutes,
                "selected_subjects": p.selected_subjects,
                "generation_summary": p.generation_summary,
                "total_tasks": len(p.tasks),
                "completed_tasks": sum(1 for t in p.tasks if t.status == "completed"),
                "created_at": ensure_utc(p.created_at),
            }
            for p in plans
        ]
    }


@router.get("/study-plans/{plan_id}")
def get_study_plan(
    plan_id: int,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    plan = (
        db.query(StudyPlan)
        .options(joinedload(StudyPlan.tasks))
        .filter(StudyPlan.id == plan_id, StudyPlan.student_id == current_user.id)
        .first()
    )
    if not plan:
        raise NotFoundError("Study plan not found")
    return {
        "id": plan.id,
        "title": plan.title,
        "target_interview_date": plan.target_interview_date,
        "daily_study_minutes": plan.daily_study_minutes,
        "selected_subjects": plan.selected_subjects,
        "generation_summary": plan.generation_summary,
        "tasks": [
            {
                "id": t.id,
                "title": t.title,
                "description": t.description,
                "task_type": t.task_type,
                "priority": t.priority,
                "scheduled_date": t.scheduled_date,
                "estimated_minutes": t.estimated_minutes,
                "status": t.status,
                "completed_at": ensure_utc(t.completed_at),
            }
            for t in plan.tasks
        ],
    }


@router.patch("/tasks/{task_id}")
def update_study_task(
    task_id: int,
    payload: UpdateStudyTaskRequest,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Mark study task completed, reschedule date, or edit task details."""
    task = (
        db.query(StudyTask)
        .filter(StudyTask.id == task_id, StudyTask.student_id == current_user.id)
        .first()
    )
    if not task:
        raise NotFoundError("Study task not found")
    if payload.title is not None:
        task.title = payload.title.strip()
    if payload.scheduled_date is not None:
        task.scheduled_date = payload.scheduled_date
    if payload.estimated_minutes is not None:
        task.estimated_minutes = payload.estimated_minutes
    if payload.status is not None:
        task.status = payload.status
        if payload.status == "completed":
            task.completed_at = datetime.now(timezone.utc)
            record_activity_and_xp(
                db,
                current_user,
                activity_type="study_task_completed",
                event_key=f"study_task:{task.id}",
                description=f"Completed study task: {task.title}",
                xp_points=15,
            )
    db.commit()
    db.refresh(task)
    return {
        "id": task.id,
        "title": task.title,
        "scheduled_date": task.scheduled_date,
        "estimated_minutes": task.estimated_minutes,
        "status": task.status,
        "completed_at": ensure_utc(task.completed_at),
    }


@router.get("/assignments")
def list_assignments(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List coach-assigned preparation tasks for student or coach."""
    role_name = current_user.role.name if current_user.role else "student"
    query = db.query(Assignment).options(joinedload(Assignment.submissions))
    if role_name == "student":
        query = query.filter(Assignment.student_id == current_user.id)
    elif role_name == "coach":
        query = query.filter(Assignment.coach_id == current_user.id)

    rows = query.order_by(Assignment.created_at.desc()).limit(100).all()
    user_ids = list({r.student_id for r in rows} | {r.coach_id for r in rows})
    users = {u.id: u.full_name for u in db.query(User).filter(User.id.in_(user_ids or [-1])).all()}
    return {
        "items": [
            {
                "id": a.id,
                "coach_id": a.coach_id,
                "coach_name": users.get(a.coach_id, "Coach"),
                "student_id": a.student_id,
                "student_name": users.get(a.student_id, "Student"),
                "topic_id": a.topic_id,
                "title": a.title,
                "description": a.description,
                "due_date": a.due_date,
                "priority": a.priority,
                "status": a.status,
                "created_at": ensure_utc(a.created_at),
                "submissions": [
                    {
                        "id": s.id,
                        "submission_notes": s.submission_notes,
                        "reference_url": s.reference_url,
                        "coach_review_notes": s.coach_review_notes,
                        "submitted_at": ensure_utc(s.submitted_at),
                        "reviewed_at": ensure_utc(s.reviewed_at),
                    }
                    for s in a.submissions
                ],
            }
            for a in rows
        ]
    }


@router.post("/assignments", status_code=status.HTTP_201_CREATED)
def create_assignment(
    payload: CreateAssignmentRequest,
    coach_user: User = Depends(require_coach_or_admin),
    db: Session = Depends(get_db),
):
    """Coach assigns a preparation task to a student."""
    student = db.query(User).filter(User.id == payload.student_id).first()
    if not student:
        raise NotFoundError("Target student not found")
    assignment = Assignment(
        coach_id=coach_user.id,
        student_id=student.id,
        topic_id=payload.topic_id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        due_date=payload.due_date,
        priority=payload.priority,
        status="assigned",
    )
    db.add(assignment)
    db.flush()
    create_notification(
        db,
        student.id,
        category="study",
        title=f"New Coach Assignment: {assignment.title}",
        message=f"{coach_user.full_name} assigned a new preparation task.",
        action_url="/student/planner",
        dedupe_key=f"assignment:{assignment.id}",
    )
    db.commit()
    db.refresh(assignment)
    return {"id": assignment.id, "title": assignment.title, "status": assignment.status}


@router.post("/assignments/{assignment_id}/submit")
def submit_assignment(
    assignment_id: int,
    payload: SubmitAssignmentRequest,
    student_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Student submits work for a coach-assigned task."""
    assignment = (
        db.query(Assignment)
        .filter(Assignment.id == assignment_id, Assignment.student_id == student_user.id)
        .first()
    )
    if not assignment:
        raise NotFoundError("Assignment not found")
    sub = AssignmentSubmission(
        assignment_id=assignment.id,
        student_id=student_user.id,
        submission_notes=payload.submission_notes.strip(),
        reference_url=payload.reference_url,
        submitted_at=datetime.now(timezone.utc),
    )
    db.add(sub)
    assignment.status = "submitted"
    create_notification(
        db,
        assignment.coach_id,
        category="study",
        title=f"Assignment Submitted: {assignment.title}",
        message=f"{student_user.full_name} submitted work for your review.",
        action_url="/coach/assignments",
        dedupe_key=f"assignment_sub:{assignment.id}",
    )
    db.commit()
    return {"message": "Assignment submitted for coach review", "status": assignment.status}


@router.post("/assignments/{assignment_id}/review")
def review_assignment(
    assignment_id: int,
    payload: ReviewAssignmentRequest,
    coach_user: User = Depends(require_coach_or_admin),
    db: Session = Depends(get_db),
):
    """Coach reviews a student's submitted assignment."""
    assignment = db.query(Assignment).filter(Assignment.id == assignment_id).first()
    if not assignment:
        raise NotFoundError("Assignment not found")
    if coach_user.role.name == "coach" and assignment.coach_id != coach_user.id:
        raise ForbiddenError("You can only review assignments you created")
    latest_sub = (
        db.query(AssignmentSubmission)
        .filter(AssignmentSubmission.assignment_id == assignment.id)
        .order_by(AssignmentSubmission.submitted_at.desc())
        .first()
    )
    if latest_sub:
        latest_sub.coach_review_notes = payload.coach_review_notes.strip()
        latest_sub.reviewed_at = datetime.now(timezone.utc)
    assignment.status = "completed" if payload.mark_completed else "reviewed"
    create_notification(
        db,
        assignment.student_id,
        category="feedback",
        title=f"Assignment Reviewed: {assignment.title}",
        message=f"{coach_user.full_name} reviewed your assignment submission.",
        action_url="/student/planner",
        dedupe_key=f"assignment_rev:{assignment.id}:{assignment.status}",
    )
    db.commit()
    return {"id": assignment.id, "status": assignment.status}
