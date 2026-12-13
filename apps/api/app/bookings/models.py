"""Coach availability slots, coaching session bookings, and student reviews."""

from datetime import datetime
from typing import Optional

from sqlalchemy import (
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


class CoachAvailability(Base, TimestampMixin):
    """Configured coach availability windows in UTC."""

    __tablename__ = "coach_availability"
    __table_args__ = (Index("ix_coach_availability_coach_time", "coach_id", "start_time"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    coach_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_booked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notes: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)


class CoachingBooking(Base, TimestampMixin):
    """Coaching session appointment lifecycle record."""

    __tablename__ = "coaching_bookings"
    __table_args__ = (
        Index("ix_coaching_bookings_student", "student_id", "scheduled_start"),
        Index("ix_coaching_bookings_coach", "coach_id", "scheduled_start"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    coach_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    availability_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("coach_availability.id", ondelete="SET NULL"), nullable=True
    )
    session_type: Mapped[str] = mapped_column(
        String(40), nullable=False, default="mock_interview"
    )  # mock_interview, resume_review, career_guidance, technical_mentoring
    topic_focus: Mapped[str] = mapped_column(String(200), nullable=False)
    agenda: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    meeting_mode: Mapped[str] = mapped_column(
        String(30), nullable=False, default="online_link"
    )  # online_link, in_person
    meeting_link: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    location_details: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    scheduled_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    scheduled_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="requested"
    )  # requested, confirmed, in_progress, completed, rejected, cancelled, rescheduled, no_show
    attendance_status: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    cancellation_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    coach_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    review: Mapped[Optional["CoachReview"]] = relationship(
        "CoachReview", back_populates="booking", uselist=False, cascade="all, delete-orphan"
    )


class CoachReview(Base, TimestampMixin):
    """Student rating and review submitted only after a completed coaching booking."""

    __tablename__ = "coach_reviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    booking_id: Mapped[int] = mapped_column(
        ForeignKey("coaching_bookings.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    coach_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)  # 1 to 5
    review_text: Mapped[str] = mapped_column(Text, nullable=False)

    booking: Mapped["CoachingBooking"] = relationship("CoachingBooking", back_populates="review")
