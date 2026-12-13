"""Authentication service: registration, Argon2 login, rotating refresh tokens, password reset."""

import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.orm import Session, joinedload

from app.auth.schemas import (
    CoachApplyRequest,
    StudentRegisterRequest,
    UserSummary,
)
from app.core.config import get_settings
from app.core.email_service import send_password_reset_email
from app.core.exceptions import ConflictError, ForbiddenError, UnauthorizedError
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    hash_password,
    hash_token,
    needs_rehash,
    verify_password,
)
from app.notifications.service import ensure_utc, write_audit_log
from app.users.models import (
    CoachApplication,
    CoachProfile,
    PasswordResetToken,
    RefreshSession,
    Role,
    StudentProfile,
    User,
)

logger = logging.getLogger("interviewprep.auth")


def ensure_default_roles(db: Session) -> dict[str, Role]:
    """Ensure student, coach, and admin roles exist in the database."""
    definitions = {
        "student": (
            "Student / Job Seeker preparing for technical, aptitude, and HR interviews",
            ["practice:read", "practice:submit", "assessments:take", "bookings:create", "resumes:manage"],
        ),
        "coach": (
            "Approved Interview Coach / Mentor",
            ["coaching:manage", "evaluations:submit", "resumes:review", "assignments:manage"],
        ),
        "admin": (
            "Platform Administrator",
            ["admin:all", "users:manage", "content:manage", "reports:export", "audit:read"],
        ),
    }
    roles: dict[str, Role] = {}
    for name, (desc, perms) in definitions.items():
        role = db.query(Role).filter(Role.name == name).first()
        if not role:
            role = Role(name=name, description=desc, permissions=perms)
            db.add(role)
            db.flush()
        roles[name] = role
    return roles


def serialize_user_summary(user: User) -> UserSummary:
    return UserSummary(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role.name if user.role else "student",
        status=user.status,
        timezone=user.timezone,
        xp_points=user.xp_points,
        current_streak=user.current_streak,
        longest_streak=user.longest_streak,
        leaderboard_opt_in=user.leaderboard_opt_in,
        last_login_at=ensure_utc(user.last_login_at),
    )


def register_student(db: Session, payload: StudentRegisterRequest, ip_address: Optional[str]) -> User:
    """Register a new active student account and empty student profile."""
    email = payload.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise ConflictError("An account with this email already exists", code="email_exists")

    roles = ensure_default_roles(db)
    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        role_id=roles["student"].id,
        status="active",
        timezone=payload.timezone,
    )
    db.add(user)
    db.flush()

    profile = StudentProfile(
        user_id=user.id,
        college_name=payload.college_name,
        degree=payload.degree,
        graduation_year=payload.graduation_year,
    )
    db.add(profile)
    write_audit_log(
        db,
        actor_user_id=user.id,
        action="student.registered",
        entity_type="user",
        entity_id=str(user.id),
        ip_address=ip_address,
        details={"email": email},
    )
    db.commit()
    return db.query(User).options(joinedload(User.role)).filter(User.id == user.id).one()


def apply_as_coach(db: Session, payload: CoachApplyRequest, ip_address: Optional[str]) -> CoachApplication:
    """Submit a coach application; account stays pending_approval until admin approves."""
    email = payload.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise ConflictError("An account with this email already exists", code="email_exists")

    roles = ensure_default_roles(db)
    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        role_id=roles["coach"].id,
        status="pending_approval",
        timezone=payload.timezone,
    )
    db.add(user)
    db.flush()

    application = CoachApplication(
        user_id=user.id,
        designation=payload.designation.strip(),
        organization=payload.organization,
        years_of_experience=payload.years_of_experience,
        expertise_areas=payload.expertise_areas,
        qualifications=payload.qualifications.strip(),
        motivation=payload.motivation.strip(),
        linkedin_or_portfolio=payload.linkedin_or_portfolio,
        status="pending",
    )
    db.add(application)
    db.add(
        CoachProfile(
            user_id=user.id,
            designation=payload.designation.strip(),
            organization=payload.organization,
            years_of_experience=payload.years_of_experience,
            expertise_areas=payload.expertise_areas,
            qualifications=payload.qualifications.strip(),
            is_accepting_bookings=False,
        )
    )
    write_audit_log(
        db,
        actor_user_id=user.id,
        action="coach.application_submitted",
        entity_type="coach_application",
        entity_id=str(user.id),
        ip_address=ip_address,
        details={"email": email, "designation": payload.designation},
    )
    db.commit()
    db.refresh(application)
    return application


