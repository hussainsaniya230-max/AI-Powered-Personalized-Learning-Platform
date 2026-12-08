"""Learning Analytics, AI Recommendations, and Adaptive Learning Paths API blueprint."""

from datetime import datetime, timezone
from flask import Blueprint, g, request

from backend.ai_ml import (
    analyze_student_performance,
    generate_adaptive_learning_path,
    generate_recommendations,
    predict_quiz_readiness,
)
from backend.database.db import db
from backend.models import (
    LearningPath,
    LearningPathStep,
    Recommendation,
    StudySession,
    TopicProgress,
)
from backend.utils.auth import api_error, api_success, login_required, parse_json_body
from backend.utils.validators import ValidationError, validate_choice, validate_positive_int

analytics_bp = Blueprint("analytics_api", __name__, url_prefix="/api")

VALID_STEP_STATUSES = {"recommended", "in_progress", "completed"}


# ---------------------------------------------------------------------------
# Learning Analytics & Reports
# ---------------------------------------------------------------------------


@analytics_bp.route("/analytics/overview", methods=["GET"])
@login_required
def analytics_overview():
    """Return full AI/ML student performance analysis from SQLite history."""
    analysis = analyze_student_performance(g.current_user.id)
    return api_success(analysis, status=200)


@analytics_bp.route("/analytics/subjects", methods=["GET"])
@login_required
def analytics_subjects():
    """Return subject-wise mastery breakdown and quiz pass readiness predictions."""
    user = g.current_user
    analysis = analyze_student_performance(user.id)
    subject_scores = {
        s["subject_id"]: s["composite_score"] for s in analysis["subject_breakdown"]
    }
    readiness = predict_quiz_readiness(user.id, subject_scores)

    return api_success(
        {
            "subjects": analysis["subject_breakdown"],
            "quiz_readiness": readiness,
            "ml_metadata": {
                "subject_clustering": analysis["ml_metadata"]["subject_clustering"],
                "readiness_scoring": readiness["method"],
            },
        },
        status=200,
    )


@analytics_bp.route("/analytics/reports", methods=["GET"])
@login_required
def analytics_reports():
    """Return a structured learning progress report with study time & strength/weakness lists."""
    user = g.current_user
    analysis = analyze_student_performance(user.id)

    sessions = StudySession.query.filter_by(user_id=user.id).all()
    completed_mins = sum(s.duration_minutes for s in sessions if s.status == "completed")
    planned_mins = sum(
        s.duration_minutes for s in sessions if s.status in {"planned", "in_progress"}
    )
    topic_mins = sum(
        p.time_spent_minutes for p in TopicProgress.query.filter_by(user_id=user.id).all()
    )

    strong_subjects = [
        s for s in analysis["subject_breakdown"] if s["status"] == "strong"
    ]
    weak_subjects = [
        s for s in analysis["subject_breakdown"] if s["status"] == "weak"
    ]
    developing_subjects = [
        s for s in analysis["subject_breakdown"] if s["status"] == "developing"
    ]

    return api_success(
        {
            "report_generated_at": datetime.now(timezone.utc).isoformat(),
            "student": user.to_dict(),
            "summary": analysis["overall_summary"],
            "study_time": {
                "completed_session_hours": round(completed_mins / 60.0, 2),
                "planned_session_hours": round(planned_mins / 60.0, 2),
                "topic_study_hours": round(topic_mins / 60.0, 2),
                "daily_target_hours": user.daily_study_hours,
            },
            "strengths": {
                "subjects": strong_subjects,
                "topics": analysis["topic_breakdown"]["strong"][:6],
            },
            "focus_areas": {
                "weak_subjects": weak_subjects,
                "developing_subjects": developing_subjects,
                "weak_topics": analysis["topic_breakdown"]["weak"][:6],
                "developing_topics": analysis["topic_breakdown"]["developing"][:6],
            },
            "trend_analysis": analysis["trend_analysis"],
            "ml_metadata": analysis["ml_metadata"],
        },
        status=200,
    )


# ---------------------------------------------------------------------------
# AI Recommendations
# ---------------------------------------------------------------------------


@analytics_bp.route("/recommendations", methods=["GET"])
@login_required
def get_recommendations():
    """Return active AI recommendations, generating initial ones if none exist."""
    user = g.current_user
    active = (
        Recommendation.query.filter_by(user_id=user.id, is_dismissed=False)
        .order_by(Recommendation.is_completed.asc(), Recommendation.priority_score.desc())
        .all()
    )

    if not active:
        generated = generate_recommendations(user.id, limit=6, persist=True)
        return api_success(generated, status=200)

    analysis = analyze_student_performance(user.id)
    subject_scores = {
        s["subject_id"]: s["composite_score"] for s in analysis["subject_breakdown"]
    }
    readiness = predict_quiz_readiness(user.id, subject_scores)

    recs_payload = []
    for rec in active:
        item = rec.to_dict()
        # Clearly indicate ML vs rule-based provenance for transparency
        if rec.recommendation_type in {"next_step", "challenge"}:
            item["source_method"] = "ml_tfidf_similarity"
        elif rec.recommendation_type == "study_schedule":
            item["source_method"] = analysis["trend_analysis"]["method"]
        else:
            item["source_method"] = "hybrid_ml_tfidf_and_rules"
        recs_payload.append(item)

    return api_success(
        {
            "user_id": user.id,
            "recommendations": recs_payload,
            "quiz_readiness": readiness,
            "ml_metadata": {
                "goal_matching": "ml_tfidf_cosine_similarity",
                "readiness_scoring": readiness["method"],
                "performance_thresholds": "rule_based_mastery_tiers",
            },
        },
        status=200,
    )


