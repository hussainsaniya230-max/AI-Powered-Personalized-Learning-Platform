"""Student dashboard, profile preferences, and topic progress API blueprint."""

from datetime import date, datetime, timezone
from flask import Blueprint, g

from backend.ai_ml import (
    analyze_student_performance,
    generate_adaptive_learning_path,
    generate_recommendations,
)
from backend.database.db import db
from backend.models import (
    LearningPath,
    QuizAttempt,
    Recommendation,
    StudySession,
    Topic,
    TopicProgress,
)
from backend.utils.auth import api_error, api_success, login_required, parse_json_body
from backend.utils.validators import (
    VALID_DIFFICULTIES,
    ValidationError,
    validate_choice,
    validate_daily_study_hours,
    validate_non_empty_string,
    validate_password,
)

dashboard_bp = Blueprint("dashboard_api", __name__, url_prefix="/api")

VALID_TOPIC_STATUSES = {"not_started", "in_progress", "completed"}


@dashboard_bp.route("/dashboard", methods=["GET"])
@login_required
def get_dashboard():
    """Return personalized dashboard metrics, AI insights, recent quizzes, and schedule."""
    user = g.current_user
    analysis = analyze_student_performance(user.id)
    summary = analysis["overall_summary"]

    # Total study hours logged across topic progress + completed study sessions
    topic_minutes = sum(
        p.time_spent_minutes for p in TopicProgress.query.filter_by(user_id=user.id).all()
    )
    completed_session_minutes = sum(
        s.duration_minutes
        for s in StudySession.query.filter_by(user_id=user.id, status="completed").all()
    )
    total_study_hours = round((topic_minutes + completed_session_minutes) / 60.0, 1)

    today = date.today()
    planned_today_count = StudySession.query.filter(
        StudySession.user_id == user.id,
        StudySession.scheduled_date == today,
        StudySession.status.in_(["planned", "in_progress"]),
    ).count()

    recent_attempts = [
        a.to_dict()
        for a in QuizAttempt.query.filter_by(user_id=user.id)
        .order_by(QuizAttempt.completed_at.desc(), QuizAttempt.id.desc())
        .limit(5)
        .all()
    ]

    upcoming_sessions = [
        s.to_dict()
        for s in StudySession.query.filter(
            StudySession.user_id == user.id,
            StudySession.scheduled_date >= today,
            StudySession.status.in_(["planned", "in_progress"]),
        )
        .order_by(StudySession.scheduled_date.asc(), StudySession.start_time.asc())
        .limit(5)
        .all()
    ]

    active_recs = (
        Recommendation.query.filter_by(
            user_id=user.id, is_dismissed=False, is_completed=False
        )
        .order_by(Recommendation.priority_score.desc())
        .limit(4)
        .all()
    )
    if active_recs:
        recommendations_payload = [r.to_dict() for r in active_recs]
    else:
        recommendations_payload = generate_recommendations(
            user.id, limit=4, persist=False
        )["recommendations"]

    latest_path = (
        LearningPath.query.filter_by(user_id=user.id)
        .order_by(LearningPath.updated_at.desc(), LearningPath.id.desc())
        .first()
    )
    if latest_path is not None:
        learning_path_payload = latest_path.to_dict()
    else:
        learning_path_payload = generate_adaptive_learning_path(
            user.id, max_steps=5, persist=False
        )

    return api_success(
        {
            "user": user.to_dict(),
            "stats": {
                **summary,
                "study_hours_logged": total_study_hours,
                "planned_sessions_today": planned_today_count,
            },
            "subject_performance": analysis["subject_breakdown"],
            "trend_analysis": analysis["trend_analysis"],
            "recent_attempts": recent_attempts,
            "upcoming_sessions": upcoming_sessions,
            "recommendations": recommendations_payload,
            "learning_path": learning_path_payload,
            "ml_metadata": analysis["ml_metadata"],
        },
        status=200,
    )


@dashboard_bp.route("/profile", methods=["GET"])
@login_required
def get_profile():
    """Return the authenticated student's profile and learning preferences."""
    return api_success({"user": g.current_user.to_dict()}, status=200)


