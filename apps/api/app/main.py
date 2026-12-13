"""Main FastAPI application entrypoint for InterviewPrep."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.admin.router import router as admin_router
from app.analytics.router import router as analytics_router
from app.assessments.router import router as assessments_router
from app.auth.router import router as auth_router
from app.bookings.router import router as bookings_router
from app.coaches.router import router as coaches_router
from app.coding.router import router as coding_router
from app.companies.router import router as companies_router
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.exceptions import register_exception_handlers
from app.core.logging_config import configure_logging
from app.core.scheduler import start_scheduler, stop_scheduler
from app.evaluations.router import router as evaluations_router
from app.interviews.router import router as interviews_router
from app.job_roles.router import router as job_roles_router
from app.notifications.router import router as notifications_router
from app.practice.router import router as practice_router
from app.questions.router import router as questions_router
from app.recommendations.router import router as recommendations_router
from app.reports.router import router as reports_router
from app.resources.router import router as resources_router
from app.resumes.router import router as resumes_router
from app.students.router import router as students_router
from app.study_plans.router import router as study_plans_router
from app.users.router import router as users_router

settings = get_settings()
configure_logging(settings.DEBUG)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Application startup and shutdown lifecycle."""
    settings.upload_root.mkdir(parents=True, exist_ok=True)
    if settings.ENVIRONMENT != "test":
        start_scheduler()
    try:
        yield
    finally:
        stop_scheduler()


app = FastAPI(
    title="InterviewPrep Coaching System API",
    description="Deterministic interview preparation, assessment, coding sandbox, and human coaching platform.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-CSRF-Token"],
)

register_exception_handlers(app)

API_PREFIX = settings.API_V1_PREFIX
for module_router in (
    auth_router,
    users_router,
    students_router,
    coaches_router,
    questions_router,
    practice_router,
    assessments_router,
    coding_router,
    interviews_router,
    bookings_router,
    evaluations_router,
    recommendations_router,
    study_plans_router,
    companies_router,
    job_roles_router,
    resumes_router,
    resources_router,
    analytics_router,
    notifications_router,
    reports_router,
    admin_router,
):
    app.include_router(module_router, prefix=API_PREFIX)


@app.get("/health", tags=["Health"])
@app.get(f"{API_PREFIX}/health", tags=["Health"])
def health_check():
    """Check API and MySQL database connectivity."""
    db = SessionLocal()
    db_ok = False
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    finally:
        db.close()

    return {
        "status": "healthy" if db_ok else "degraded",
        "service": settings.APP_NAME,
        "database": "connected" if db_ok else "unreachable",
    }
