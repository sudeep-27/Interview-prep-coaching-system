"""Assessment templates, timed attempts, saved answers, and score breakdown models."""

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin


class Assessment(Base, TimestampMixin):
    """Timed assessment template created by administrators."""

    __tablename__ = "assessments"
    __table_args__ = (Index("ix_assessments_type_status", "assessment_type", "status"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(210), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    assessment_type: Mapped[str] = mapped_column(
        String(40), nullable=False, default="technical"
    )  # technical, aptitude, hr, subject, company, full_length, custom
    category_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"), nullable=True
    )
    company_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("companies.id", ondelete="SET NULL"), nullable=True
    )
    job_role_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("job_roles.id", ondelete="SET NULL"), nullable=True
    )
    difficulty: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    total_marks: Mapped[float] = mapped_column(Numeric(7, 2), nullable=False, default=0.0)
    passing_marks: Mapped[float] = mapped_column(Numeric(7, 2), nullable=False, default=0.0)
    negative_marking_ratio: Mapped[float] = mapped_column(Numeric(4, 2), nullable=False, default=0.0)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    shuffle_questions: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    release_answers_after_submit: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="published")
    created_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    is_seed_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    assessment_questions: Mapped[list["AssessmentQuestion"]] = relationship(
        "AssessmentQuestion",
        back_populates="assessment",
        cascade="all, delete-orphan",
        order_by="AssessmentQuestion.question_order",
    )


class AssessmentQuestion(Base, TimestampMixin):
    """Question membership and marks override inside an assessment."""

    __tablename__ = "assessment_questions"
    __table_args__ = (
        UniqueConstraint("assessment_id", "question_id", name="uq_assessment_question"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), nullable=False
    )
    question_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    marks: Mapped[float] = mapped_column(Numeric(6, 2), nullable=False, default=1.0)

    assessment: Mapped["Assessment"] = relationship("Assessment", back_populates="assessment_questions")


class AssessmentAttempt(Base, TimestampMixin):
    """Server-timed assessment attempt for a student."""

    __tablename__ = "assessment_attempts"
    __table_args__ = (Index("ix_assessment_attempts_student", "student_id", "assessment_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False
    )
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    question_order_ids: Mapped[list[int]] = mapped_column(JSON, nullable=False, default=list)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="in_progress"
    )  # in_progress, submitted, auto_submitted
    submission_mode: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)

    answers: Mapped[list["AssessmentAnswer"]] = relationship(
        "AssessmentAnswer", back_populates="attempt", cascade="all, delete-orphan"
    )
    result: Mapped[Optional["AssessmentResult"]] = relationship(
        "AssessmentResult", back_populates="attempt", uselist=False, cascade="all, delete-orphan"
    )


class AssessmentAnswer(Base, TimestampMixin):
    """Auto-saved answer state for a question within an assessment attempt."""

    __tablename__ = "assessment_answers"
    __table_args__ = (
        UniqueConstraint("attempt_id", "question_id", name="uq_attempt_question_answer"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    attempt_id: Mapped[int] = mapped_column(
        ForeignKey("assessment_attempts.id", ondelete="CASCADE"), nullable=False
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), nullable=False
    )
    selected_option_ids: Mapped[list[int]] = mapped_column(JSON, nullable=False, default=list)
    submitted_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_marked_for_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_skipped: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_correct: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    marks_awarded: Mapped[float] = mapped_column(Numeric(6, 2), nullable=False, default=0.0)

    attempt: Mapped["AssessmentAttempt"] = relationship("AssessmentAttempt", back_populates="answers")


class AssessmentResult(Base, TimestampMixin):
    """Finalized score and topic breakdown for a submitted assessment attempt."""

    __tablename__ = "assessment_results"
    __table_args__ = (Index("ix_assessment_results_student", "student_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    attempt_id: Mapped[int] = mapped_column(
        ForeignKey("assessment_attempts.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False
    )
    total_questions: Mapped[int] = mapped_column(Integer, nullable=False)
    attempted_questions: Mapped[int] = mapped_column(Integer, nullable=False)
    correct_count: Mapped[int] = mapped_column(Integer, nullable=False)
    incorrect_count: Mapped[int] = mapped_column(Integer, nullable=False)
    unanswered_count: Mapped[int] = mapped_column(Integer, nullable=False)
    score_obtained: Mapped[float] = mapped_column(Numeric(7, 2), nullable=False)
    max_score: Mapped[float] = mapped_column(Numeric(7, 2), nullable=False)
    percentage: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    time_taken_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    topic_breakdown: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)

    attempt: Mapped["AssessmentAttempt"] = relationship("AssessmentAttempt", back_populates="result")
