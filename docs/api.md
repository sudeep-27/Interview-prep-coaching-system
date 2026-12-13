# REST API Overview (`/api/v1`)

Interactive OpenAPI/Swagger documentation is served automatically at `http://localhost:8000/docs`.

## Endpoint Groups
- `GET /health`, `GET /api/v1/health`: API and MySQL health checks.
- `/api/v1/auth/*`: `register`, `coach-apply`, `login`, `refresh`, `logout`, `me`, `csrf`, `change-password`, `forgot-password`, `reset-password`, `sessions`.
- `/api/v1/users/me/settings`, `/api/v1/users/me/deactivate`: Account preferences & deactivation.
- `/api/v1/students/profile`: Student target job role, target company, interview date, study minutes.
- `/api/v1/coaches/*`: Public directory for authenticated users, coach profile & assigned students.
- `/api/v1/questions/*`: Categories, paginated question search/filter, bookmarks, reports, admin CSV/JSON import.
- `/api/v1/practice/*`: Session creation, attempt submission, history, revision queue.
- `/api/v1/assessments/*`: Catalogue, server-timed start/resume, answer auto-save, atomic submit, result review.
- `/api/v1/coding/*`: Capabilities check, coding/SQL problem list & detail, sandbox submission, coach code review.
- `/api/v1/bookings/*`: Coach availability slots, concurrency-safe bookings, lifecycle transitions, post-session reviews.
- `/api/v1/interviews/*`: Self-practice & coach-led mock interviews, answer saving, completion.
- `/api/v1/evaluations/*`: Configurable weighted rubric criteria, structured evaluation submission & retrieval.
- `/api/v1/recommendations`: Transparent deterministic rule-based recommendations.
- `/api/v1/planner/*`: Preparation goals, rule-based study plan generator, task completion/rescheduling, coach assignments.
- `/api/v1/companies/*`, `/api/v1/job-roles/*`: Company prep profiles and job-role tracks with coverage calculation.
- `/api/v1/resumes/*`: Secure PDF/DOCX upload, checklist updates, authorized download, coach review requests.
- `/api/v1/resources/*`: Searchable resource library, markdown & PDF access, bookmarks & completion.
- `/api/v1/analytics/student/*`: Dashboard KPIs, readiness indicator breakdown, filtered analytics.
- `/api/v1/notifications/*`: Persistent notification inbox, read status, achievements & opt-in leaderboard.
- `/api/v1/reports/*`: ReportLab PDF exports (student progress, assessment attempt, interview evaluation) and CSV exports.
- `/api/v1/admin/*`: System dashboard, user status, coach approvals, categories/topics, report moderation, settings, audit logs.