@dashboard_bp.route("/profile", methods=["PUT", "PATCH"])
@login_required
def update_profile():
    """Update student profile details, learning goals, and study preferences."""
    body, err = parse_json_body()
    if err:
        return err

    user = g.current_user
    try:
        if "full_name" in body:
            user.full_name = validate_non_empty_string(
                body["full_name"], field="full_name", min_length=2, max_length=120
            )
        if "educational_background" in body:
            user.educational_background = validate_non_empty_string(
                body["educational_background"],
                field="educational_background",
                min_length=2,
                max_length=120,
            )
        if "learning_goal" in body:
            user.learning_goal = validate_non_empty_string(
                body["learning_goal"],
                field="learning_goal",
                min_length=3,
                max_length=255,
            )
        if "daily_study_hours" in body:
            user.daily_study_hours = validate_daily_study_hours(body["daily_study_hours"])
        if "preferred_difficulty" in body:
            user.preferred_difficulty = validate_choice(
                body["preferred_difficulty"],
                VALID_DIFFICULTIES,
                field="preferred_difficulty",
            )
        if "avatar_color" in body:
            user.avatar_color = validate_non_empty_string(
                body["avatar_color"], field="avatar_color", min_length=4, max_length=30
            )
        if "new_password" in body:
            current_pw = body.get("current_password")
            if not isinstance(current_pw, str) or not user.check_password(current_pw):
                return api_error(
                    "Current password is incorrect.",
                    status=400,
                    field="current_password",
                )
            new_pw = validate_password(body["new_password"])
            user.set_password(new_pw)
    except ValidationError as exc:
        return api_error(exc.message, status=400, field=exc.field)

    db.session.commit()
    return api_success(
        {"user": user.to_dict()},
        message="Profile updated successfully.",
        status=200,
    )


@dashboard_bp.route("/topics/<int:topic_id>/progress", methods=["POST", "PUT", "PATCH"])
@login_required
def update_topic_progress(topic_id: int):
    """Record or update the authenticated student's progress and mastery for a topic."""
    user = g.current_user
    topic = db.session.get(Topic, topic_id)
    if topic is None:
        return api_error("Topic not found.", status=404)

    # Privacy check: ensure topic and parent subject are accessible to current user
    if topic.owner_id is not None and topic.owner_id != user.id:
        return api_error("You do not have access to this topic.", status=403)
    if topic.subject and topic.subject.owner_id is not None and topic.subject.owner_id != user.id:
        return api_error("You do not have access to this subject's topic.", status=403)

    body, err = parse_json_body()
    if err:
        return err

    progress = TopicProgress.query.filter_by(user_id=user.id, topic_id=topic.id).first()
    was_completed = progress is not None and progress.status == "completed"
    if progress is None:
        progress = TopicProgress(user_id=user.id, topic_id=topic.id)
        db.session.add(progress)

    try:
        if "status" in body:
            progress.status = validate_choice(
                body["status"], VALID_TOPIC_STATUSES, field="status"
            )
        if "mastery_score" in body:
            try:
                score = float(body["mastery_score"])
            except (TypeError, ValueError) as exc:
                raise ValidationError(
                    "mastery_score must be a number between 0 and 100.",
                    field="mastery_score",
                ) from exc
            if score < 0.0 or score > 100.0:
                raise ValidationError(
                    "mastery_score must be between 0 and 100.",
                    field="mastery_score",
                )
            progress.mastery_score = round(score, 1)
        if "time_spent_minutes" in body:
            try:
                mins = int(body["time_spent_minutes"])
            except (TypeError, ValueError) as exc:
                raise ValidationError(
                    "time_spent_minutes must be a non-negative integer.",
                    field="time_spent_minutes",
                ) from exc
            if mins < 0 or mins > 10000:
                raise ValidationError(
                    "time_spent_minutes must be between 0 and 10000.",
                    field="time_spent_minutes",
                )
            progress.time_spent_minutes = mins
    except ValidationError as exc:
        return api_error(exc.message, status=400, field=exc.field)

    now = datetime.now(timezone.utc)
    progress.last_studied_at = now
    xp_awarded = 0
    if progress.status == "completed":
        if progress.completed_at is None:
            progress.completed_at = now
        if progress.mastery_score == 0.0:
            progress.mastery_score = 80.0
        if not was_completed:
            xp_awarded = 40
            user.total_xp += xp_awarded

    db.session.commit()
    return api_success(
        {
            "progress": progress.to_dict(),
            "xp_awarded": xp_awarded,
            "total_xp": user.total_xp,
        },
        message="Topic progress updated.",
        status=200,
    )
