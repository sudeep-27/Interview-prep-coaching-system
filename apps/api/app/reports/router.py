"""Backend PDF (ReportLab) and CSV report generation with strict role/ownership authorization."""

import csv
import io
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session, joinedload

from app.assessments.models import Assessment, AssessmentAttempt, AssessmentResult
from app.bookings.models import CoachingBooking
from app.core.database import get_db
from app.core.dependencies import get_current_user, require_admin, require_student
from app.core.exceptions import ForbiddenError, NotFoundError
from app.interviews.models import CoachFeedback, InterviewEvaluation
from app.notifications.service import ensure_utc
from app.questions.models import Category, Question, QuestionAttempt, Topic
from app.study_plans.models import StudyPlan
from app.users.models import Role, User

router = APIRouter(prefix="/reports", tags=["Reports & Exports"])


def _build_pdf_bytes(title: str, subtitle: str, sections: list[tuple[str, list[list[str]]]]) -> bytes:
    """Generate a clean formatted PDF report using ReportLab."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, topMargin=40, bottomMargin=40)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(title, styles["Title"]),
        Paragraph(subtitle, styles["Normal"]),
        Spacer(1, 16),
    ]
    for sec_title, rows in sections:
        elements.append(Paragraph(sec_title, styles["Heading2"]))
        elements.append(Spacer(1, 6))
        if rows:
            table = Table(rows, repeatRows=1)
            table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, -1), 9),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 6),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                        ("TOPPADDING", (0, 0), (-1, -1), 5),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ]
                )
            )
            elements.append(table)
        elements.append(Spacer(1, 14))

    doc.build(elements)
    return buffer.getvalue()


def _csv_response(filename: str, headers: list[str], rows: list[list]) -> Response:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    writer.writerows(rows)
    return Response(
        content=buf.getvalue().encode("utf-8-sig"),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/student/progress.pdf")
def export_student_progress_pdf(
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Download student preparation progress summary as PDF."""
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    attempts_count = db.query(QuestionAttempt).filter(QuestionAttempt.student_id == current_user.id).count()
    correct_count = (
        db.query(QuestionAttempt)
        .filter(QuestionAttempt.student_id == current_user.id, QuestionAttempt.is_correct.is_(True))
        .count()
    )
    results = (
        db.query(AssessmentResult, Assessment.title)
        .join(Assessment, AssessmentResult.assessment_id == Assessment.id)
        .filter(AssessmentResult.student_id == current_user.id)
        .order_by(AssessmentResult.created_at.desc())
        .all()
    )
    evals = (
        db.query(InterviewEvaluation)
        .filter(InterviewEvaluation.student_id == current_user.id)
        .order_by(InterviewEvaluation.created_at.desc())
        .all()
    )

    summary_rows = [
        ["Metric", "Value"],
        ["Student Name", current_user.full_name],
        ["Email", current_user.email],
        ["Total Practice Attempts", str(attempts_count)],
        ["Correct Attempts", str(correct_count)],
        ["Study Streak", f"{current_user.current_streak} day(s)"],
        ["Experience Points (XP)", str(current_user.xp_points)],
    ]
    assmt_rows = [["Assessment", "Score", "Percentage", "Status", "Date"]]
    for r, title in results:
        assmt_rows.append(
            [
                title[:40],
                f"{float(r.score_obtained)}/{float(r.max_score)}",
                f"{float(r.percentage)}%",
                "Passed" if r.passed else "Needs Review",
                ensure_utc(r.created_at).strftime("%Y-%m-%d") if r.created_at else "-",
            ]
        )
    if len(assmt_rows) == 1:
        assmt_rows.append(["No completed assessments yet", "-", "-", "-", "-"])

    eval_rows = [["Evaluation ID", "Overall Score", "Readiness", "Strengths"]]
    for e in evals:
        eval_rows.append(
            [
                str(e.id),
                f"{float(e.overall_score)}%",
                e.readiness_recommendation.replace("_", " ").title(),
                e.strengths[:90],
            ]
        )
    if len(eval_rows) == 1:
        eval_rows.append(["No coach evaluations yet", "-", "-", "-"])

    pdf_bytes = _build_pdf_bytes(
        "InterviewPrep - Preparation Progress Report",
        f"Generated for {current_user.full_name} on {now_str}",
        [
            ("Student Overview", summary_rows),
            ("Assessment History", assmt_rows),
            ("Coach Interview Evaluations", eval_rows),
        ],
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="preparation-progress-report.pdf"'},
    )


