"""Resume uploads, rule-based checklist state, and manual coach review models."""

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


class Resume(Base, TimestampMixin):
    """Student-uploaded resume metadata and rule-based checklist."""

    __tablename__ = "resumes"
    __table_args__ = (Index("ix_resumes_student", "student_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    version_label: Mapped[str] = mapped_column(String(100), nullable=False)
    target_role: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(500), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(150), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    checklist_status: Mapped[dict[str, bool]] = mapped_column(
        JSON,
        nullable=False,
        default=lambda: {
            "contact_information": False,
            "professional_summary": False,
            "education": False,
            "technical_skills": False,
            "projects": False,
            "work_experience": False,
            "certifications": False,
            "achievements": False,
            "formatting_consistency": False,
        },
    )

    reviews: Mapped[list["ResumeReview"]] = relationship(
        "ResumeReview", back_populates="resume", cascade="all, delete-orphan"
    )


class ResumeReview(Base, TimestampMixin):
    """Coach manual review request and section-wise feedback on a student resume."""

    __tablename__ = "resume_reviews"
    __table_args__ = (Index("ix_resume_reviews_coach_status", "coach_id", "status"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    resume_id: Mapped[int] = mapped_column(ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    coach_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    student_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="requested"
    )  # requested, in_review, completed
    section_feedback: Mapped[dict[str, str]] = mapped_column(JSON, nullable=False, default=dict)
    overall_comments: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    resume: Mapped["Resume"] = relationship("Resume", back_populates="reviews")
