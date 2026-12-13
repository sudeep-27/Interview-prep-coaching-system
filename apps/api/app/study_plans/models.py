"""Study plans, tasks, preparation goals, and coach-assigned tasks."""

from datetime import date, datetime
from typing import Optional

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin


class PreparationGoal(Base, TimestampMixin):
    """Student daily or weekly measurable preparation goals."""

    __tablename__ = "preparation_goals"
    __table_args__ = (Index("ix_preparation_goals_student", "student_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    goal_type: Mapped[str] = mapped_column(String(30), nullable=False, default="weekly")  # daily, weekly
    metric_type: Mapped[str] = mapped_column(
        String(40), nullable=False, default="questions"
    )  # questions, study_minutes, assessments, coding_problems
    target_value: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    current_value: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    is_completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class StudyPlan(Base, TimestampMixin):
    """Rule-based personalised preparation schedule."""

    __tablename__ = "study_plans"
    __table_args__ = (Index("ix_study_plans_student", "student_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    target_job_role_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("job_roles.id", ondelete="SET NULL"), nullable=True
    )
    target_company_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("companies.id", ondelete="SET NULL"), nullable=True
    )
    target_interview_date: Mapped[date] = mapped_column(Date, nullable=False)
    daily_study_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    selected_subjects: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    generation_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    tasks: Mapped[list["StudyTask"]] = relationship(
        "StudyTask",
        back_populates="study_plan",
        cascade="all, delete-orphan",
        order_by="StudyTask.scheduled_date",
    )


class StudyTask(Base, TimestampMixin):
    """Individual scheduled study task inside a study plan."""

    __tablename__ = "study_tasks"
    __table_args__ = (Index("ix_study_tasks_plan_date", "study_plan_id", "scheduled_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    study_plan_id: Mapped[int] = mapped_column(
        ForeignKey("study_plans.id", ondelete="CASCADE"), nullable=False
    )
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    topic_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("topics.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    task_type: Mapped[str] = mapped_column(
        String(40), nullable=False, default="practice"
    )  # learning, practice, coding, assessment, revision, mock_interview
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    scheduled_date: Mapped[date] = mapped_column(Date, nullable=False)
    estimated_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending"
    )  # pending, completed, rescheduled, skipped
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    study_plan: Mapped["StudyPlan"] = relationship("StudyPlan", back_populates="tasks")


class Assignment(Base, TimestampMixin):
    """Preparation task assigned by a coach to a student."""

    __tablename__ = "assignments"
    __table_args__ = (Index("ix_assignments_student_status", "student_id", "status"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    coach_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    topic_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("topics.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    due_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="assigned"
    )  # assigned, submitted, reviewed, completed

    submissions: Mapped[list["AssignmentSubmission"]] = relationship(
        "AssignmentSubmission", back_populates="assignment", cascade="all, delete-orphan"
    )


class AssignmentSubmission(Base, TimestampMixin):
    """Student submission and coach review for an assignment."""

    __tablename__ = "assignment_submissions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    assignment_id: Mapped[int] = mapped_column(
        ForeignKey("assignments.id", ondelete="CASCADE"), nullable=False
    )
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    submission_notes: Mapped[str] = mapped_column(Text, nullable=False)
    reference_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    coach_review_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    assignment: Mapped["Assignment"] = relationship("Assignment", back_populates="submissions")