@analytics_bp.route("/recommendations/generate", methods=["POST"])
@login_required
def refresh_recommendations():
    """Regenerate and persist personalized AI recommendations based on latest progress."""
    body = request.get_json(silent=True) or {}
    if not isinstance(body, dict):
        return api_error("Request body must be a JSON object.", status=400)

    limit = body.get("limit", 6)
    try:
        result = generate_recommendations(
            g.current_user.id, limit=limit, persist=True
        )
    except ValidationError as exc:
        return api_error(exc.message, status=400, field=exc.field)

    return api_success(
        result,
        message="Personalized recommendations refreshed.",
        status=200,
    )


@analytics_bp.route("/recommendations/<int:rec_id>", methods=["PATCH", "PUT"])
@login_required
def update_recommendation_state(rec_id: int):
    """Dismiss or mark an AI recommendation as completed (owner only)."""
    rec = db.session.get(Recommendation, rec_id)
    if rec is None:
        return api_error("Recommendation not found.", status=404)
    if rec.user_id != g.current_user.id:
        return api_error("You can only update your own recommendations.", status=403)

    body, err = parse_json_body()
    if err:
        return err

    if "is_dismissed" in body:
        rec.is_dismissed = bool(body["is_dismissed"])
    if "is_completed" in body:
        rec.is_completed = bool(body["is_completed"])

    db.session.commit()
    return api_success(
        {"recommendation": rec.to_dict()},
        message="Recommendation updated.",
        status=200,
    )


# ---------------------------------------------------------------------------
# Personalized Adaptive Learning Paths
# ---------------------------------------------------------------------------


@analytics_bp.route("/learning-paths", methods=["GET"])
@login_required
def list_learning_paths():
    """List the student's personalized learning paths (generating default if empty)."""
    user = g.current_user
    paths = (
        LearningPath.query.filter_by(user_id=user.id)
        .order_by(LearningPath.updated_at.desc(), LearningPath.id.desc())
        .all()
    )
    if not paths:
        generate_adaptive_learning_path(user.id, max_steps=6, persist=True)
        paths = (
            LearningPath.query.filter_by(user_id=user.id)
            .order_by(LearningPath.updated_at.desc(), LearningPath.id.desc())
            .all()
        )

    return api_success(
        {"learning_paths": [p.to_dict() for p in paths]},
        status=200,
    )


@analytics_bp.route("/learning-paths/generate", methods=["POST"])
@login_required
def generate_learning_path():
    """Generate or refresh an adaptive learning path globally or for a chosen subject."""
    body = request.get_json(silent=True) or {}
    if not isinstance(body, dict):
        return api_error("Request body must be a JSON object.", status=400)

    subject_id = body.get("subject_id")
    max_steps = body.get("max_steps", 8)

    try:
        path_data = generate_adaptive_learning_path(
            user_id=g.current_user.id,
            subject_id=subject_id,
            max_steps=max_steps,
            persist=True,
        )
    except ValidationError as exc:
        return api_error(exc.message, status=400, field=exc.field)

    return api_success(
        {"learning_path": path_data},
        message="Adaptive learning path generated.",
        status=201,
    )


@analytics_bp.route("/learning-paths/<int:path_id>/steps/<int:step_id>", methods=["PATCH", "PUT"])
@login_required
def update_learning_path_step(path_id: int, step_id: int):
    """Update a learning path step status and synchronize TopicProgress."""
    user = g.current_user
    path = db.session.get(LearningPath, path_id)
    if path is None:
        return api_error("Learning path not found.", status=404)
    if path.user_id != user.id:
        return api_error("You can only modify your own learning paths.", status=403)

    step = db.session.get(LearningPathStep, step_id)
    if step is None or step.learning_path_id != path.id:
        return api_error("Learning path step not found.", status=404)

    body, err = parse_json_body()
    if err:
        return err

    try:
        new_status = validate_choice(
            body.get("status"), VALID_STEP_STATUSES, field="status"
        )
    except ValidationError as exc:
        return api_error(exc.message, status=400, field=exc.field)

    step.status = new_status

    # Keep TopicProgress synchronized
    now = datetime.now(timezone.utc)
    prog = TopicProgress.query.filter_by(user_id=user.id, topic_id=step.topic_id).first()
    if new_status == "completed":
        if prog is None:
            prog = TopicProgress(
                user_id=user.id,
                topic_id=step.topic_id,
                status="completed",
                mastery_score=85.0,
                last_studied_at=now,
                completed_at=now,
            )
            db.session.add(prog)
        else:
            prog.status = "completed"
            prog.mastery_score = max(prog.mastery_score, 85.0)
            prog.last_studied_at = now
            if prog.completed_at is None:
                prog.completed_at = now
    elif new_status == "in_progress":
        if prog is None:
            prog = TopicProgress(
                user_id=user.id,
                topic_id=step.topic_id,
                status="in_progress",
                mastery_score=40.0,
                last_studied_at=now,
            )
            db.session.add(prog)
        elif prog.status == "not_started":
            prog.status = "in_progress"
            prog.last_studied_at = now

    db.session.commit()
    return api_success(
        {"learning_path": path.to_dict()},
        message="Learning path step updated.",
        status=200,
    )
