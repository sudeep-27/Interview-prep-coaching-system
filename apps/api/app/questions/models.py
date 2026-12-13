"""Question bank, categories, topics, tags, bookmarks, practice, and reporting models."""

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


class Category(Base, TimestampMixin):
    """Top-level preparation category (Technical, Aptitude, HR & Behavioural)."""

    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    domain_type: Mapped[str] = mapped_column(
        String(30), nullable=False, default="technical"
    )  # technical, aptitude, hr
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    topics: Mapped[list["Topic"]] = relationship(
        "Topic", back_populates="category", cascade="all, delete-orphan"
    )


class Topic(Base, TimestampMixin):
    """Subject/subcategory within a preparation category."""

    __tablename__ = "topics"
    __table_args__ = (
        UniqueConstraint("category_id", "slug", name="uq_topic_category_slug"),
        Index("ix_topics_category_id", "category_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    slug: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    category: Mapped["Category"] = relationship("Category", back_populates="topics")
    questions: Mapped[list["Question"]] = relationship("Question", back_populates="topic")


class Question(Base, TimestampMixin):
    """Interview preparation question supporting MCQ, MSQ, T/F, short, descriptive, coding, SQL, behavioural."""

    __tablename__ = "questions"
    __table_args__ = (
        Index("ix_questions_topic_diff_status", "topic_id", "difficulty", "status"),
        Index("ix_questions_type_status", "question_type", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False)
    topic_id: Mapped[int] = mapped_column(ForeignKey("topics.id", ondelete="RESTRICT"), nullable=False)
    question_type: Mapped[str] = mapped_column(
        String(40), nullable=False, default="mcq"
    )  # mcq, msq, true_false, short_answer, descriptive, coding, sql, behavioural
    difficulty: Mapped[str] = mapped_column(
        String(20), nullable=False, default="medium"
    )  # easy, medium, hard
    correct_answer_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    accepted_keywords: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    reference_solution: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    expected_time_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=90)
    max_marks: Mapped[float] = mapped_column(Numeric(6, 2), nullable=False, default=1.0)
    job_role_tags: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="published"
    )  # draft, published, archived
    created_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    is_seed_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    topic: Mapped["Topic"] = relationship("Topic", back_populates="questions")
    category: Mapped["Category"] = relationship("Category")
    options: Mapped[list["QuestionOption"]] = relationship(
        "QuestionOption", back_populates="question", cascade="all, delete-orphan", order_by="QuestionOption.option_order"
    )
    tags: Mapped[list["QuestionTag"]] = relationship(
        "QuestionTag", back_populates="question", cascade="all, delete-orphan"
    )


class QuestionOption(Base, TimestampMixin):
    """Answer choices for MCQ, MSQ, and True/False questions."""

    __tablename__ = "question_options"
    __table_args__ = (Index("ix_question_options_question_id", "question_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id", ondelete="CASCADE"), nullable=False)
    option_key: Mapped[str] = mapped_column(String(10), nullable=False)  # A, B, C, D
    option_text: Mapped[str] = mapped_column(Text, nullable=False)
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    option_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    question: Mapped["Question"] = relationship("Question", back_populates="options")


class QuestionTag(Base, TimestampMixin):
    """Searchable tags attached to questions."""

    __tablename__ = "question_tags"
    __table_args__ = (
        UniqueConstraint("question_id", "tag_name", name="uq_question_tag"),
        Index("ix_question_tags_name", "tag_name"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id", ondelete="CASCADE"), nullable=False)
    tag_name: Mapped[str] = mapped_column(String(80), nullable=False)

    question: Mapped["Question"] = relationship("Question", back_populates="tags")


class Bookmark(Base, TimestampMixin):
    """Student bookmarked questions."""

    __tablename__ = "bookmarks"
    __table_args__ = (UniqueConstraint("user_id", "question_id", name="uq_user_question_bookmark"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id", ondelete="CASCADE"), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)


class PracticeSession(Base, TimestampMixin):
    """Configured interactive practice session."""

    __tablename__ = "practice_sessions"
    __table_args__ = (Index("ix_practice_sessions_student", "student_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    mode: Mapped[str] = mapped_column(
        String(40), nullable=False, default="topic"
    )  # topic, difficulty, random, company, job_role, incorrect, bookmarked, unattempted, custom
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    filters_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    question_ids: Mapped[list[int]] = mapped_column(JSON, nullable=False, default=list)
    hide_answers_until_submit: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    total_questions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    attempted_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    correct_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="in_progress")
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class QuestionAttempt(Base, TimestampMixin):
    """Persistent record of each submitted student practice attempt."""

    __tablename__ = "question_attempts"
    __table_args__ = (
        Index("ix_question_attempts_student_question", "student_id", "question_id"),
        Index("ix_question_attempts_session", "practice_session_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id", ondelete="CASCADE"), nullable=False)
    practice_session_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("practice_sessions.id", ondelete="SET NULL"), nullable=True
    )
    selected_option_ids: Mapped[list[int]] = mapped_column(JSON, nullable=False, default=list)
    submitted_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_correct: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    marks_awarded: Mapped[float] = mapped_column(Numeric(6, 2), nullable=False, default=0.0)
    time_taken_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    evaluation_status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="auto_graded"
    )  # auto_graded, self_reviewed, pending_coach_review
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class QuestionReport(Base, TimestampMixin):
    """Student-submitted issue report on a question for admin moderation."""

    __tablename__ = "question_reports"
    __table_args__ = (Index("ix_question_reports_status", "status"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id", ondelete="CASCADE"), nullable=False)
    reported_by_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    reason: Mapped[str] = mapped_column(String(120), nullable=False)
    details: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="open"
    )  # open, resolved, dismissed
    resolution_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    resolved_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
