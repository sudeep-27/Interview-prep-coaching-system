"""Company profiles, job roles, and preparation track association models."""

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
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin


class Company(Base, TimestampMixin):
    """Configurable company preparation profiles."""

    __tablename__ = "companies"
    __table_args__ = (Index("ix_companies_slug", "slug"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(160), unique=True, nullable=False)
    industry: Mapped[str] = mapped_column(String(120), nullable=False, default="Technology")
    overview: Mapped[str] = mapped_column(Text, nullable=False)
    available_roles: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    recruitment_stages: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)
    technical_topics: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    aptitude_topics: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    hr_focus_areas: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    preparation_checklist: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    reference_links: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)
    official_info_note: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="General preparation guidance curated for practice; verify official job postings for current hiring stages.",
    )
    pattern_verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_seed_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    company_questions: Mapped[list["CompanyQuestion"]] = relationship(
        "CompanyQuestion", back_populates="company", cascade="all, delete-orphan"
    )


class JobRole(Base, TimestampMixin):
    """Job-role-specific preparation tracks."""

    __tablename__ = "job_roles"
    __table_args__ = (Index("ix_job_roles_slug", "slug"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(160), unique=True, nullable=False)
    overview: Mapped[str] = mapped_column(Text, nullable=False)
    required_skills: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    recommended_subjects: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    preparation_milestones: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_seed_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    role_topics: Mapped[list["JobRoleTopic"]] = relationship(
        "JobRoleTopic", back_populates="job_role", cascade="all, delete-orphan"
    )


class CompanyQuestion(Base, TimestampMixin):
    """Association between companies and relevant practice questions."""

    __tablename__ = "company_questions"
    __table_args__ = (
        UniqueConstraint("company_id", "question_id", name="uq_company_question"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id", ondelete="CASCADE"), nullable=False)
    relevance_note: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    company: Mapped["Company"] = relationship("Company", back_populates="company_questions")


class JobRoleTopic(Base, TimestampMixin):
    """Weighted topic mapping for each job-role preparation track."""

    __tablename__ = "job_role_topics"
    __table_args__ = (
        UniqueConstraint("job_role_id", "topic_id", name="uq_job_role_topic"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_role_id: Mapped[int] = mapped_column(ForeignKey("job_roles.id", ondelete="CASCADE"), nullable=False)
    topic_id: Mapped[int] = mapped_column(ForeignKey("topics.id", ondelete="CASCADE"), nullable=False)
    priority_weight: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    job_role: Mapped["JobRole"] = relationship("JobRole", back_populates="role_topics")
