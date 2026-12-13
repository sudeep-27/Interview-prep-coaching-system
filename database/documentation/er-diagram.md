# Entity-Relationship Diagram — InterviewPrep

```mermaid
erDiagram
    ROLES ||--o{ USERS : assigns
    USERS ||--o| STUDENT_PROFILES : has
    USERS ||--o| COACH_PROFILES : has
    USERS ||--o| COACH_APPLICATIONS : submits
    USERS ||--o{ REFRESH_SESSIONS : holds
    USERS ||--o{ PASSWORD_RESET_TOKENS : requests

    CATEGORIES ||--o{ TOPICS : contains
    CATEGORIES ||--o{ QUESTIONS : classifies
    TOPICS ||--o{ QUESTIONS : groups
    QUESTIONS ||--o{ QUESTION_OPTIONS : has
    QUESTIONS ||--o{ QUESTION_TAGS : tagged_with
    USERS ||--o{ BOOKMARKS : saves
    QUESTIONS ||--o{ BOOKMARKS : bookmarked_in

    USERS ||--o{ PRACTICE_SESSIONS : runs
    PRACTICE_SESSIONS ||--o{ QUESTION_ATTEMPTS : includes
    USERS ||--o{ QUESTION_ATTEMPTS : submits
    QUESTIONS ||--o{ QUESTION_ATTEMPTS : answered_by

    ASSESSMENTS ||--o{ ASSESSMENT_QUESTIONS : contains
    ASSESSMENTS ||--o{ ASSESSMENT_ATTEMPTS : taken_in
    ASSESSMENT_ATTEMPTS ||--o{ ASSESSMENT_ANSWERS : saves
    ASSESSMENT_ATTEMPTS ||--o| ASSESSMENT_RESULTS : produces

    CODING_PROBLEMS ||--o{ CODING_TEST_CASES : defines
    CODING_PROBLEMS ||--o{ CODING_SUBMISSIONS : receives

    COMPANIES ||--o{ COMPANY_QUESTIONS : links
    JOB_ROLES ||--o{ JOB_ROLE_TOPICS : maps

    USERS ||--o{ COACH_AVAILABILITY : publishes
    USERS ||--o{ COACHING_BOOKINGS : books_or_hosts
    COACHING_BOOKINGS ||--o| COACH_REVIEWS : rated_with

    USERS ||--o{ MOCK_INTERVIEWS : conducts
    MOCK_INTERVIEWS ||--o{ MOCK_INTERVIEW_QUESTIONS : contains
    MOCK_INTERVIEW_QUESTIONS ||--o| MOCK_INTERVIEW_ANSWERS : answered_with
    MOCK_INTERVIEWS ||--o| INTERVIEW_EVALUATIONS : evaluated_by
    INTERVIEW_EVALUATIONS ||--o{ COACH_FEEDBACK : scores
    EVALUATION_CRITERIA ||--o{ COACH_FEEDBACK : weights

    STUDY_PLANS ||--o{ STUDY_TASKS : schedules
    ASSIGNMENTS ||--o{ ASSIGNMENT_SUBMISSIONS : receives
    RESUMES ||--o{ RESUME_REVIEWS : reviewed_in
    LEARNING_RESOURCES ||--o{ RESOURCE_PROGRESS : tracked_by
    ACHIEVEMENTS ||--o{ USER_ACHIEVEMENTS : unlocked_by
```