def authenticate_user(
    db: Session,
    email: str,
    password: str,
    user_agent: Optional[str],
    ip_address: Optional[str],
) -> tuple[User, str, str]:
    """Authenticate user credentials, verify status, and issue access + refresh tokens."""
    normalized = email.strip().lower()
    user = (
        db.query(User)
        .options(joinedload(User.role))
        .filter(User.email == normalized)
        .first()
    )
    if not user or not verify_password(password, user.password_hash):
        write_audit_log(
            db,
            actor_user_id=user.id if user else None,
            action="auth.login_failed",
            entity_type="user",
            entity_id=str(user.id) if user else None,
            ip_address=ip_address,
            details={"email": normalized},
        )
        db.commit()
        raise UnauthorizedError("Invalid email or password", code="invalid_credentials")

    if user.status == "pending_approval":
        raise ForbiddenError(
            "Your coach application is still pending administrator approval.",
            code="pending_approval",
        )
    if user.status != "active":
        raise ForbiddenError(
            f"Your account is {user.status}. Please contact an administrator.",
            code="account_inactive",
        )

    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)

    now = datetime.now(timezone.utc)
    user.last_login_at = now
    raw_refresh = generate_opaque_token(32)
    settings = get_settings()
    session = RefreshSession(
        user_id=user.id,
        token_hash=hash_token(raw_refresh),
        family_id=uuid.uuid4().hex,
        user_agent=(user_agent or "")[:300],
        ip_address=ip_address,
        expires_at=now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )
    db.add(session)
    write_audit_log(
        db,
        actor_user_id=user.id,
        action="auth.login_success",
        entity_type="user",
        entity_id=str(user.id),
        ip_address=ip_address,
    )
    db.commit()

    access_token = create_access_token(user.id, user.role.name, user.email)
    return user, access_token, raw_refresh


def rotate_refresh_session(
    db: Session,
    raw_refresh_token: str,
    user_agent: Optional[str],
    ip_address: Optional[str],
) -> tuple[User, str, str]:
    """Validate and rotate an opaque refresh token, revoking family on reuse."""
    token_digest = hash_token(raw_refresh_token)
    session = (
        db.query(RefreshSession)
        .filter(RefreshSession.token_hash == token_digest)
        .first()
    )
    if not session:
        raise UnauthorizedError("Invalid refresh session")

    now = datetime.now(timezone.utc)
    if session.revoked_at is not None:
        # Refresh token reuse detected -> revoke entire token family
        db.query(RefreshSession).filter(
            RefreshSession.family_id == session.family_id,
            RefreshSession.revoked_at.is_(None),
        ).update({"revoked_at": now})
        write_audit_log(
            db,
            actor_user_id=session.user_id,
            action="auth.refresh_reuse_detected",
            entity_type="refresh_session",
            entity_id=str(session.id),
            ip_address=ip_address,
        )
        db.commit()
        raise UnauthorizedError("Refresh token has already been used or revoked")

    expires_at = ensure_utc(session.expires_at)
    if expires_at is None or expires_at <= now:
        session.revoked_at = now
        db.commit()
        raise UnauthorizedError("Refresh session expired")

    user = (
        db.query(User)
        .options(joinedload(User.role))
        .filter(User.id == session.user_id)
        .first()
    )
    if not user or user.status != "active":
        raise ForbiddenError("Account is no longer active")

    session.revoked_at = now
    new_raw_refresh = generate_opaque_token(32)
    settings = get_settings()
    new_session = RefreshSession(
        user_id=user.id,
        token_hash=hash_token(new_raw_refresh),
        family_id=session.family_id,
        user_agent=(user_agent or "")[:300],
        ip_address=ip_address,
        expires_at=now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )
    db.add(new_session)
    db.commit()

    access_token = create_access_token(user.id, user.role.name, user.email)
    return user, access_token, new_raw_refresh


