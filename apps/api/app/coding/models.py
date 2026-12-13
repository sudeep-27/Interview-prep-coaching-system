"""Coding and SQL practice problems, test cases, and submission history models."""

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin


class CodingProblem(Base, TimestampMixin):
    """Coding or SQL exercise problem definition."""

    __tablename__ = "coding_problems"
    __table_args__ = (Index("ix_coding_problems_type_diff", "problem_type", "difficulty"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(210), unique=True, nullable=False)
    problem_type: Mapped[str] = mapped_column(
        String(20), nullable=False, default="coding"
    )  # coding, sql
    topic_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("topics.id", ondelete="SET NULL"), nullable=True
    )
    difficulty: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    problem_statement: Mapped[str] = mapped_column(Text, nullable=False)
    input_format: Mapped[str] = mapped_column(Text, nullable=False)
    output_format: Mapped[str] = mapped_column(Text, nullable=False)
    constraints_text: Mapped[str] = mapped_column(Text, nullable=False)
    supported_languages: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=lambda: ["python", "java", "c", "cpp"]
    )
    starter_code: Mapped[dict[str, str]] = mapped_column(JSON, nullable=False, default=dict)
    reference_solution: Mapped[dict[str, str]] = mapped_column(JSON, nullable=False, default=dict)
    sql_setup_script: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    sql_expected_query: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    time_limit_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=2000)
    memory_limit_mb: Mapped[int] = mapped_column(Integer, nullable=False, default=256)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="published")
    is_seed_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    test_cases: Mapped[list["CodingTestCase"]] = relationship(
        "CodingTestCase",
        back_populates="problem",
        cascade="all, delete-orphan",
        order_by="CodingTestCase.case_order",
    )


class CodingTestCase(Base, TimestampMixin):
    """Sample and hidden test cases for coding/SQL problems."""

    __tablename__ = "coding_test_cases"
    __table_args__ = (Index("ix_coding_test_cases_problem", "problem_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    problem_id: Mapped[int] = mapped_column(
        ForeignKey("coding_problems.id", ondelete="CASCADE"), nullable=False
    )
    input_data: Mapped[str] = mapped_column(Text, nullable=False, default="")
    expected_output: Mapped[str] = mapped_column(Text, nullable=False)
    is_sample: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    case_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    explanation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    problem: Mapped["CodingProblem"] = relationship("CodingProblem", back_populates="test_cases")


class CodingSubmission(Base, TimestampMixin):
    """Student coding or SQL submission and execution/review status."""

    __tablename__ = "coding_submissions"
    __table_args__ = (Index("ix_coding_submissions_student_prob", "student_id", "problem_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    problem_id: Mapped[int] = mapped_column(
        ForeignKey("coding_problems.id", ondelete="CASCADE"), nullable=False
    )
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    language: Mapped[str] = mapped_column(String(30), nullable=False)
    source_code: Mapped[str] = mapped_column(Text, nullable=False)
    verdict: Mapped[str] = mapped_column(
        String(40), nullable=False, default="PENDING_COACH_REVIEW"
    )  # ACCEPTED, WRONG_ANSWER, COMPILATION_ERROR, RUNTIME_ERROR, TIME_LIMIT_EXCEEDED, EXECUTION_UNAVAILABLE, PENDING_COACH_REVIEW, COACH_REVIEWED
    passed_test_cases: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_test_cases: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    execution_time_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    stdout_preview: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    stderr_preview: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    submission_mode: Mapped[str] = mapped_column(
        String(30), nullable=False, default="automated"
    )  # automated, coach_review
    coach_reviewer_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    coach_feedback: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
