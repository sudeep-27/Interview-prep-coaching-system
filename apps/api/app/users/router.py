"""Account settings, preferences, leaderboard privacy, and account deactivation routes."""

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.schemas import UserSummary
from app.auth.service import serialize_user_summary
from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.exceptions import UnauthorizedError
from app.core.security import verify_password
from app.notifications.service import write_audit_log
from app.users.models import RefreshSession, User

router = APIRouter(prefix="/users", tags=["Users"])


class UpdateAccountSettingsRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    timezone: Optional[str] = Field(default=None, max_length=64)
    phone: Optional[str] = Field(default=None, max_length=30)
    leaderboard_opt_in: Optional[bool] = None
    notification_preferences: Optional[dict[str, bool]] = None


class DeactivateAccountRequest(BaseModel):
    password: str = Field(..., min_length=1, max_length=128)


@router.get("/me/settings")
def get_account_settings(current_user: User = Depends(get_current_user)):
    """Return user account preferences and notification toggles."""
    return {
        "user": serialize_user_summary(current_user),
        "phone": current_user.phone,
        "notification_preferences": current_user.notification_preferences,
    }


@router.patch("/me/settings", response_model=UserSummary)
def update_account_settings(
    payload: UpdateAccountSettingsRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update full name, timezone, phone, leaderboard privacy, or notification settings."""
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.timezone is not None:
        current_user.timezone = payload.timezone.strip()
    if payload.phone is not None:
        current_user.phone = payload.phone.strip() or None
    if payload.leaderboard_opt_in is not None:
        current_user.leaderboard_opt_in = payload.leaderboard_opt_in
    if payload.notification_preferences is not None:
        merged = dict(current_user.notification_preferences or {})
        merged.update(payload.notification_preferences)
        current_user.notification_preferences = merged

    db.commit()
    db.refresh(current_user)
    return serialize_user_summary(current_user)


@router.post("/me/deactivate")
def deactivate_own_account(
    payload: DeactivateAccountRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Allow an authenticated user to deactivate their own account cleanly."""
    if not verify_password(payload.password, current_user.password_hash):
        raise UnauthorizedError("Password confirmation failed")

    now = datetime.now(timezone.utc)
    current_user.status = "deactivated"
    db.query(RefreshSession).filter(
        RefreshSession.user_id == current_user.id,
        RefreshSession.revoked_at.is_(None),
    ).update({"revoked_at": now})
    write_audit_log(
        db,
        actor_user_id=current_user.id,
        action="user.self_deactivated",
        entity_type="user",
        entity_id=str(current_user.id),
    )
    db.commit()
    return {"message": "Account deactivated successfully"}
