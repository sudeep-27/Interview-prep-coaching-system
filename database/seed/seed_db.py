"""Idempotent database seed command for InterviewPrep."""

import argparse
from datetime import datetime, timedelta, timezone
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
API_DIR = REPO_ROOT / "apps" / "api"
for p in (str(REPO_ROOT), str(API_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.admin.models import SystemSetting  # noqa: E402
from app.assessments.models import Assessment, AssessmentQuestion  # noqa: E402
from app.auth.service import ensure_default_roles  # noqa: E402
from app.bookings.models import CoachAvailability  # noqa: E402
from app.coding.models import CodingProblem, CodingTestCase  # noqa: E402
from app.companies.models import Company, CompanyQuestion, JobRole, JobRoleTopic  # noqa: E402
from app.core.database import SessionLocal  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.interviews.models import EvaluationCriterion  # noqa: E402
from app.notifications.models import Achievement  # noqa: E402
from app.questions.models import Category, Question, QuestionOption, Topic  # noqa: E402
from app.resources.models import LearningResource  # noqa: E402
from app.users.models import CoachProfile, StudentProfile, User  # noqa: E402

from database.seed.content_aptitude import APTITUDE_QUESTIONS  # noqa: E402
from database.seed.content_coding_sql import CODING_PROBLEMS, SQL_EXERCISES  # noqa: E402
from database.seed.content_hr import HR_QUESTIONS  # noqa: E402
from database.seed.content_profiles_resources import (  # noqa: E402
    ACHIEVEMENTS,
    ASSESSMENT_DEFINITIONS,
    COMPANIES,
    EVALUATION_CRITERIA,
    JOB_ROLES,
    LEARNING_RESOURCES,
)
from database.seed.content_technical import TECHNICAL_QUESTIONS  # noqa: E402

CATEGORY_TOPICS = [
    (
        "Technical Preparation",
        "technical-preparation",
        "technical",
        1,
        [
            ("C programming", "c-programming"),
            ("C++", "cpp"),
            ("Java", "java"),
            ("Python", "python"),
            ("Data Structures and Algorithms", "data-structures-and-algorithms"),
            ("Object-Oriented Programming", "object-oriented-programming"),
            ("Database Management Systems", "database-management-systems"),
            ("SQL", "sql"),
            ("Operating Systems", "operating-systems"),
            ("Computer Networks", "computer-networks"),
            ("Software Engineering", "software-engineering"),
            ("Web Development", "web-development"),
            ("Computer Science fundamentals", "computer-science-fundamentals"),
            ("Git and version control", "git-and-version-control"),
            ("Cloud computing fundamentals", "cloud-computing-fundamentals"),
            ("System design fundamentals", "system-design-fundamentals"),
        ],
    ),
    (
        "Aptitude Preparation",
        "aptitude-preparation",
        "aptitude",
        2,
        [
            ("Quantitative aptitude", "quantitative-aptitude"),
            ("Logical reasoning", "logical-reasoning"),
            ("Verbal ability", "verbal-ability"),
            ("Data interpretation", "data-interpretation"),
            ("Time and work", "time-and-work"),
            ("Time, speed and distance", "time-speed-and-distance"),
            ("Percentages", "percentages"),
            ("Profit and loss", "profit-and-loss"),
            ("Probability", "probability"),
            ("Permutations and combinations", "permutations-and-combinations"),
            ("Number systems", "number-systems"),
            ("Number series", "number-series"),
            ("Puzzles", "puzzles"),
        ],
    ),
    (
        "HR and Behavioural Preparation",
        "hr-and-behavioural-preparation",
        "hr",
        3,
        [
            ("Self-introduction", "self-introduction"),
            ("Strengths and weaknesses", "strengths-and-weaknesses"),
            ("Career objectives", "career-objectives"),
            ("Leadership", "leadership"),
            ("Teamwork", "teamwork"),
            ("Conflict resolution", "conflict-resolution"),
            ("Problem-solving", "problem-solving"),
            ("Situational questions", "situational-questions"),
            ("Project-related questions", "project-related-questions"),
            ("Salary expectations", "salary-expectations"),
            ("Workplace ethics", "workplace-ethics"),
            ("STAR method questions", "star-method-questions"),
        ],
    ),
]


def seed_database(include_dev_accounts: bool = False) -> dict[str, int]:
    db = SessionLocal()
    stats = {
        "questions": 0,
        "coding_problems": 0,
        "sql_exercises": 0,
        "assessments": 0,
        "companies": 0,
        "job_roles": 0,
        "resources": 0,
    }
    try:
        roles = ensure_default_roles(db)

        # 1. Categories & Topics
        cat_map: dict[str, Category] = {}
        topic_map: dict[str, Topic] = {}
        for cname, cslug, dtype, order, tlist in CATEGORY_TOPICS:
            cat = db.query(Category).filter(Category.slug == cslug).first()
            if not cat:
                cat = Category(name=cname, slug=cslug, domain_type=dtype, display_order=order)
                db.add(cat)
                db.flush()
            cat_map[cslug] = cat
            for tname, tslug in tlist:
                topic = (
                    db.query(Topic)
                    .filter(Topic.category_id == cat.id, Topic.slug == tslug)
                    .first()
                )
                if not topic:
                    topic = Topic(category_id=cat.id, name=tname, slug=tslug)
                    db.add(topic)
                    db.flush()
                topic_map[tslug] = topic

        # 2. Questions (160 Technical + 104 Aptitude + 52 HR = 316)
        all_questions = TECHNICAL_QUESTIONS + APTITUDE_QUESTIONS + HR_QUESTIONS
        existing_titles = {row[0] for row in db.query(Question.title).all()}
        for item in all_questions:
            if item["title"] in existing_titles:
                continue
            cat = cat_map[item["category_slug"]]
            top = topic_map[item["topic_slug"]]
            q = Question(
                title=item["title"],
                description=item["description"],
                category_id=cat.id,
                topic_id=top.id,
                question_type=item["question_type"],
                difficulty=item["difficulty"],
                explanation=item["explanation"],
                reference_solution=item.get("reference_solution"),
                job_role_tags=item.get("job_role_tags", []),
                status="published",
                is_seed_data=True,
            )
            db.add(q)
            db.flush()
            for opt in item.get("options", []):
                db.add(QuestionOption(question_id=q.id, **opt))
            existing_titles.add(item["title"])
            stats["questions"] += 1

        # 3. Coding (30) & SQL (20)
        for prob in CODING_PROBLEMS + SQL_EXERCISES:
            if db.query(CodingProblem).filter(CodingProblem.slug == prob["slug"]).first():
                continue
            top = topic_map.get(prob["topic_slug"])
            cp = CodingProblem(
                title=prob["title"],
                slug=prob["slug"],
                problem_type=prob["problem_type"],
                topic_id=top.id if top else None,
                difficulty=prob["difficulty"],
                problem_statement=prob["problem_statement"],
                input_format=prob["input_format"],
                output_format=prob["output_format"],
                constraints_text=prob["constraints_text"],
                supported_languages=prob["supported_languages"],
                starter_code=prob["starter_code"],
                reference_solution=prob["reference_solution"],
                sql_setup_script=prob.get("sql_setup_script"),
                sql_expected_query=prob.get("sql_expected_query"),
                status="published",
                is_seed_data=True,
            )
            db.add(cp)
            db.flush()
            for tc in prob["test_cases"]:
                db.add(CodingTestCase(problem_id=cp.id, **tc))
            if prob["problem_type"] == "sql":
                stats["sql_exercises"] += 1
            else:
                stats["coding_problems"] += 1

        # 4. Companies (11)
        company_map: dict[str, Company] = {}
        for comp in COMPANIES:
            existing_c = db.query(Company).filter(Company.slug == comp["slug"]).first()
            if not existing_c:
                existing_c = Company(
                    name=comp["name"],
                    slug=comp["slug"],
                    industry=comp["industry"],
                    overview=comp["overview"],
                    available_roles=comp["available_roles"],
                    recruitment_stages=comp["recruitment_stages"],
                    technical_topics=comp["technical_topics"],
                    aptitude_topics=comp["aptitude_topics"],
                    hr_focus_areas=comp["hr_focus_areas"],
                    preparation_checklist=comp["preparation_checklist"],
                    reference_links=[],
                    pattern_verified_at=datetime.now(timezone.utc),
                    is_seed_data=True,
                )
                db.add(existing_c)
                db.flush()
                stats["companies"] += 1
            company_map[comp["slug"]] = existing_c

        # Link relevant questions to companies
        all_db_qs = db.query(Question).all()
        for c_slug, c_obj in company_map.items():
            if db.query(CompanyQuestion).filter(CompanyQuestion.company_id == c_obj.id).count() == 0:
                for q in all_db_qs[:15]:
                    db.add(CompanyQuestion(company_id=c_obj.id, question_id=q.id))

        # 5. Job Roles (11)
        for jr in JOB_ROLES:
            if db.query(JobRole).filter(JobRole.slug == jr["slug"]).first():
                continue
            role_obj = JobRole(
                title=jr["title"],
                slug=jr["slug"],
                overview=jr["overview"],
                required_skills=jr["required_skills"],
                recommended_subjects=jr["recommended_subjects"],
                preparation_milestones=jr["milestones"],
                is_seed_data=True,
            )
            db.add(role_obj)
            db.flush()
            for idx, tslug in enumerate(jr["topic_slugs"]):
                t_obj = topic_map.get(tslug)
                if t_obj:
                    db.add(
                        JobRoleTopic(
                            job_role_id=role_obj.id,
                            topic_id=t_obj.id,
                            priority_weight=max(1, len(jr["topic_slugs"]) - idx),
                        )
                    )
            stats["job_roles"] += 1

        # 6. Learning Resources (32)
        for idx, (title, rtype, tslug, diff, mins, summary, md) in enumerate(LEARNING_RESOURCES):
            slug = f"resource-{idx + 1}-{tslug}"
            if db.query(LearningResource).filter(LearningResource.slug == slug).first():
                continue
            top = topic_map.get(tslug)
            db.add(
                LearningResource(
                    title=title,
                    slug=slug,
                    resource_type=rtype,
                    category_id=top.category_id if top else None,
                    topic_id=top.id if top else None,
                    difficulty=diff,
                    summary=summary,
                    content_markdown=md,
                    tags=[tslug, rtype],
                    estimated_read_minutes=mins,
                    status="published",
                    is_seed_data=True,
                )
            )
            stats["resources"] += 1

        # 7. Evaluation Criteria (8)
        for order, (name, slug, desc, weight, max_sc) in enumerate(EVALUATION_CRITERIA):
            if not db.query(EvaluationCriterion).filter(EvaluationCriterion.slug == slug).first():
                db.add(
                    EvaluationCriterion(
                        name=name,
                        slug=slug,
                        description=desc,
                        weight_percentage=weight,
                        max_score=max_sc,
                        display_order=order + 1,
                    )
                )

        # 8. Achievements (10)
        for code, name, desc, icon, xp, ctype, thresh in ACHIEVEMENTS:
            if not db.query(Achievement).filter(Achievement.code == code).first():
                db.add(
                    Achievement(
                        code=code,
                        name=name,
                        description=desc,
                        badge_icon=icon,
                        xp_reward=xp,
                        criteria_type=ctype,
                        threshold=thresh,
                    )
                )

        # 9. System Settings
        default_settings = {
            "recommendation_rules": (
                {
                    "low_accuracy_threshold": 50.0,
                    "medium_accuracy_threshold": 75.0,
                    "min_attempts_for_advancement": 5,
                    "repeated_wrong_threshold": 2,
                    "upcoming_interview_days": 14,
                },
                "Rule-based recommendation accuracy and sprint thresholds",
            ),
            "readiness_weights": (
                {
                    "technical_assessments": 35.0,
                    "aptitude": 20.0,
                    "coding": 20.0,
                    "coach_mock_interviews": 15.0,
                    "study_goals": 10.0,
                },
                "Weighted readiness score component percentages",
            ),
        }
        for key, (val, desc) in default_settings.items():
            if not db.query(SystemSetting).filter(SystemSetting.setting_key == key).first():
                db.add(SystemSetting(setting_key=key, setting_value=val, description=desc))

        # 10. Assessment Templates (15)
        for idx, (title, atype, diff, dur, neg, tslugs, qcount) in enumerate(ASSESSMENT_DEFINITIONS):
            slug = f"assessment-{idx + 1}-{atype}"
            if db.query(Assessment).filter(Assessment.slug == slug).first():
                continue
            target_topic_ids = [topic_map[s].id for s in tslugs if s in topic_map]
            qs = (
                db.query(Question)
                .filter(
                    Question.topic_id.in_(target_topic_ids or [-1]),
                    Question.question_type.in_(["mcq", "msq", "true_false"]),
                    Question.status == "published",
                )
                .limit(qcount)
                .all()
            )
            if not qs:
                continue
            total_marks = float(len(qs))
            assmt = Assessment(
                title=title,
                slug=slug,
                description=f"Curated {atype.replace('_', ' ')} assessment covering {', '.join(tslugs)}.",
                assessment_type=atype,
                difficulty=diff,
                duration_minutes=dur,
                total_marks=total_marks,
                passing_marks=round(total_marks * 0.5, 2),
                negative_marking_ratio=neg,
                max_attempts=5,
                shuffle_questions=True,
                release_answers_after_submit=True,
                status="published",
                is_seed_data=True,
            )
            db.add(assmt)
            db.flush()
            for q_idx, q_obj in enumerate(qs):
                db.add(
                    AssessmentQuestion(
                        assessment_id=assmt.id,
                        question_id=q_obj.id,
                        question_order=q_idx + 1,
                        marks=1.0,
                    )
                )
            stats["assessments"] += 1

        # 11. Optional development-only demo accounts
        if include_dev_accounts:
            stu_email = "student.demo@interviewprep.app"
            if not db.query(User).filter(User.email == stu_email).first():
                stu = User(
                    email=stu_email,
                    password_hash=hash_password("StudentDemo@123"),
                    full_name="Aarav Demo Student",
                    role_id=roles["student"].id,
                    status="active",
                    is_seed_data=True,
                )
                db.add(stu)
                db.flush()
                db.add(
                    StudentProfile(
                        user_id=stu.id,
                        college_name="National Institute of Engineering",
                        degree="B.Tech CSE",
                        graduation_year=2027,
                        daily_study_minutes=90,
                        skills=["Python", "SQL", "DSA"],
                    )
                )

            coach_email = "coach.demo@interviewprep.app"
            coach = db.query(User).filter(User.email == coach_email).first()
            if not coach:
                coach = User(
                    email=coach_email,
                    password_hash=hash_password("CoachDemo@123"),
                    full_name="Priya Mentor Coach",
                    role_id=roles["coach"].id,
                    status="active",
                    is_seed_data=True,
                )
                db.add(coach)
                db.flush()
                db.add(
                    CoachProfile(
                        user_id=coach.id,
                        designation="Senior Engineering Mentor",
                        organization="TechPrep Advisory",
                        years_of_experience=8,
                        expertise_areas=["Data Structures", "System Design", "SQL", "Mock Interviews"],
                        qualifications="M.Tech CS, Ex-Staff Engineer",
                        biography="Conducts structured technical and behavioural mock interviews for campus placements.",
                        meeting_link_default="https://meet.example.local/priya-room",
                        is_accepting_bookings=True,
                    )
                )
                now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
                for day_offset in (1, 2, 3):
                    slot_start = now + timedelta(days=day_offset, hours=4)
                    db.add(
                        CoachAvailability(
                            coach_id=coach.id,
                            start_time=slot_start,
                            end_time=slot_start + timedelta(hours=1),
                            notes="1-on-1 Mock Interview / Resume Review",
                        )
                    )

        db.commit()
        return stats
    finally:
        db.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Idempotent seed runner for InterviewPrep")
    parser.add_argument(
        "--include-dev-accounts",
        action="store_true",
        help="Also create optional development-only sample student and coach accounts",
    )
    args = parser.parse_args()
    result = seed_database(include_dev_accounts=args.include_dev_accounts)
    print("Seed completed:", result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
