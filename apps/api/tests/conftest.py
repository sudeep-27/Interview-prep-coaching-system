"""Pytest fixtures for InterviewPrep API integration tests."""

import os
import tempfile
from pathlib import Path
from typing import Generator

os.environ["ENVIRONMENT"] = "test"
os.environ["CODING_DOCKER_ENABLED"] = "false"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.auth.service import ensure_default_roles
from app.core.config import get_settings
from app.core.database import Base, get_db
from app.core.rate_limit import rate_limiter
from app.core.security import hash_password
import app.core.models_registry  # noqa: F401
from app.interviews.models import EvaluationCriterion
from app.main import app
from app.questions.models import Category, Question, QuestionOption, Topic
from app.users.models import User


def _build_test_engine():
    test_url = os.getenv("TEST_DATABASE_URL") or get_settings().TEST_DATABASE_URL
    if test_url and test_url.startswith("mysql"):
        return create_engine(test_url, pool_pre_ping=True, future=True)
    db_file = Path(tempfile.gettempdir()) / "interview_prep_pytest.sqlite3"
    if db_file.exists():
        db_file.unlink()
    return create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
        future=True,
    )


TEST_ENGINE = _build_test_engine()
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=TEST_ENGINE, class_=Session)


@pytest.fixture(scope="session", autouse=True)
def setup_test_database():
    Base.metadata.drop_all(bind=TEST_ENGINE)
    Base.metadata.create_all(bind=TEST_ENGINE)
    yield
    Base.metadata.drop_all(bind=TEST_ENGINE)


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    rate_limiter.reset()
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db_session: Session, tmp_path: Path) -> Generator[TestClient, None, None]:
    settings = get_settings()
    settings.UPLOAD_DIR = str(tmp_path / "uploads")

    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()


@pytest.fixture()
def seeded_basics(db_session: Session) -> dict:
    """Create baseline roles, admin user, category/topic, and evaluation criteria if absent."""
    roles = ensure_default_roles(db_session)
    admin = db_session.query(User).filter(User.email == "admin.test@interviewprep.app").first()
    if not admin:
        admin = User(
            email="admin.test@interviewprep.app",
            password_hash=hash_password("AdminTest@123"),
            full_name="Test Admin",
            role_id=roles["admin"].id,
            status="active",
        )
        db_session.add(admin)
        db_session.flush()

    cat = db_session.query(Category).filter(Category.slug == "tech-test").first()
    if not cat:
        cat = Category(name="Tech Test", slug="tech-test", domain_type="technical", display_order=1)
        db_session.add(cat)
        db_session.flush()

    topic = db_session.query(Topic).filter(Topic.slug == "dsa-test").first()
    if not topic:
        topic = Topic(category_id=cat.id, name="DSA Test", slug="dsa-test")
        db_session.add(topic)
        db_session.flush()

    if db_session.query(EvaluationCriterion).count() == 0:
        db_session.add_all(
            [
                EvaluationCriterion(
                    name="Technical Knowledge",
                    slug="tech-knowledge",
                    description="Accuracy",
                    weight_percentage=50.0,
                    max_score=10,
                    display_order=1,
                ),
                EvaluationCriterion(
                    name="Communication",
                    slug="communication",
                    description="Clarity",
                    weight_percentage=50.0,
                    max_score=10,
                    display_order=2,
                ),
            ]
        )
        db_session.flush()

    questions = db_session.query(Question).filter(Question.topic_id == topic.id).all()
    if len(questions) < 3:
        for idx in range(3):
            q = Question(
                title=f"Test Question {idx + 1}",
                description=f"What is 2 + {idx}?",
                category_id=cat.id,
                topic_id=topic.id,
                question_type="mcq",
                difficulty="easy",
                explanation=f"Answer is {2 + idx}.",
                max_marks=2.0,
                status="published",
            )
            db_session.add(q)
            db_session.flush()
            db_session.add_all(
                [
                    QuestionOption(question_id=q.id, option_key="A", option_text=str(2 + idx), is_correct=True, option_order=0),
                    QuestionOption(question_id=q.id, option_key="B", option_text=str(99 + idx), is_correct=False, option_order=1),
                ]
            )
        db_session.flush()
        questions = db_session.query(Question).filter(Question.topic_id == topic.id).all()

    db_session.commit()
    return {"roles": roles, "admin": admin, "category": cat, "topic": topic, "questions": questions}


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
