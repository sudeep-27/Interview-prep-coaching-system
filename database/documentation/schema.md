# Relational Database Schema Summary (`interview_prep_db`)

All tables use MySQL 8.x InnoDB with `utf8mb4_unicode_ci`, surrogate integer primary keys, foreign key constraints, composite indexes, and `created_at` / `updated_at` UTC timestamps managed via Alembic migrations.

## Core Identity & Access Tables
- `roles`: System roles (`student`, `coach`, `admin`) and permission arrays.
- `users`: Core user records, Argon2id `password_hash`, `status` (`active`, `pending_approval`, `suspended`, `deactivated`), `timezone`, `xp_points`, `current_streak`, `longest_streak`, `leaderboard_opt_in`.
- `student_profiles`: Academic info, `target_job_role_id`, `target_company_id`, `target_interview_date`, `daily_study_minutes`, skills.
- `coach_profiles`: Designation, organization, years of experience, expertise, qualifications, booking availability flag, `average_rating`, `completed_sessions_count`.
- `coach_applications`: Pending/approved/rejected coach onboarding applications.
- `refresh_sessions`: Hashed rotating refresh tokens with `family_id` reuse detection and revocation timestamps.
- `password_reset_tokens`: Single-use SHA-256 hashed expiring password reset tokens.

## Question Bank, Practice & Assessment Tables
- `categories`, `topics`, `questions`, `question_options`, `question_tags`, `bookmarks`, `question_reports`
- `practice_sessions`, `question_attempts`
- `assessments`, `assessment_questions`, `assessment_attempts`, `assessment_answers`, `assessment_results`
- `coding_problems`, `coding_test_cases`, `coding_submissions`

## Coaching, Interviews, Planning & Resources Tables
- `companies`, `job_roles`, `company_questions`, `job_role_topics`
- `coach_availability`, `coaching_bookings`, `coach_reviews`
- `mock_interviews`, `mock_interview_questions`, `mock_interview_answers`, `evaluation_criteria`, `interview_evaluations`, `coach_feedback`
- `preparation_goals`, `study_plans`, `study_tasks`, `assignments`, `assignment_submissions`
- `resumes`, `resume_reviews`
- `learning_resources`, `resource_progress`
- `notifications`, `achievements`, `user_achievements`, `activity_logs`
- `audit_logs`, `system_settings`
