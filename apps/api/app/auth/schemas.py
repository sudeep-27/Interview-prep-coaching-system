"""Pydantic schemas for authentication, registration, coach application, and password resets."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class StudentRegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    timezone: str = Field(default="Asia/Kolkata", max_length=64)
    college_name: Optional[str] = Field(default=None, max_length=200)
    degree: Optional[str] = Field(default=None, max_length=120)
    graduation_year: Optional[int] = Field(default=None, ge=2000, le=2035)


class CoachApplyRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    timezone: str = Field(default="Asia/Kolkata", max_length=64)
    designation: str = Field(..., min_length=2, max_length=150)
    organization: Optional[str] = Field(default=None, max_length=150)
    years_of_experience: int = Field(..., ge=0, le=60)
    expertise_areas: list[str] = Field(default_factory=list, min_length=1)
    qualifications: str = Field(..., min_length=5, max_length=2000)
    motivation: str = Field(..., min_length=10, max_length=3000)
    linkedin_or_portfolio: Optional[str] = Field(default=None, max_length=500)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=16, max_length=200)
    new_password: str = Field(..., min_length=8, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: Optional[str] = None


class UserSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: str
    status: str
    timezone: str
    xp_points: int
    current_streak: int
    longest_streak: int
    leaderboard_opt_in: bool
    last_login_at: Optional[datetime] = None


class AuthResponse(BaseModel):
    user: UserSummary
    access_token: str
    token_type: str = "bearer"
    csrf_token: str


class SessionItem(BaseModel):
    id: int
    user_agent: Optional[str] = None
    ip_address: Optional[str] = None
    created_at: datetime
    expires_at: datetime
    is_active: bool
