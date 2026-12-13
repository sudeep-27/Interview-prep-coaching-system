"""User, role, profile, coach application, and auth session ORM models."""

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


class Role(Base, TimestampMixin):
    """System roles (student, coach, admin) with configurable permission keys."""

    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    permissions: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)

    users: Mapped[list["User"]] = relationship("User", back_populates="role")


class User(Base, TimestampMixin):
    """Core user account shared across students, coaches, and administrators."""

    __tablename__ = "users"
    __table_args__ = (
        Index("ix_users_email", "email"),
        Index("ix_users_role_status", "role_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id", ondelete="RESTRICT"), nullable=False)
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="active"
    )  # active, pending_approval, suspended, deactivated
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="Asia/Kolkata")
    phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    avatar_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    xp_points: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    current_streak: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    longest_streak: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_activity_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    leaderboard_opt_in: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notification_preferences: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
        default=lambda: {
            "booking_updates": True,
            "session_reminders": True,
            "feedback_alerts": True,
            "study_reminders": True,
            "achievement_alerts": True,
        },
    )
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_seed_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    role: Mapped["Role"] = relationship("Role", back_populates="users")
    student_profile: Mapped[Optional["StudentProfile"]] = relationship(
        "StudentProfile", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    coach_profile: Mapped[Optional["CoachProfile"]] = relationship(
        "CoachProfile", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    coach_application: Mapped[Optional["CoachApplication"]] = relationship(
        "CoachApplication",
        back_populates="user",
        foreign_keys="CoachApplication.user_id",
        uselist=False,
        cascade="all, delete-orphan",
    )
    refresh_sessions: Mapped[list["RefreshSession"]] = relationship(
        "RefreshSession", back_populates="user", cascade="all, delete-orphan"
    )


class StudentProfile(Base, TimestampMixin):
    """Student preparation profile, target role/company, and goals."""

    __tablename__ = "student_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    college_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    degree: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    graduation_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    experience_level: Mapped[str] = mapped_column(String(40), nullable=False, default="fresher")
    target_job_role_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("job_roles.id", ondelete="SET NULL"), nullable=True
    )
    target_company_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("companies.id", ondelete="SET NULL"), nullable=True
    )
    target_interview_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    daily_study_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    preferred_languages: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=lambda: ["python"])
    skills: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    bio: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    user: Mapped["User"] = relationship("User", back_populates="student_profile")


class CoachProfile(Base, TimestampMixin):
    """Approved coach professional profile and aggregated rating stats."""

    __tablename__ = "coach_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    designation: Mapped[str] = mapped_column(String(150), nullable=False, default="Interview Mentor")
    organization: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    years_of_experience: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    expertise_areas: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    qualifications: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    biography: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    meeting_link_default: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    is_accepting_bookings: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    average_rating: Mapped[float] = mapped_column(Numeric(3, 2), nullable=False, default=0.0)
    total_reviews: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    completed_sessions_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    user: Mapped["User"] = relationship("User", back_populates="coach_profile")


class CoachApplication(Base, TimestampMixin):
    """Application submitted by prospective coaches awaiting administrator review."""

    __tablename__ = "coach_applications"
    __table_args__ = (Index("ix_coach_applications_status", "status"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    designation: Mapped[str] = mapped_column(String(150), nullable=False)
    organization: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    years_of_experience: Mapped[int] = mapped_column(Integer, nullable=False)
    expertise_areas: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    qualifications: Mapped[str] = mapped_column(Text, nullable=False)
    motivation: Mapped[str] = mapped_column(Text, nullable=False)
    linkedin_or_portfolio: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="pending"
    )  # pending, approved, rejected
    reviewed_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    review_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship(
        "User", back_populates="coach_application", foreign_keys=[user_id]
    )


class RefreshSession(Base, TimestampMixin):
    """Rotating opaque refresh token session records."""

    __tablename__ = "refresh_sessions"
    __table_args__ = (
        Index("ix_refresh_sessions_user_id", "user_id"),
        UniqueConstraint("token_hash", name="uq_refresh_sessions_token_hash"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    family_id: Mapped[str] = mapped_column(String(64), nullable=False)
    user_agent: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship("User", back_populates="refresh_sessions")


class PasswordResetToken(Base, TimestampMixin):
    """Single-use expiring password reset token records."""

    __tablename__ = "password_reset_tokens"
    __table_args__ = (
        Index("ix_password_reset_user_id", "user_id"),
        UniqueConstraint("token_hash", name="uq_password_reset_token_hash"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
