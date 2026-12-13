# System Architecture & Flows — InterviewPrep

## Architectural Layers

```mermaid
flowchart TD
    UI["Presentation Layer (React 18 + TypeScript + Vite + Tailwind + Monaco + Recharts)"]
    API["API Layer (FastAPI /api/v1 Routers + Pydantic Validation + Rate Limiter)"]
    AUTH["Auth & RBAC Layer (Argon2id + JWT + Rotating Refresh Cookies + Double-Submit CSRF)"]
    BIZ["Business Logic Layer (Scoring Engine, Rule Recommender, Study Planner, Booking Locking, PDF/CSV Reports)"]
    DAL["Data Access Layer (SQLAlchemy 2.x ORM + Alembic Migrations)"]
    DB[("MySQL 8.x Localhost (interview_prep_db)")]
    SQL["Isolated SQLite Sandbox (SQL Exercises)"]
    DOC["Optional Docker Runner (--network none)"]

    UI --> API
    API --> AUTH
    AUTH --> BIZ
    BIZ --> DAL
    DAL --> DB
    BIZ --> SQL
    BIZ --> DOC
```

## Authentication Flow

```mermaid
sequenceDiagram
    participant C as React Client
    participant A as FastAPI /api/v1/auth
    participant DB as MySQL (refresh_sessions)

    C->>A: POST /auth/login (email, password)
    A->>A: Verify Argon2id hash & account status
    A->>DB: Insert RefreshSession (SHA-256 token_hash, family_id)
    A-->>C: Set HttpOnly access_token + refresh_token + readable csrf_token
    C->>A: Mutating API request + X-CSRF-Token header
    A->>A: Validate JWT & double-submit CSRF signature
    C->>A: POST /auth/refresh (on 401 expiry)
    A->>DB: Revoke old token, issue rotated token (revoke family if reused)
```

## Use Case Overview

```mermaid
flowchart LR
    S["Student"] --> S1["Practice Questions & Timed Assessments"]
    S --> S2["Coding & SQL Sandbox"]
    S --> S3["Self-Practice & Coach Mock Interviews"]
    S --> S4["Study Planner, Resumes & Analytics"]
    M["Coach"] --> M1["Configure Availability & Confirm Bookings"]
    M --> M2["Submit Weighted Evaluations & Resume Reviews"]
    M --> M3["Assign Preparation Tasks"]
    AD["Administrator"] --> AD1["Approve Coaches & Manage Users"]
    AD --> AD2["Curate Questions, Assessments, Companies & Roles"]
    AD --> AD3["Export Reports, Audit Logs & System Settings"]
```