@router.get("/student/assessments/{attempt_id}.pdf")
def export_assessment_report_pdf(
    attempt_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Download an individual assessment performance report PDF."""
    attempt = (
        db.query(AssessmentAttempt)
        .options(joinedload(AssessmentAttempt.result))
        .filter(AssessmentAttempt.id == attempt_id)
        .first()
    )
    if not attempt or not attempt.result:
        raise NotFoundError("Completed assessment result not found")
    if attempt.student_id != current_user.id and current_user.role.name not in {"admin", "coach"}:
        raise ForbiddenError("Not authorized to export this assessment report")

    assessment = db.query(Assessment).filter(Assessment.id == attempt.assessment_id).one()
    res = attempt.result
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    overview_rows = [
        ["Field", "Detail"],
        ["Assessment", assessment.title],
        ["Type", assessment.assessment_type.title()],
        ["Attempt #", str(attempt.attempt_number)],
        ["Score Obtained", f"{float(res.score_obtained)} / {float(res.max_score)} ({float(res.percentage)}%)"],
        ["Result", "Passed" if res.passed else "Did Not Pass"],
        ["Correct / Incorrect / Unanswered", f"{res.correct_count} / {res.incorrect_count} / {res.unanswered_count}"],
        ["Time Taken", f"{res.time_taken_seconds} seconds"],
    ]
    topic_rows = [["Topic", "Correct", "Total", "Accuracy", "Marks"]]
    for tb in res.topic_breakdown or []:
        topic_rows.append(
            [
                str(tb.get("topic_name", "")),
                str(tb.get("correct", 0)),
                str(tb.get("total", 0)),
                f"{tb.get('accuracy', 0)}%",
                f"{tb.get('score_obtained', 0)}/{tb.get('max_score', 0)}",
            ]
        )

    pdf_bytes = _build_pdf_bytes(
        "InterviewPrep - Assessment Performance Report",
        f"Generated on {now_str}",
        [("Attempt Summary", overview_rows), ("Topic-Wise Breakdown", topic_rows)],
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="assessment-report-{attempt_id}.pdf"'},
    )


@router.get("/evaluations/{evaluation_id}.pdf")
def export_evaluation_report_pdf(
    evaluation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Download a structured coach mock interview evaluation report PDF (student, assigned coach, or admin)."""
    ev = (
        db.query(InterviewEvaluation)
        .options(joinedload(InterviewEvaluation.criterion_scores).joinedload(CoachFeedback.criterion))
        .filter(InterviewEvaluation.id == evaluation_id)
        .first()
    )
    if not ev:
        raise NotFoundError("Evaluation not found")
    role_name = current_user.role.name if current_user.role else "student"
    if ev.student_id != current_user.id and ev.coach_id != current_user.id and role_name != "admin":
        raise ForbiddenError("Not authorized to download this evaluation report")

    student = db.query(User).filter(User.id == ev.student_id).first()
    coach = db.query(User).filter(User.id == ev.coach_id).first()
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    summary_rows = [
        ["Field", "Value"],
        ["Student", student.full_name if student else str(ev.student_id)],
        ["Coach", coach.full_name if coach else str(ev.coach_id)],
        ["Overall Weighted Score", f"{float(ev.overall_score)}%"],
        ["Readiness Recommendation", ev.readiness_recommendation.replace("_", " ").title()],
        ["Strengths", ev.strengths],
        ["Weaknesses", ev.weaknesses],
        ["Detailed Feedback", ev.detailed_feedback],
        ["Suggested Improvements", ev.suggested_improvements],
        ["Recommended Topics", ", ".join(ev.recommended_topics or []) or "-"],
    ]
    rubric_rows = [["Criterion", "Score", "Weight", "Coach Comment"]]
    for cf in ev.criterion_scores:
        rubric_rows.append(
            [
                cf.criterion.name if cf.criterion else "Criterion",
                f"{float(cf.score)} / {cf.max_score}",
                f"{float(cf.weight_percentage)}%",
                cf.comment or "-",
            ]
        )

    pdf_bytes = _build_pdf_bytes(
        "InterviewPrep - Mock Interview Evaluation Report",
        f"Evaluation #{ev.id} | Generated on {now_str}",
        [("Evaluation Summary", summary_rows), ("Criterion Rubric Scores", rubric_rows)],
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="evaluation-report-{evaluation_id}.pdf"'},
    )


@router.get("/student/study-plan/{plan_id}.csv")
def export_study_plan_csv(
    plan_id: int,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Export a student's study plan schedule as CSV."""
    plan = (
        db.query(StudyPlan)
        .options(joinedload(StudyPlan.tasks))
        .filter(StudyPlan.id == plan_id, StudyPlan.student_id == current_user.id)
        .first()
    )
    if not plan:
        raise NotFoundError("Study plan not found")

    rows = [
        [
            t.scheduled_date.isoformat(),
            t.title,
            t.task_type,
            t.priority,
            t.estimated_minutes,
            t.status,
            t.description,
        ]
        for t in plan.tasks
    ]
    return _csv_response(
        f"study-plan-{plan.id}.csv",
        ["Scheduled Date", "Task Title", "Type", "Priority", "Estimated Minutes", "Status", "Description"],
        rows,
    )


@router.get("/admin/users.csv")
def export_admin_users_csv(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin CSV export of platform users."""
    users = db.query(User).options(joinedload(User.role)).order_by(User.id.asc()).all()
    rows = [
        [
            u.id,
            u.full_name,
            u.email,
            u.role.name if u.role else "",
            u.status,
            u.xp_points,
            u.current_streak,
            ensure_utc(u.created_at).isoformat() if u.created_at else "",
        ]
        for u in users
    ]
    return _csv_response(
        "users-report.csv",
        ["User ID", "Full Name", "Email", "Role", "Status", "XP", "Current Streak", "Created At"],
        rows,
    )


@router.get("/admin/assessments.csv")
def export_admin_assessments_csv(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin CSV export of assessment performance statistics."""
    assessments = db.query(Assessment).order_by(Assessment.id.asc()).all()
    rows = []
    for a in assessments:
        results = db.query(AssessmentResult).filter(AssessmentResult.assessment_id == a.id).all()
        avg_pct = round(sum(float(r.percentage) for r in results) / len(results), 2) if results else 0.0
        pass_cnt = sum(1 for r in results if r.passed)
        rows.append([a.id, a.title, a.assessment_type, a.difficulty, a.status, len(results), avg_pct, pass_cnt])
    return _csv_response(
        "assessment-statistics.csv",
        ["ID", "Title", "Type", "Difficulty", "Status", "Total Attempts", "Avg Percentage", "Passed Count"],
        rows,
    )


@router.get("/admin/coaching-sessions.csv")
def export_admin_coaching_csv(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin CSV export of coaching sessions."""
    bookings = db.query(CoachingBooking).order_by(CoachingBooking.scheduled_start.desc()).all()
    user_map = {u.id: u.full_name for u in db.query(User).all()}
    rows = [
        [
            b.id,
            user_map.get(b.student_id, str(b.student_id)),
            user_map.get(b.coach_id, str(b.coach_id)),
            b.session_type,
            b.topic_focus,
            b.status,
            ensure_utc(b.scheduled_start).isoformat() if b.scheduled_start else "",
        ]
        for b in bookings
    ]
    return _csv_response(
        "coaching-sessions-report.csv",
        ["Booking ID", "Student", "Coach", "Session Type", "Topic", "Status", "Scheduled Start"],
        rows,
    )


@router.get("/admin/questions.csv")
def export_admin_questions_csv(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin CSV export of question bank data."""
    cat_map = {c.id: c.name for c in db.query(Category).all()}
    topic_map = {t.id: t.name for t in db.query(Topic).all()}
    questions = db.query(Question).order_by(Question.id.asc()).all()
    rows = [
        [
            q.id,
            q.title,
            cat_map.get(q.category_id, ""),
            topic_map.get(q.topic_id, ""),
            q.question_type,
            q.difficulty,
            q.status,
            float(q.max_marks),
        ]
        for q in questions
    ]
    return _csv_response(
        "question-bank-export.csv",
        ["ID", "Title", "Category", "Topic", "Type", "Difficulty", "Status", "Max Marks"],
        rows,
    )
