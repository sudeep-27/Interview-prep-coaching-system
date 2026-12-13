"""Backend tests for question hiding, practice scoring, timed assessments, negative marking, and SQL sandbox."""

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.assessments.models import AssessmentAttempt
from app.coding.models import CodingProblem, CodingTestCase
from tests.conftest import auth_headers


def _register_and_token(client: TestClient, email: str) -> str:
    res = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Practice Student", "email": email, "password": "Password@123"},
    )
    assert res.status_code == 201
    return res.json()["access_token"]


def test_student_cannot_retrieve_answers_before_submission(client: TestClient, seeded_basics: dict):
    token = _register_and_token(client, "hideans@example.com")
    q_id = seeded_basics["questions"][0].id

    res = client.get(f"/api/v1/questions/{q_id}", headers=auth_headers(token))
    assert res.status_code == 200
    body = res.json()
    assert "explanation" not in body
    for opt in body["options"]:
        assert "is_correct" not in opt


def test_practice_scoring_and_recommendations(client: TestClient, seeded_basics: dict):
    token = _register_and_token(client, "practice1@example.com")
    q = seeded_basics["questions"][0]
    wrong_opt = next(o for o in q.options if not o.is_correct)

    sess = client.post(
        "/api/v1/practice/sessions",
        headers=auth_headers(token),
        json={"mode": "topic", "topic_id": seeded_basics["topic"].id, "question_count": 3},
    )
    assert sess.status_code == 201
    sess_id = sess.json()["id"]

    # Submit wrong answer
    att = client.post(
        "/api/v1/practice/attempt",
        headers=auth_headers(token),
        json={
            "question_id": q.id,
            "practice_session_id": sess_id,
            "selected_option_ids": [wrong_opt.id],
            "time_taken_seconds": 15,
        },
    )
    assert att.status_code == 200
    assert att.json()["is_correct"] is False
    assert att.json()["question_review"]["explanation"] != ""

    # Revision queue contains missed question
    rev = client.get("/api/v1/practice/revision-queue", headers=auth_headers(token))
    assert rev.status_code == 200
    assert any(item["id"] == q.id for item in rev.json()["items"])

    # Recommendations reflect insufficient practice or low accuracy with explicit reasons
    recs = client.get("/api/v1/recommendations", headers=auth_headers(token))
    assert recs.status_code == 200
    assert len(recs.json()["items"]) > 0
    assert all("reason" in item for item in recs.json()["items"])


def test_assessment_negative_marking_duplicate_submit_and_expiry(
    client: TestClient, db_session: Session, seeded_basics: dict
):
    admin_token = client.post(
        "/api/v1/auth/login",
        json={"email": "admin.test@interviewprep.app", "password": "AdminTest@123"},
    ).json()["access_token"]

    qs = seeded_basics["questions"][:2]
    create_assmt = client.post(
        "/api/v1/assessments",
        headers=auth_headers(admin_token),
        json={
            "title": "Negative Marking Quiz",
            "description": "Tests accurate scoring and duplicate prevention.",
            "assessment_type": "technical",
            "difficulty": "easy",
            "duration_minutes": 15,
            "passing_marks": 1.0,
            "negative_marking_ratio": 0.25,
            "max_attempts": 2,
            "questions": [
                {"question_id": qs[0].id, "marks": 2.0, "question_order": 1},
                {"question_id": qs[1].id, "marks": 2.0, "question_order": 2},
            ],
        },
    )
    assert create_assmt.status_code == 201
    assmt_id = create_assmt.json()["id"]

    stu_token = _register_and_token(client, "assmtstu@example.com")
    start = client.post(f"/api/v1/assessments/{assmt_id}/start", headers=auth_headers(stu_token))
    assert start.status_code == 201
    attempt_id = start.json()["attempt_id"]

    # Answer Q0 correctly (+2.0) and Q1 wrongly (-0.5) => net 1.5 / 4.0 = 37.5%
    q0_right = next(o.id for o in qs[0].options if o.is_correct)
    q1_wrong = next(o.id for o in qs[1].options if not o.is_correct)
    client.put(
        f"/api/v1/assessments/attempts/{attempt_id}/answer",
        headers=auth_headers(stu_token),
        json={"question_id": qs[0].id, "selected_option_ids": [q0_right]},
    )
    client.put(
        f"/api/v1/assessments/attempts/{attempt_id}/answer",
        headers=auth_headers(stu_token),
        json={"question_id": qs[1].id, "selected_option_ids": [q1_wrong]},
    )

    submit1 = client.post(f"/api/v1/assessments/attempts/{attempt_id}/submit", headers=auth_headers(stu_token))
    assert submit1.status_code == 200
    assert submit1.json()["score_obtained"] == 1.5
    assert submit1.json()["percentage"] == 37.5

    # Duplicate submission blocked
    submit2 = client.post(f"/api/v1/assessments/attempts/{attempt_id}/submit", headers=auth_headers(stu_token))
    assert submit2.status_code == 409

    # Attempt #2: simulate server expiry auto-submission
    start2 = client.post(f"/api/v1/assessments/{assmt_id}/start", headers=auth_headers(stu_token))
    attempt2_id = start2.json()["attempt_id"]
    att_row = db_session.query(AssessmentAttempt).filter(AssessmentAttempt.id == attempt2_id).one()
    att_row.expires_at = datetime.now(timezone.utc) - timedelta(seconds=5)
    db_session.commit()

    expired_save = client.put(
        f"/api/v1/assessments/attempts/{attempt2_id}/answer",
        headers=auth_headers(stu_token),
        json={"question_id": qs[0].id, "selected_option_ids": [q0_right]},
    )
    assert expired_save.status_code == 409


def test_sql_sandbox_genuine_execution_and_docker_unavailable(
    client: TestClient, db_session: Session, seeded_basics: dict
):
    sql_prob = CodingProblem(
        title="Test SQL Select",
        slug="test-sql-select",
        problem_type="sql",
        topic_id=seeded_basics["topic"].id,
        difficulty="easy",
        problem_statement="Select names ordered alphabetically.",
        input_format="table",
        output_format="rows",
        constraints_text="read only",
        supported_languages=["sql"],
        starter_code={"sql": "SELECT name FROM users;"},
        reference_solution={"sql": "SELECT name FROM t ORDER BY name ASC;"},
        sql_setup_script="CREATE TABLE t (id INTEGER, name TEXT); INSERT INTO t VALUES (1, 'B'), (2, 'A');",
        sql_expected_query="SELECT name FROM t ORDER BY name ASC;",
        status="published",
    )
    db_session.add(sql_prob)
    db_session.flush()
    db_session.add(
        CodingTestCase(problem_id=sql_prob.id, input_data="db", expected_output="A\nB", is_sample=True)
    )
    db_session.commit()

    stu_token = _register_and_token(client, "sqlstu@example.com")

    ok = client.post(
        f"/api/v1/coding/problems/{sql_prob.id}/submit",
        headers=auth_headers(stu_token),
        json={"language": "sql", "source_code": "SELECT name FROM t ORDER BY name ASC;", "submission_mode": "automated"},
    )
    assert ok.status_code == 201
    assert ok.json()["verdict"] == "ACCEPTED"

    bad = client.post(
        f"/api/v1/coding/problems/{sql_prob.id}/submit",
        headers=auth_headers(stu_token),
        json={"language": "sql", "source_code": "DROP TABLE t;", "submission_mode": "automated"},
    )
    assert bad.status_code == 201
    assert bad.json()["verdict"] == "RUNTIME_ERROR"
