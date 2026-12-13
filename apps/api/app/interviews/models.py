"""Self-practice and coach-led mock interviews, structured evaluations, and feedback."""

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
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin


class MockInterview(Base, TimestampMixin):
    """Self-practice or coach-led mock interview session."""

    __tablename__ = "mock_interviews"
    __table_args__ = (Index("ix_mock_interviews_student", "student_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    coach_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    booking_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("coaching_bookings.id", ondelete="SET NULL"), nullable=True
    )
    mode: Mapped[str] = mapped_column(
        String(30), nullable=False, default="self_practice"
    )  # self_practice, coach_led
    interview_type: Mapped[str] = mapped_column(
        String(30), nullable=False, default="technical"
    )  # technical, hr, behavioural, mixed
    target_job_role_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("job_roles.id", ondelete="SET NULL"), nullable=True
    )
    target_company_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("companies.id", ondelete="SET NULL"), nullable=True
    )
    difficulty: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="in_progress"
    )  # scheduled, in_progress, completed, evaluated
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    self_evaluation_checklist: Mapped[dict[str, bool]] = mapped_column(JSON, nullable=False, default=dict)
    self_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    questions: Mapped[list["MockInterviewQuestion"]] = relationship(
        "MockInterviewQuestion",
        back_populates="mock_interview",
        cascade="all, delete-orphan",
        order_by="MockInterviewQuestion.question_order",
    )
    evaluation: Mapped[Optional["InterviewEvaluation"]] = relationship(
        "InterviewEvaluation", back_populates="mock_interview", uselist=False, cascade="all, delete-orphan"
    )


class MockInterviewQuestion(Base, TimestampMixin):
    """Selected question inside a mock interview session."""

    __tablename__ = "mock_interview_questions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    mock_interview_id: Mapped[int] = mapped_column(
        ForeignKey("mock_interviews.id", ondelete="CASCADE"), nullable=False
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), nullable=False
    )
    question_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    mock_interview: Mapped["MockInterview"] = relationship("MockInterview", back_populates="questions")
    answer: Mapped[Optional["MockInterviewAnswer"]] = relationship(
        "MockInterviewAnswer", back_populates="mock_question", uselist=False, cascade="all, delete-orphan"
    )


class MockInterviewAnswer(Base, TimestampMixin):
    """Student answer and self/coach evaluation state for a mock interview question."""

    __tablename__ = "mock_interview_answers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    mock_interview_question_id: Mapped[int] = mapped_column(
        ForeignKey("mock_interview_questions.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    answer_text: Mapped[str] = mapped_column(Text, nullable=False)
    time_spent_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    self_rating: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # 1-5
    evaluation_status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="self_reviewed"
    )  # self_reviewed, pending_coach_evaluation, coach_evaluated

    mock_question: Mapped["MockInterviewQuestion"] = relationship(
        "MockInterviewQuestion", back_populates="answer"
    )


class EvaluationCriterion(Base, TimestampMixin):
    """Configurable weighted rubric criterion for structured coach interview evaluations."""

    __tablename__ = "evaluation_criteria"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    weight_percentage: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False, default=12.5)
    max_score: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class InterviewEvaluation(Base, TimestampMixin):
    """Coach-authored structured evaluation report for a mock interview or coaching session."""

    __tablename__ = "interview_evaluations"
    __table_args__ = (Index("ix_interview_evaluations_student", "student_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    mock_interview_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("mock_interviews.id", ondelete="SET NULL"), unique=True, nullable=True
    )
    booking_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("coaching_bookings.id", ondelete="SET NULL"), nullable=True
    )
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    coach_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    overall_score: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)  # 0 to 100 weighted
    strengths: Mapped[str] = mapped_column(Text, nullable=False)
    weaknesses: Mapped[str] = mapped_column(Text, nullable=False)
    detailed_feedback: Mapped[str] = mapped_column(Text, nullable=False)
    suggested_improvements: Mapped[str] = mapped_column(Text, nullable=False)
    recommended_topics: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    readiness_recommendation: Mapped[str] = mapped_column(
        String(40), nullable=False, default="developing"
    )  # interview_ready, almost_ready, developing, needs_foundation

    mock_interview: Mapped[Optional["MockInterview"]] = relationship(
        "MockInterview", back_populates="evaluation"
    )
    criterion_scores: Mapped[list["CoachFeedback"]] = relationship(
        "CoachFeedback", back_populates="evaluation", cascade="all, delete-orphan"
    )


class CoachFeedback(Base, TimestampMixin):
    """Per-criterion score and note inside an interview evaluation."""

    __tablename__ = "coach_feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    evaluation_id: Mapped[int] = mapped_column(
        ForeignKey("interview_evaluations.id", ondelete="CASCADE"), nullable=False
    )
    criterion_id: Mapped[int] = mapped_column(
        ForeignKey("evaluation_criteria.id", ondelete="RESTRICT"), nullable=False
    )
    score: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    max_score: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    weight_percentage: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    evaluation: Mapped["InterviewEvaluation"] = relationship(
        "InterviewEvaluation", back_populates="criterion_scores"
    )
    criterion: Mapped["EvaluationCriterion"] = relationship("EvaluationCriterion")
