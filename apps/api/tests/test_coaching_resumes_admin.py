"""Backend tests for coaching booking conflicts, evaluations, study plans, resume validation, and reports."""

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.conftest import auth_headers


def _setup_coach_and_student(client: TestClient) -> tuple[str, int, str, int]:
    # Register student
    s_res = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Booking Student", "email": "bookstu@example.com", "password": "Password@123"},
    )
    s_token = s_res.json()["access_token"]
    s_id = s_res.json()["user"]["id"]

    # Apply coach + approve by admin
    c_app = client.post(
        "/api/v1/auth/coach-apply",
        json={
            "full_name": "Booking Coach",
            "email": "bookcoach@example.com",
            "password": "Password@123",
            "designation": "Lead Engineer",
            "years_of_experience": 6,
            "expertise_areas": ["DSA", "Backend"],
            "qualifications": "B.Tech CS",
            "motivation": "Helping candidates succeed in technical interviews.",
        },
    )
    app_id = c_app.json()["application_id"]
    admin_token = client.post(
        "/api/v1/auth/login",
        json={"email": "admin.test@interviewprep.app", "password": "AdminTest@123"},
    ).json()["access_token"]
    client.post(
        f"/api/v1/admin/coach-applications/{app_id}/review",
        headers=auth_headers(admin_token),
        json={"decision": "approved"},
    )
    c_login = client.post(
        "/api/v1/auth/login",
        json={"email": "bookcoach@example.com", "password": "Password@123"},
    ).json()
    return s_token, s_id, c_login["access_token"], c_login["user"]["id"]


def test_coaching_booking_conflict_lifecycle_and_evaluation_report(
    client: TestClient, seeded_basics: dict
):
    s_token, s_id, c_token, c_id = _setup_coach_and_student(client)

    start = (datetime.now(timezone.utc) + timedelta(days=2)).replace(minute=0, second=0, microsecond=0)
    end = start + timedelta(hours=1)
    slot_res = client.post(
        "/api/v1/bookings/availability",
        headers=auth_headers(c_token),
        json={"start_time": start.isoformat(), "end_time": end.isoformat(), "notes": "DSA Mock"},
    )
    assert slot_res.status_code == 201
    slot_id = slot_res.json()["id"]

    # Student books slot
    book1 = client.post(
        "/api/v1/bookings",
        headers=auth_headers(s_token),
        json={
            "coach_id": c_id,
            "availability_id": slot_id,
            "session_type": "mock_interview",
            "topic_focus": "Graphs and Trees",
        },
    )
    assert book1.status_code == 201
    booking_id = book1.json()["id"]

    # Second student cannot double-book same slot
    s2_token = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Second Student", "email": "stu2@example.com", "password": "Password@123"},
    ).json()["access_token"]
    book2 = client.post(
        "/api/v1/bookings",
        headers=auth_headers(s2_token),
        json={
            "coach_id": c_id,
            "availability_id": slot_id,
            "session_type": "mock_interview",
            "topic_focus": "Overlap test",
        },
    )
    assert book2.status_code == 409

    # Coach confirms and completes session
    assert client.patch(
        f"/api/v1/bookings/{booking_id}/status",
        headers=auth_headers(c_token),
        json={"status": "confirmed", "meeting_link": "https://meet.example.local/room"},
    ).status_code == 200
    assert client.patch(
        f"/api/v1/bookings/{booking_id}/status",
        headers=auth_headers(c_token),
        json={"status": "completed"},
    ).status_code == 200

    # Coach submits weighted evaluation
    criteria = client.get("/api/v1/evaluations/criteria").json()["items"]
    eval_res = client.post(
        "/api/v1/evaluations",
        headers=auth_headers(c_token),
        json={
            "student_id": s_id,
            "booking_id": booking_id,
            "criterion_scores": [{"criterion_id": c["id"], "score": 8.0} for c in criteria],
            "strengths": "Strong BFS/DFS intuition.",
            "weaknesses": "Needs faster complexity estimation.",
            "detailed_feedback": "Good structured problem-solving approach during the session.",
            "suggested_improvements": "Practise 5 medium graph problems this week.",
            "readiness_recommendation": "almost_ready",
        },
    )
    assert eval_res.status_code == 201
    eval_id = eval_res.json()["id"]
    assert eval_res.json()["overall_score"] == 80.0

    # Student downloads PDF evaluation report; another student is blocked
    pdf_ok = client.get(f"/api/v1/reports/evaluations/{eval_id}.pdf", headers=auth_headers(s_token))
    assert pdf_ok.status_code == 200
    assert pdf_ok.content.startswith(b"%PDF-")

    pdf_forbidden = client.get(f"/api/v1/reports/evaluations/{eval_id}.pdf", headers=auth_headers(s2_token))
    assert pdf_forbidden.status_code == 403


def test_study_plan_generation_and_resume_upload_validation(client: TestClient, seeded_basics: dict):
    s_token = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Planner Student", "email": "planstu@example.com", "password": "Password@123"},
    ).json()["access_token"]

    target_date = (datetime.now(timezone.utc) + timedelta(days=10)).date().isoformat()
    plan_res = client.post(
        "/api/v1/planner/study-plans/generate",
        headers=auth_headers(s_token),
        json={
            "title": "10-Day Sprint",
            "target_interview_date": target_date,
            "daily_study_minutes": 60,
            "selected_subjects": ["DSA Test", "SQL"],
        },
    )
    assert plan_res.status_code == 201
    tasks = plan_res.json()["tasks"]
    assert len(tasks) >= 10

    # Complete task
    done_res = client.patch(
        f"/api/v1/planner/tasks/{tasks[0]['id']}",
        headers=auth_headers(s_token),
        json={"status": "completed"},
    )
    assert done_res.status_code == 200
    assert done_res.json()["status"] == "completed"

    # Reject invalid fake PDF signature
    bad_upload = client.post(
        "/api/v1/resumes",
        headers=auth_headers(s_token),
        data={"version_label": "Fake PDF", "is_primary": "true"},
        files={"file": ("evil.pdf", b"NOT_A_REAL_PDF_FILE", "application/pdf")},
    )
    assert bad_upload.status_code == 400

    # Accept valid PDF signature
    good_upload = client.post(
        "/api/v1/resumes",
        headers=auth_headers(s_token),
        data={"version_label": "Valid Resume", "is_primary": "true"},
        files={"file": ("resume.pdf", b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF", "application/pdf")},
    )
    assert good_upload.status_code == 201
    resume_id = good_upload.json()["id"]

    dl = client.get(f"/api/v1/resumes/{resume_id}/download", headers=auth_headers(s_token))
    assert dl.status_code == 200
    assert dl.content.startswith(b"%PDF-")
