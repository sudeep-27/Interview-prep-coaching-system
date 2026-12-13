"""Authentication API routes."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.auth.schemas import (
    AuthResponse,
    ChangePasswordRequest,
    CoachApplyRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RefreshRequest,
    ResetPasswordRequest,
    SessionItem,
    StudentRegisterRequest,
    UserSummary,
)
from app.auth.service import (
    apply_as_coach,
    authenticate_user,
    change_user_password,
    confirm_password_reset,
    register_student,
    request_password_reset,
    revoke_refresh_session,
    rotate_refresh_session,
    serialize_user_summary,
)
from app.core.database import get_db
from app.core.dependencies import get_current_user, verify_cookie_csrf
from app.core.exceptions import UnauthorizedError
from app.core.rate_limit import get_client_ip, rate_limiter
from app.core.security import (
    REFRESH_COOKIE_NAME,
    clear_auth_cookies,
    create_access_token,
    create_csrf_token,
    generate_opaque_token,
    hash_token,
    set_auth_cookies,
)
from app.core.config import get_settings
from app.notifications.service import ensure_utc
from app.users.models import RefreshSession, User

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: StudentRegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    """Register a new student account and sign them in."""
    ip = get_client_ip(request)
    rate_limiter.check(f"register:{ip}", max_requests=10, window_seconds=300)
    user = register_student(db, payload, ip)
    # Create initial refresh session
    import uuid
    from datetime import timedelta

    now = datetime.now(timezone.utc)
    raw_refresh = generate_opaque_token(32)
    settings = get_settings()
    db.add(
        RefreshSession(
            user_id=user.id,
            token_hash=hash_token(raw_refresh),
            family_id=uuid.uuid4().hex,
            user_agent=(request.headers.get("User-Agent") or "")[:300],
            ip_address=ip,
            expires_at=now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        )
    )
    db.commit()

    access_token = create_access_token(user.id, user.role.name, user.email)
    csrf_token = set_auth_cookies(response, access_token, raw_refresh)
    return AuthResponse(
        user=serialize_user_summary(user),
        access_token=access_token,
        csrf_token=csrf_token,
    )


@router.post("/coach-apply", status_code=status.HTTP_201_CREATED)
def coach_apply(
    payload: CoachApplyRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Submit a coach application for administrator approval."""
    ip = get_client_ip(request)
    rate_limiter.check(f"coach_apply:{ip}", max_requests=5, window_seconds=600)
    application = apply_as_coach(db, payload, ip)
    return {
        "message": "Coach application submitted successfully. An administrator will review your profile.",
        "application_id": application.id,
        "status": application.status,
    }


@router.post("/login", response_model=AuthResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    """Authenticate credentials and set HttpOnly JWT + refresh cookies."""
    ip = get_client_ip(request)
    rate_limiter.check(f"login:{ip}:{payload.email.strip().lower()}", max_requests=10, window_seconds=300)
    user, access_token, raw_refresh = authenticate_user(
        db,
        payload.email,
        payload.password,
        request.headers.get("User-Agent"),
        ip,
    )
    csrf_token = set_auth_cookies(response, access_token, raw_refresh)
    return AuthResponse(
        user=serialize_user_summary(user),
        access_token=access_token,
        csrf_token=csrf_token,
    )


@router.post("/refresh", response_model=AuthResponse)
def refresh_tokens(
    request: Request,
    response: Response,
    payload: RefreshRequest | None = None,
    db: Session = Depends(get_db),
):
    """Rotate refresh token and issue a fresh access token."""
    cookie_refresh = request.cookies.get(REFRESH_COOKIE_NAME)
    raw_refresh = cookie_refresh or (payload.refresh_token if payload else None)
    if not raw_refresh:
        raise UnauthorizedError("Refresh token missing")

    if cookie_refresh:
        verify_cookie_csrf(request)

    user, access_token, new_refresh = rotate_refresh_session(
        db,
        raw_refresh,
        request.headers.get("User-Agent"),
        get_client_ip(request),
    )
    csrf_token = set_auth_cookies(response, access_token, new_refresh)
    return AuthResponse(
        user=serialize_user_summary(user),
        access_token=access_token,
        csrf_token=csrf_token,
    )


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    """Revoke current refresh session and clear authentication cookies."""
    cookie_refresh = request.cookies.get(REFRESH_COOKIE_NAME)
    if cookie_refresh:
        verify_cookie_csrf(request)
    revoke_refresh_session(db, cookie_refresh)
    clear_auth_cookies(response)
    return {"message": "Logged out successfully"}


@router.get("/me", response_model=UserSummary)
def get_me(current_user: User = Depends(get_current_user)):
    """Return the authenticated user's summary."""
    return serialize_user_summary(current_user)


@router.get("/csrf")
def get_csrf_token(response: Response):
    """Issue a fresh CSRF cookie for browser clients."""
    from app.core.config import get_settings
    from app.core.security import CSRF_COOKIE_NAME

    settings = get_settings()
    token = create_csrf_token()
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=token,
        httponly=False,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/",
    )
    return {"csrf_token": token}


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Change password for the currently authenticated user."""
    change_user_password(
        db,
        current_user,
        payload.current_password,
        payload.new_password,
        get_client_ip(request),
    )
    return {"message": "Password changed successfully. Please sign in again on other devices."}


@router.post("/forgot-password")
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Request a single-use password reset token without revealing account existence."""
    ip = get_client_ip(request)
    rate_limiter.check(f"forgot:{ip}", max_requests=5, window_seconds=300)
    request_password_reset(db, payload.email, ip)
    return {
        "message": "If an active account exists for that email, password reset instructions have been issued."
    }


@router.post("/reset-password")
def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Reset password using a single-use token."""
    confirm_password_reset(db, payload.token, payload.new_password, get_client_ip(request))
    return {"message": "Password reset successfully. You may now sign in with your new password."}


@router.get("/sessions", response_model=list[SessionItem])
def list_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List refresh sessions belonging to the authenticated user."""
    now = datetime.now(timezone.utc)
    sessions = (
        db.query(RefreshSession)
        .filter(RefreshSession.user_id == current_user.id)
        .order_by(RefreshSession.created_at.desc())
        .limit(20)
        .all()
    )
    return [
        SessionItem(
            id=s.id,
            user_agent=s.user_agent,
            ip_address=s.ip_address,
            created_at=ensure_utc(s.created_at) or now,
            expires_at=ensure_utc(s.expires_at) or now,
            is_active=(s.revoked_at is None and (ensure_utc(s.expires_at) or now) > now),
        )
        for s in sessions
    ]


@router.post("/sessions/{session_id}/revoke")
def revoke_session_by_id(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Revoke one of the current user's active sessions."""
    session = (
        db.query(RefreshSession)
        .filter(RefreshSession.id == session_id, RefreshSession.user_id == current_user.id)
        .first()
    )
    if session and session.revoked_at is None:
        session.revoked_at = datetime.now(timezone.utc)
        db.commit()
    return {"message": "Session revoked"}
