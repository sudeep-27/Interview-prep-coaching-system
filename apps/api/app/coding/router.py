"""Coding & SQL practice module with isolated SQLite SQL sandbox, optional Docker runner, and coach review fallback."""

import os
import re
import shutil
import sqlite3
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.coding.models import CodingProblem, CodingSubmission, CodingTestCase
from app.core.config import get_settings
from app.core.database import get_db
from app.core.dependencies import get_current_user, require_coach_or_admin, require_student
from app.core.exceptions import AppError, NotFoundError
from app.core.pagination import build_paginated
from app.notifications.service import create_notification, ensure_utc, record_activity_and_xp

from app.users.models import User

router = APIRouter(prefix="/coding", tags=["Coding & SQL"])

SQL_FORBIDDEN_PATTERN = re.compile(
    r"\b(DROP|ALTER|ATTACH|DETACH|PRAGMA|VACUUM|INSERT|UPDATE|DELETE|CREATE|REPLACE)\b",
    re.IGNORECASE,
)


class CodingSubmitRequest(BaseModel):
    language: str = Field(..., pattern="^(python|java|c|cpp|sql)$")
    source_code: str = Field(..., min_length=1, max_length=50000)
    submission_mode: str = Field(default="automated", pattern="^(automated|coach_review)$")


class CoachCodeReviewRequest(BaseModel):
    coach_feedback: str = Field(..., min_length=5, max_length=3000)
    verdict: str = Field(
        default="COACH_REVIEWED",
        pattern="^(ACCEPTED|WRONG_ANSWER|COACH_REVIEWED)$",
    )


def check_docker_available() -> tuple[bool, str]:
    """Check whether Docker CLI and daemon are available for isolated container execution."""
    settings = get_settings()
    if not settings.CODING_DOCKER_ENABLED:
        return False, "Docker code execution is disabled in configuration (CODING_DOCKER_ENABLED=false)."
    docker_bin = shutil.which("docker")
    if not docker_bin:
        return (
            False,
            "Docker is not installed on this machine. Automated execution for Python/Java/C/C++ is disabled; use 'Submit for Coach Review' instead.",
        )
    try:
        res = subprocess.run(
            [docker_bin, "info"],
            capture_output=True,
            text=True,
            timeout=3,
        )
        if res.returncode != 0:
            return (
                False,
                "Docker daemon is not running. Start Docker Desktop or use 'Submit for Coach Review'.",
            )
        return True, "Docker sandbox is available."
    except (subprocess.SubprocessError, OSError):
        return False, "Docker status check timed out or failed."