def revoke_refresh_session(db: Session, raw_refresh_token: Optional[str]) -> None:
    """Revoke a refresh token on logout."""
    if not raw_refresh_token:
        return
    token_digest = hash_token(raw_refresh_token)
    session = (
        db.query(RefreshSession)
        .filter(RefreshSession.token_hash == token_digest, RefreshSession.revoked_at.is_(None))
        .first()
    )
    if session:
        session.revoked_at = datetime.now(timezone.utc)
        db.commit()


def change_user_password(
    db: Session,
    user: User,
    current_password: str,
    new_password: str,
    ip_address: Optional[str],
) -> None:
    """Verify current password, update hash, and revoke other refresh sessions."""
    if not verify_password(current_password, user.password_hash):
        raise UnauthorizedError("Current password is incorrect")
    user.password_hash = hash_password(new_password)
    now = datetime.now(timezone.utc)
    db.query(RefreshSession).filter(
        RefreshSession.user_id == user.id,
        RefreshSession.revoked_at.is_(None),
    ).update({"revoked_at": now})
    write_audit_log(
        db,
        actor_user_id=user.id,
        action="auth.password_changed",
        entity_type="user",
        entity_id=str(user.id),
        ip_address=ip_address,
    )
    db.commit()


def request_password_reset(db: Session, email: str, ip_address: Optional[str]) -> None:
    """Create a single-use reset token and optionally email via local SMTP; never expose token."""
    normalized = email.strip().lower()
    user = db.query(User).filter(User.email == normalized, User.status == "active").first()
    if not user:
        return

    settings = get_settings()
    now = datetime.now(timezone.utc)
    # Invalidate any prior unused reset tokens for this user
    db.query(PasswordResetToken).filter(
        PasswordResetToken.user_id == user.id,
        PasswordResetToken.used_at.is_(None),
    ).update({"used_at": now})

    raw_token = generate_opaque_token(32)
    reset_record = PasswordResetToken(
        user_id=user.id,
        token_hash=hash_token(raw_token),
        expires_at=now + timedelta(minutes=settings.PASSWORD_RESET_EXPIRE_MINUTES),
    )
    db.add(reset_record)
    write_audit_log(
        db,
        actor_user_id=user.id,
        action="auth.password_reset_requested",
        entity_type="user",
        entity_id=str(user.id),
        ip_address=ip_address,
    )
    db.commit()

    reset_url = f"{settings.FRONTEND_URL.rstrip('/')}/reset-password?token={raw_token}"
    delivered = send_password_reset_email(user.email, reset_url)
    if not delivered and settings.DEBUG:
        logger.info("Local dev password reset URL generated for %s (SMTP disabled)", user.email)


def confirm_password_reset(db: Session, raw_token: str, new_password: str, ip_address: Optional[str]) -> None:
    """Consume a valid single-use reset token and update the password."""
    digest = hash_token(raw_token)
    record = (
        db.query(PasswordResetToken)
        .filter(PasswordResetToken.token_hash == digest)
        .first()
    )
    now = datetime.now(timezone.utc)
    expires_at = ensure_utc(record.expires_at) if record else None
    if not record or record.used_at is not None or not expires_at or expires_at <= now:
        raise UnauthorizedError("Invalid or expired password reset token")

    user = db.query(User).filter(User.id == record.user_id).first()
    if not user or user.status != "active":
        raise ForbiddenError("Account cannot be reset in its current state")

    record.used_at = now
    user.password_hash = hash_password(new_password)
    db.query(RefreshSession).filter(
        RefreshSession.user_id == user.id,
        RefreshSession.revoked_at.is_(None),
    ).update({"revoked_at": now})
    write_audit_log(
        db,
        actor_user_id=user.id,
        action="auth.password_reset_completed",
        entity_type="user",
        entity_id=str(user.id),
        ip_address=ip_address,
    )
    db.commit()
