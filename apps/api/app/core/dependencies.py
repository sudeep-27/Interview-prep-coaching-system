"""Authentication, CSRF, and role-based access control FastAPI dependencies."""

from typing import Callable

import jwt
from fastapi import Depends, Request
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import (
    ACCESS_COOKIE_NAME,
    CSRF_COOKIE_NAME,
    CSRF_HEADER_NAME,
    decode_access_token,
    verify_csrf_token,
)
from app.users.models import User

MUTATING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def _extract_bearer_token(request: Request) -> tuple[str | None, bool]:
    """Return (token, used_cookie_auth)."""
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.lower().startswith("bearer "):
        return auth_header.split(" ", 1)[1].strip(), False
    cookie_token = request.cookies.get(ACCESS_COOKIE_NAME)
    if cookie_token:
        return cookie_token, True
    return None, False


def verify_cookie_csrf(request: Request) -> None:
    """Enforce CSRF double-submit check on cookie-authenticated mutating requests."""
    if request.method in MUTATING_METHODS:
        cookie_csrf = request.cookies.get(CSRF_COOKIE_NAME)
        header_csrf = request.headers.get(CSRF_HEADER_NAME)
        if not verify_csrf_token(cookie_csrf, header_csrf):
            raise ForbiddenError("Invalid or missing CSRF token", code="csrf_invalid")


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> User:
    """Resolve authenticated user from Bearer header or HttpOnly access cookie."""
    token, used_cookie = _extract_bearer_token(request)
    if not token:
        raise UnauthorizedError("Authentication credentials were not provided")

    if used_cookie:
        verify_cookie_csrf(request)

    try:
        payload = decode_access_token(token)
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise UnauthorizedError("Invalid or expired access token") from exc

    user = (
        db.query(User)
        .options(
            joinedload(User.role),
            joinedload(User.student_profile),
            joinedload(User.coach_profile),
        )
        .filter(User.id == user_id)
        .first()
    )
    if not user:
        raise UnauthorizedError("Account not found")
    if user.status != "active":
        raise ForbiddenError(f"Account is currently '{user.status}' and cannot access the system")
    return user


def require_roles(*allowed_roles: str) -> Callable[[User], User]:
    """Dependency factory enforcing one of the allowed role names."""

    def _checker(current_user: User = Depends(get_current_user)) -> User:
        role_name = current_user.role.name if current_user.role else ""
        if role_name not in allowed_roles:
            raise ForbiddenError(
                f"Role '{role_name}' is not authorized to access this resource",
                code="insufficient_role",
            )
        return current_user

    return _checker


require_student = require_roles("student")
require_coach = require_roles("coach")
require_admin = require_roles("admin")
require_coach_or_admin = require_roles("coach", "admin")
