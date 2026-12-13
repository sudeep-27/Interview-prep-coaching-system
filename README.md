# InterviewPrep — Interview Prep Coaching System

A full-stack, deterministic interview preparation and human coaching platform built with **React + TypeScript + Tailwind CSS**, **FastAPI + SQLAlchemy 2.x + Alembic**, and **MySQL 8.x** — running 100% locally without AI, ML, or cloud dependencies.

## Features
- **3 Role-Based Portals**: Student/Job Seeker, Coach/Mentor, and Administrator with frontend & backend RBAC enforcement.
- **Security**: Argon2id password hashing, JWT access tokens + rotating opaque refresh tokens in HttpOnly cookies, double-submit CSRF protection, login rate limiting, audit logging, and magic-byte upload validation.
- **Comprehensive Prep Modules**: 316+ curated Technical/Aptitude/HR questions, interactive practice modes, server-timed assessment engine with negative marking, Monaco Coding & SQL workspace, self-practice & coach-led mock interviews, weighted evaluation rubrics, rule-based recommendations, study planner, company/job-role tracks, resume review workflow, analytics, achievements, notifications, and ReportLab PDF / CSV exports.

## Localhost URLs
- **Frontend**: http://localhost:5173
- **Backend API**: http://localhost:8000
- **Swagger / OpenAPI Docs**: http://localhost:8000/docs

## Windows PowerShell Quick Start
```powershell
cd C:\Users\HP\.gemini\antigravity\scratch\interview-prep-coaching-system

# 1. Install backend & frontend dependencies and create apps\api\.env
.\scripts\setup.ps1

# 2. Configure MySQL 8.0 database & user (run scripts\setup-mysql.sql as root, update apps\api\.env DB_PASSWORD & secrets)
# 3. Apply Alembic migrations
.\scripts\migrate.ps1

# 4. Seed validated question bank, coding/SQL exercises, companies, job roles, resources, assessments
.\scripts\seed.ps1 -IncludeDevAccounts

# 5. Create initial Administrator account (uses ADMIN_EMAIL/ADMIN_PASSWORD env vars or prompts)
.\scripts\create-admin.ps1

# 6. Start Backend & Frontend (in separate PowerShell windows)
.\scripts\start-api.ps1
.\scripts\start-web.ps1

# 7. Run Automated Tests
.\scripts\test.ps1
```

## Documentation
- [Architecture & Auth Flow](docs/architecture.md)
- [RBAC Permission Matrix](docs/rbac-matrix.md)
- [API Reference](docs/api.md)
- [ER Diagram](database/documentation/er-diagram.md)
- [Schema Summary](database/documentation/schema.md)
- [User Manuals & Known Limitations](docs/user-manuals.md)
