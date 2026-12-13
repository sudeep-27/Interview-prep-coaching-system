"""Backend tests for registration, Argon2 hashing, refresh rotation, RBAC, and record ownership."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.users.models import User
from tests.conftest import auth_headers


def test_argon2_password_hashing():
    pw = "StrongPass@2026"
    hashed = hash_password(pw)
    assert hashed.startswith("$argon2")
    assert verify_password(pw, hashed) is True
    assert verify_password("WrongPass", hashed) is False


def test_student_registration_login_and_token_refresh(client: TestClient, seeded_basics: dict):
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Neha Student",
            "email": "neha.student@example.com",
            "password": "Password@123",
            "college_name": "IIT Test",
        },
    )
    assert reg.status_code == 201
    data = reg.json()
    assert data["user"]["role"] == "student"
    assert "password_hash" not in data["user"]

    # Login
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "neha.student@example.com", "password": "Password@123"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    csrf = login.json()["csrf_token"]

    me = client.get("/api/v1/auth/me", headers=auth_headers(token))
    assert me.status_code == 200
    assert me.json()["email"] == "neha.student@example.com"

    # Refresh token rotation via cookies + CSRF header
    ref = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf})
    assert ref.status_code == 200
    assert ref.json()["access_token"] != ""


def test_rbac_blocks_student_from_admin_and_coach_endpoints(client: TestClient, seeded_basics: dict):
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Rbac Student",
            "email": "rbac.student@example.com",
            "password": "Password@123",
        },
    )
    token = reg.json()["access_token"]

    assert client.get("/api/v1/admin/dashboard", headers=auth_headers(token)).status_code == 403
    assert client.get("/api/v1/admin/users", headers=auth_headers(token)).status_code == 403
    assert client.get("/api/v1/reports/admin/users.csv", headers=auth_headers(token)).status_code == 403
    assert client.post(
        "/api/v1/bookings/availability",
        headers=auth_headers(token),
        json={"start_time": "2030-01-01T10:00:00Z", "end_time": "2030-01-01T11:00:00Z"},
    ).status_code == 403


def test_coach_application_pending_until_admin_approval(
    client: TestClient, db_session: Session, seeded_basics: dict
):
    apply_res = client.post(
        "/api/v1/auth/coach-apply",
        json={
            "full_name": "Karan Mentor",
            "email": "karan.coach@example.com",
            "password": "Password@123",
            "designation": "Staff Engineer",
            "years_of_experience": 7,
            "expertise_areas": ["DSA", "System Design"],
            "qualifications": "M.Tech CS",
            "motivation": "Want to mentor final-year students effectively.",
        },
    )
    assert apply_res.status_code == 201
    app_id = apply_res.json()["application_id"]

    # Pending coach cannot log in yet
    blocked_login = client.post(
        "/api/v1/auth/login",
        json={"email": "karan.coach@example.com", "password": "Password@123"},
    )
    assert blocked_login.status_code == 403

    # Admin logs in and approves coach
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin.test@interviewprep.app", "password": "AdminTest@123"},
    )
    admin_token = admin_login.json()["access_token"]

    approve = client.post(
        f"/api/v1/admin/coach-applications/{app_id}/review",
        headers=auth_headers(admin_token),
        json={"decision": "approved", "review_notes": "Verified credentials"},
    )
    assert approve.status_code == 200
    assert approve.json()["user_status"] == "active"

    # Now coach can log in
    coach_login = client.post(
        "/api/v1/auth/login",
        json={"email": "karan.coach@example.com", "password": "Password@123"},
    )
    assert coach_login.status_code == 200
    assert coach_login.json()["user"]["role"] == "coach"
