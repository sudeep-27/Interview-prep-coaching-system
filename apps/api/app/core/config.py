"""Core application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List
from urllib.parse import quote_plus

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Typed environment configuration for the InterviewPrep API."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    APP_NAME: str = "InterviewPrep"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"
    HOST: str = "127.0.0.1"
    PORT: int = 8000
    FRONTEND_URL: str = "http://localhost:5173"
    CORS_ORIGINS: List[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )

    # MySQL database settings
    DB_HOST: str = "127.0.0.1"
    DB_PORT: int = 3306
    DB_NAME: str = "interview_prep_db"
    DB_USER: str = "interview_prep_app"
    DB_PASSWORD: str = ""
    DATABASE_URL_OVERRIDE: str | None = None
    TEST_DATABASE_URL: str | None = None

    # Security and JWT
    JWT_SECRET_KEY: str = "dev-only-change-this-jwt-secret-key-before-production-32chars"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    CSRF_SECRET_KEY: str = "dev-only-change-this-csrf-secret-key-before-production-32chars"
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "lax"

    # File storage
    UPLOAD_DIR: str = "uploads"
    MAX_RESUME_SIZE_MB: int = 5

    # Local SMTP (optional Mailpit)
    SMTP_ENABLED: bool = False
    SMTP_HOST: str = "127.0.0.1"
    SMTP_PORT: int = 1025
    SMTP_FROM_EMAIL: str = "noreply@interviewprep.app"
    PASSWORD_RESET_EXPIRE_MINUTES: int = 30

    # Optional isolated Docker execution
    CODING_DOCKER_ENABLED: bool = True
    CODING_EXECUTION_TIMEOUT_SECONDS: int = 5
    CODING_MEMORY_LIMIT: str = "256m"

    # Initial admin creation via CLI only
    ADMIN_EMAIL: str | None = None
    ADMIN_PASSWORD: str | None = None
    ADMIN_FULL_NAME: str = "System Administrator"

    @computed_field
    @property
    def database_url(self) -> str:
        """Build the SQLAlchemy PyMySQL connection URL."""
        if self.DATABASE_URL_OVERRIDE:
            return self.DATABASE_URL_OVERRIDE
        user = quote_plus(self.DB_USER)
        password = quote_plus(self.DB_PASSWORD)
        return (
            f"mysql+pymysql://{user}:{password}@"
            f"{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}?charset=utf8mb4"
        )

    @computed_field
    @property
    def upload_root(self) -> Path:
        """Resolve the private local upload directory outside web root."""
        p = Path(self.UPLOAD_DIR)
        if not p.is_absolute():
            p = BASE_DIR / p
        return p.resolve()


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