def _execute_sql_in_sandbox(setup_sql: str, expected_query: str, student_query: str) -> dict:
    """Execute SQL query against an isolated ephemeral in-memory SQLite database."""
    cleaned = student_query.strip().rstrip(";")
    if not cleaned:
        return {"verdict": "RUNTIME_ERROR", "stderr": "SQL query cannot be empty.", "passed": 0, "total": 1}
    if ";" in cleaned:
        return {
            "verdict": "RUNTIME_ERROR",
            "stderr": "Multiple SQL statements are not allowed. Submit a single SELECT query.",
            "passed": 0,
            "total": 1,
        }
    if SQL_FORBIDDEN_PATTERN.search(cleaned):
        return {
            "verdict": "RUNTIME_ERROR",
            "stderr": "Only read-only SELECT queries are allowed in the SQL practice sandbox.",
            "passed": 0,
            "total": 1,
        }
    if not re.match(r"^(SELECT|WITH)\b", cleaned, re.IGNORECASE):
        return {
            "verdict": "RUNTIME_ERROR",
            "stderr": "Query must begin with SELECT or WITH.",
            "passed": 0,
            "total": 1,
        }

    start = time.perf_counter()
    try:
        expected_conn = sqlite3.connect(":memory:")
        expected_conn.executescript(setup_sql)
        expected_cur = expected_conn.execute(expected_query)
        expected_cols = [d[0] for d in (expected_cur.description or [])]
        expected_rows = [tuple(r) for r in expected_cur.fetchmany(500)]
        expected_conn.close()

        student_conn = sqlite3.connect(":memory:")
        student_conn.executescript(setup_sql)
        student_cur = student_conn.execute(cleaned)
        student_cols = [d[0] for d in (student_cur.description or [])]
        student_rows = [tuple(r) for r in student_cur.fetchmany(500)]
        student_conn.close()
    except sqlite3.Error as exc:
        return {
            "verdict": "RUNTIME_ERROR",
            "stderr": str(exc),
            "passed": 0,
            "total": 1,
            "time_ms": int((time.perf_counter() - start) * 1000),
        }

    elapsed_ms = int((time.perf_counter() - start) * 1000)
    # Format preview safely
    preview_lines = [" | ".join(student_cols)] + [" | ".join(str(v) for v in row) for row in student_rows[:10]]
    stdout_preview = "\n".join(preview_lines)

    if student_rows == expected_rows and len(student_cols) == len(expected_cols):
        return {
            "verdict": "ACCEPTED",
            "stdout": stdout_preview,
            "stderr": "",
            "passed": 1,
            "total": 1,
            "time_ms": elapsed_ms,
        }
    expected_preview = "\n".join(
        [" | ".join(expected_cols)] + [" | ".join(str(v) for v in row) for row in expected_rows[:5]]
    )
    return {
        "verdict": "WRONG_ANSWER",
        "stdout": stdout_preview,
        "stderr": f"Result mismatch.\nExpected top rows:\n{expected_preview}",
        "passed": 0,
        "total": 1,
        "time_ms": elapsed_ms,
    }


def _execute_coding_in_docker(
    language: str,
    source_code: str,
    test_cases: list[CodingTestCase],
    time_limit_ms: int,
) -> dict:
    """Run untrusted code inside a locked-down ephemeral Docker container."""
    settings = get_settings()
    image_map = {
        "python": "python:3.12-alpine",
        "c": "gcc:13-bookworm",
        "cpp": "gcc:13-bookworm",
        "java": "eclipse-temurin:21-jdk-alpine",
    }
    image = image_map.get(language)
    if not image:
        return {"verdict": "EXECUTION_UNAVAILABLE", "stderr": f"Unsupported language '{language}'."}

    timeout_sec = max(2, min(settings.CODING_EXECUTION_TIMEOUT_SECONDS, int(time_limit_ms / 1000) + 2))
    with tempfile.TemporaryDirectory(prefix="ip_sandbox_") as tmpdir:
        work = Path(tmpdir)
        if language == "python":
            (work / "main.py").write_text(source_code, encoding="utf-8")
            compile_cmd = None
            run_cmd = ["python3", "/work/main.py"]
        elif language == "c":
            (work / "main.c").write_text(source_code, encoding="utf-8")
            compile_cmd = ["gcc", "-O2", "/work/main.c", "-o", "/tmp/a.out"]
            run_cmd = ["/tmp/a.out"]
        elif language == "cpp":
            (work / "main.cpp").write_text(source_code, encoding="utf-8")
            compile_cmd = ["g++", "-std=c++17", "-O2", "/work/main.cpp", "-o", "/tmp/a.out"]
            run_cmd = ["/tmp/a.out"]
        else:
            (work / "Main.java").write_text(source_code, encoding="utf-8")
            compile_cmd = ["javac", "-d", "/tmp", "/work/Main.java"]
            run_cmd = ["java", "-cp", "/tmp", "Main"]

        def _docker_run(cmd_args: list[str], stdin_data: str = "") -> subprocess.CompletedProcess[str]:
            base = [
                "docker",
                "run",
                "--rm",
                "-i",
                "--network",
                "none",
                "--memory",
                settings.CODING_MEMORY_LIMIT,
                "--cpus",
                "0.5",
                "--pids-limit",
                "64",
                "--read-only",
                "--tmpfs",
                "/tmp:rw,exec,nosuid,size=64m",
                "--user",
                "65534:65534",
                "-v",
                f"{os.fspath(work)}:/work:ro",
                image,
            ] + cmd_args
            return subprocess.run(
                base,
                input=stdin_data,
                capture_output=True,
                text=True,
                timeout=timeout_sec,
            )

        if compile_cmd:
            try:
                comp = _docker_run(compile_cmd)
                if comp.returncode != 0:
                    return {
                        "verdict": "COMPILATION_ERROR",
                        "stderr": (comp.stderr or comp.stdout)[:2000],
                        "passed": 0,
                        "total": len(test_cases),
                    }
            except subprocess.TimeoutExpired:
                return {
                    "verdict": "TIME_LIMIT_EXCEEDED",
                    "stderr": "Compilation timed out.",
                    "passed": 0,
                    "total": len(test_cases),
                }

        passed = 0
        start = time.perf_counter()
        last_stdout = ""
        for tc in test_cases:
            try:
                proc = _docker_run(run_cmd, tc.input_data)
            except subprocess.TimeoutExpired:
                return {
                    "verdict": "TIME_LIMIT_EXCEEDED",
                    "stderr": f"Time limit exceeded on test case {passed + 1}.",
                    "passed": passed,
                    "total": len(test_cases),
                }
            if proc.returncode != 0:
                return {
                    "verdict": "RUNTIME_ERROR",
                    "stderr": (proc.stderr or "Non-zero exit code")[:2000],
                    "passed": passed,
                    "total": len(test_cases),
                }
            actual = proc.stdout.strip()
            expected = tc.expected_output.strip()
            last_stdout = actual[:1000]
            if actual != expected:
                return {
                    "verdict": "WRONG_ANSWER",
                    "stdout": last_stdout,
                    "stderr": f"Output mismatch on test case {passed + 1}." if not tc.is_sample else f"Expected:\n{expected}\nGot:\n{actual}",
                    "passed": passed,
                    "total": len(test_cases),
                }
            passed += 1

        elapsed_ms = int((time.perf_counter() - start) * 1000)
        return {
            "verdict": "ACCEPTED",
            "stdout": last_stdout,
            "stderr": "",
            "passed": passed,
            "total": len(test_cases),
            "time_ms": elapsed_ms,
        }


