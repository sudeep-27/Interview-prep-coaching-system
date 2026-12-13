"""Central registry importing all SQLAlchemy ORM models for mapper configuration and Alembic."""

from app.admin.models import AuditLog, SystemSetting
from app.assessments.models import (
    Assessment,
    AssessmentAnswer,
    AssessmentAttempt,
    AssessmentQuestion,
    AssessmentResult,
)
from app.bookings.models import CoachAvailability, CoachingBooking, CoachReview
from app.coding.models import CodingProblem, CodingSubmission, CodingTestCase
from app.companies.models import Company, CompanyQuestion, JobRole, JobRoleTopic
from app.interviews.models import (
    CoachFeedback,
    EvaluationCriterion,
    InterviewEvaluation,
    MockInterview,
    MockInterviewAnswer,
    MockInterviewQuestion,
)
from app.notifications.models import Achievement, ActivityLog, Notification, UserAchievement
from app.questions.models import (
    Bookmark,
    Category,
    PracticeSession,
    Question,
    QuestionAttempt,
    QuestionOption,
    QuestionReport,
    QuestionTag,
    Topic,
)
from app.resources.models import LearningResource, ResourceProgress
from app.resumes.models import Resume, ResumeReview
from app.study_plans.models import (
    Assignment,
    AssignmentSubmission,
    PreparationGoal,
    StudyPlan,
    StudyTask,
)
from app.users.models import (
    CoachApplication,
    CoachProfile,
    PasswordResetToken,
    RefreshSession,
    Role,
    StudentProfile,
    User,
)

__all__ = [
    "Role",
    "User",
    "StudentProfile",
    "CoachProfile",
    "CoachApplication",
    "RefreshSession",
    "PasswordResetToken",
    "Company",
    "JobRole",
    "CompanyQuestion",
    "JobRoleTopic",
    "Category",
    "Topic",
    "Question",
    "QuestionOption",
    "QuestionTag",
    "Bookmark",
    "PracticeSession",
    "QuestionAttempt",
    "QuestionReport",
    "Assessment",
    "AssessmentQuestion",
    "AssessmentAttempt",
    "AssessmentAnswer",
    "AssessmentResult",
    "CodingProblem",
    "CodingTestCase",
    "CodingSubmission",
    "CoachAvailability",
    "CoachingBooking",
    "CoachReview",
    "MockInterview",
    "MockInterviewQuestion",
    "MockInterviewAnswer",
    "EvaluationCriterion",
    "InterviewEvaluation",
    "CoachFeedback",
    "PreparationGoal",
    "StudyPlan",
    "StudyTask",
    "Assignment",
    "AssignmentSubmission",
    "Resume",
    "ResumeReview",
    "LearningResource",
    "ResourceProgress",
    "Notification",
    "Achievement",
    "UserAchievement",
    "ActivityLog",
    "AuditLog",
    "SystemSetting",
]