@router.get("/capabilities")
def get_coding_capabilities(_current_user: User = Depends(get_current_user)):
    """Report real runtime availability of isolated Docker code execution and SQL sandbox."""
    docker_ok, docker_msg = check_docker_available()
    return {
        "docker_available": docker_ok,
        "docker_message": docker_msg,
        "sql_sandbox_available": True,
        "sql_sandbox_message": "Isolated disposable SQLite sandbox is ready for read-only SELECT exercises.",
        "supported_coding_languages": ["python", "java", "c", "cpp"],
    }


@router.get("/problems")
def list_coding_problems(
    problem_type: Optional[str] = Query(default=None, pattern="^(coding|sql)$"),
    difficulty: Optional[str] = Query(default=None, pattern="^(easy|medium|hard)$"),
    search: Optional[str] = Query(default=None, max_length=150),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List published coding and SQL practice problems with student solve status."""
    query = db.query(CodingProblem).filter(CodingProblem.status == "published")
    if problem_type:
        query = query.filter(CodingProblem.problem_type == problem_type)
    if difficulty:
        query = query.filter(CodingProblem.difficulty == difficulty)
    if search:
        query = query.filter(CodingProblem.title.ilike(f"%{search.strip()}%"))

    total = query.count()
    rows = query.order_by(CodingProblem.id.asc()).offset((page - 1) * page_size).limit(page_size).all()

    solved_ids = {
        s[0]
        for s in db.query(CodingSubmission.problem_id)
        .filter(
            CodingSubmission.student_id == current_user.id,
            CodingSubmission.verdict == "ACCEPTED",
        )
        .distinct()
        .all()
    }
    items = [
        {
            "id": p.id,
            "title": p.title,
            "slug": p.slug,
            "problem_type": p.problem_type,
            "difficulty": p.difficulty,
            "supported_languages": p.supported_languages,
            "time_limit_ms": p.time_limit_ms,
            "solved": p.id in solved_ids,
        }
        for p in rows
    ]
    return build_paginated(items, total, page, page_size)


@router.get("/problems/{problem_id}")
def get_coding_problem(
    problem_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get problem statement, sample test cases (never hidden test cases for students), and submission history."""
    p = (
        db.query(CodingProblem)
        .options(joinedload(CodingProblem.test_cases))
        .filter(CodingProblem.id == problem_id, CodingProblem.status == "published")
        .first()
    )
    if not p:
        raise NotFoundError("Coding or SQL problem not found")

    role_name = current_user.role.name if current_user.role else "student"
    is_staff = role_name in {"admin", "coach"}
    visible_cases = [tc for tc in p.test_cases if tc.is_sample or is_staff]

    submissions = (
        db.query(CodingSubmission)
        .filter(CodingSubmission.problem_id == p.id, CodingSubmission.student_id == current_user.id)
        .order_by(CodingSubmission.created_at.desc())
        .limit(20)
        .all()
    )

    return {
        "id": p.id,
        "title": p.title,
        "slug": p.slug,
        "problem_type": p.problem_type,
        "difficulty": p.difficulty,
        "problem_statement": p.problem_statement,
        "input_format": p.input_format,
        "output_format": p.output_format,
        "constraints_text": p.constraints_text,
        "supported_languages": p.supported_languages,
        "starter_code": p.starter_code,
        "sql_setup_script": p.sql_setup_script if p.problem_type == "sql" else None,
        "reference_solution": p.reference_solution if is_staff else None,
        "time_limit_ms": p.time_limit_ms,
        "memory_limit_mb": p.memory_limit_mb,
        "sample_test_cases": [
            {
                "id": tc.id,
                "input_data": tc.input_data,
                "expected_output": tc.expected_output,
                "explanation": tc.explanation,
                "is_sample": tc.is_sample,
            }
            for tc in visible_cases
        ],
        "submissions": [
            {
                "id": s.id,
                "language": s.language,
                "verdict": s.verdict,
                "passed_test_cases": s.passed_test_cases,
                "total_test_cases": s.total_test_cases,
                "execution_time_ms": s.execution_time_ms,
                "submission_mode": s.submission_mode,
                "stdout_preview": s.stdout_preview,
                "stderr_preview": s.stderr_preview,
                "coach_feedback": s.coach_feedback,
                "created_at": ensure_utc(s.created_at),
            }
            for s in submissions
        ],
    }


@router.post("/problems/{problem_id}/submit", status_code=status.HTTP_201_CREATED)
def submit_coding_solution(
    problem_id: int,
    payload: CodingSubmitRequest,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Submit a coding or SQL solution for genuine sandbox evaluation or manual coach review."""
    p = (
        db.query(CodingProblem)
        .options(joinedload(CodingProblem.test_cases))
        .filter(CodingProblem.id == problem_id, CodingProblem.status == "published")
        .first()
    )
    if not p:
        raise NotFoundError("Problem not found")
    if payload.language not in (p.supported_languages or []):
        raise AppError(f"Language '{payload.language}' is not supported for this problem")

    if payload.submission_mode == "coach_review":
        sub = CodingSubmission(
            problem_id=p.id,
            student_id=current_user.id,
            language=payload.language,
            source_code=payload.source_code,
            verdict="PENDING_COACH_REVIEW",
            passed_test_cases=0,
            total_test_cases=len(p.test_cases),
            submission_mode="coach_review",
        )
        db.add(sub)
        db.commit()
        db.refresh(sub)
        return {
            "submission_id": sub.id,
            "verdict": sub.verdict,
            "message": "Solution submitted for manual coach review.",
            "passed_test_cases": 0,
            "total_test_cases": sub.total_test_cases,
        }

    # Automated sandbox evaluation
    if p.problem_type == "sql":
        if not p.sql_setup_script or not p.sql_expected_query:
            raise AppError("SQL problem is missing sandbox setup configuration", status_code=500)
        res = _execute_sql_in_sandbox(p.sql_setup_script, p.sql_expected_query, payload.source_code)
    else:
        docker_ok, docker_msg = check_docker_available()
        if not docker_ok:
            raise AppError(docker_msg, status_code=503, code="execution_unavailable")
        res = _execute_coding_in_docker(
            payload.language, payload.source_code, p.test_cases, p.time_limit_ms
        )

    sub = CodingSubmission(
        problem_id=p.id,
        student_id=current_user.id,
        language=payload.language,
        source_code=payload.source_code,
        verdict=res["verdict"],
        passed_test_cases=res.get("passed", 0),
        total_test_cases=res.get("total", len(p.test_cases)),
        execution_time_ms=res.get("time_ms"),
        stdout_preview=res.get("stdout"),
        stderr_preview=res.get("stderr"),
        submission_mode="automated",
    )
    db.add(sub)
    db.flush()

    if sub.verdict == "ACCEPTED":
        record_activity_and_xp(
            db,
            current_user,
            activity_type="coding_solved",
            event_key=f"coding_solved:{p.id}",
            description=f"Solved {p.problem_type.upper()} problem: {p.title}",
            xp_points=30,
        )

    db.commit()
    db.refresh(sub)
    return {
        "submission_id": sub.id,
        "verdict": sub.verdict,
        "passed_test_cases": sub.passed_test_cases,
        "total_test_cases": sub.total_test_cases,
        "execution_time_ms": sub.execution_time_ms,
        "stdout_preview": sub.stdout_preview,
        "stderr_preview": sub.stderr_preview,
    }


@router.get("/submissions/pending-review")
def list_pending_coach_code_reviews(
    _staff: User = Depends(require_coach_or_admin),
    db: Session = Depends(get_db),
):
    """List coding submissions awaiting manual coach review."""
    subs = (
        db.query(CodingSubmission)
        .filter(CodingSubmission.verdict == "PENDING_COACH_REVIEW")
        .order_by(CodingSubmission.created_at.asc())
        .limit(50)
        .all()
    )
    prob_map = {
        p.id: p.title
        for p in db.query(CodingProblem)
        .filter(CodingProblem.id.in_([s.problem_id for s in subs] or [-1]))
        .all()
    }
    stu_map = {
        u.id: u.full_name
        for u in db.query(User)
        .filter(User.id.in_([s.student_id for s in subs] or [-1]))
        .all()
    }
    return {
        "items": [
            {
                "id": s.id,
                "problem_id": s.problem_id,
                "problem_title": prob_map.get(s.problem_id, "Problem"),
                "student_id": s.student_id,
                "student_name": stu_map.get(s.student_id, "Student"),
                "language": s.language,
                "source_code": s.source_code,
                "created_at": ensure_utc(s.created_at),
            }
            for s in subs
        ]
    }


@router.post("/submissions/{submission_id}/review")
def review_coding_submission(
    submission_id: int,
    payload: CoachCodeReviewRequest,
    coach_user: User = Depends(require_coach_or_admin),
    db: Session = Depends(get_db),
):
    """Allow a coach or admin to review a submitted coding/SQL solution."""
    sub = db.query(CodingSubmission).filter(CodingSubmission.id == submission_id).first()
    if not sub:
        raise NotFoundError("Submission not found")
    sub.verdict = payload.verdict
    sub.coach_feedback = payload.coach_feedback.strip()
    sub.coach_reviewer_id = coach_user.id
    sub.reviewed_at = datetime.now(timezone.utc)
    create_notification(
        db,
        sub.student_id,
        category="feedback",
        title="Code Submission Reviewed",
        message=f"{coach_user.full_name} reviewed your {sub.language} submission ({sub.verdict}).",
        action_url=f"/student/coding/{sub.problem_id}",
        dedupe_key=f"code_review:{sub.id}",
    )
    db.commit()
    return {"id": sub.id, "verdict": sub.verdict, "coach_feedback": sub.coach_feedback}
