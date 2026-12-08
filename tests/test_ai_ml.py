"""Unit and integration tests for validators and Scikit-learn AI/ML modules."""

from datetime import date
import pytest

from backend import create_app
from backend.ai_ml import (
    analyze_student_performance,
    compute_goal_topic_similarities,
    generate_adaptive_learning_path,
    generate_recommendations,
    generate_smart_study_schedule,
)
from backend.database.db import db
from backend.database.seed import seed_database
from backend.models import (
    LearningPath,
    Recommendation,
    StudySession,
    Subject,
    Topic,
    User,
)
from backend.utils.validators import (
    ValidationError,
    validate_daily_study_hours,
    validate_email,
    validate_iso_date,
    validate_quiz_answers,
    validate_time_hhmm,
    validate_username,
)


@pytest.fixture()
def seeded_app():
    """Provide an isolated Flask app pre-populated with realistic seed data."""
    app = create_app(config_name="testing", auto_seed=False)
    with app.app_context():
        seed_database(include_demo_user=True)
        yield app
        db.session.remove()
        db.drop_all()


def test_input_validators():
    """Verify input validation helpers accept clean values and raise ValidationError cleanly."""
    assert validate_email("  Student@Example.COM ") == "student@example.com"
    assert validate_username("alex_99") == "alex_99"
    assert validate_daily_study_hours("2.5") == 2.5
    assert validate_iso_date("2026-12-08") == date(2026, 12, 8)
    assert validate_time_hhmm("17:30") == "17:30"
    assert validate_quiz_answers({"1": "a", 2: "C"}) == {"1": "A", "2": "C"}

    with pytest.raises(ValidationError):
        validate_email("not-an-email")
    with pytest.raises(ValidationError):
        validate_username("ab")
    with pytest.raises(ValidationError):
        validate_daily_study_hours(20)
    with pytest.raises(ValidationError):
        validate_time_hhmm("25:99")
    with pytest.raises(ValidationError):
        validate_quiz_answers({"1": "Z"})


def test_performance_analyzer_with_ml_models(seeded_app):
    """Verify SQLite aggregation, LinearRegression trend, and KMeans clustering."""
    demo = User.query.filter_by(username="alex_morgan").first()
    report = analyze_student_performance(demo.id)

    summary = report["overall_summary"]
    assert summary["total_attempts"] == 6
    assert summary["strong_subject_count"] >= 2
    assert summary["weak_subject_count"] >= 1

    # Verify ML models actually ran on realistic data
    trend = report["trend_analysis"]
    assert trend["method"] == "ml_linear_regression"
    assert trend["is_ml_trained"] is True
    assert trend["slope_per_attempt"] < 0  # Scores decline 100 -> 40 in seeded history
    assert 0.0 <= trend["predicted_next_score"] <= 100.0

    assert report["ml_metadata"]["subject_clustering"] == "ml_kmeans_clustering"
    subject_statuses = {s["slug"]: s["status"] for s in report["subject_breakdown"]}
    assert subject_statuses["python-algorithms"] == "strong"
    assert subject_statuses["mathematics-linear-algebra"] == "weak"

    weak_titles = [t["topic_title"] for t in report["topic_breakdown"]["weak"]]
    assert "Vectors, Dot Products & Norms" in weak_titles


def test_performance_analyzer_cold_start_fallback(seeded_app):
    """Verify new student with zero attempts gets honest rule-based fallback."""
    fresh = User(
        full_name="New Learner",
        username="new_learner",
        email="new@lumina.ai",
    )
    fresh.set_password("FreshPass123")
    db.session.add(fresh)
    db.session.commit()

    report = analyze_student_performance(fresh.id)
    assert report["overall_summary"]["total_attempts"] == 0
    assert report["trend_analysis"]["method"] == "rule_based_insufficient_history"
    assert report["trend_analysis"]["is_ml_trained"] is False
    assert report["ml_metadata"]["subject_clustering"] == "rule_based_threshold"


def test_recommender_tfidf_logistic_and_persistence(seeded_app):
    """Verify TF-IDF goal matching, LogisticRegression readiness, and DB persistence."""
    demo = User.query.filter_by(username="alex_morgan").first()
    topics = Topic.query.all()

    sims = compute_goal_topic_similarities("Linear Algebra Matrices and Machine Learning", topics)
    assert max(sims.values()) > 0.1

    result = generate_recommendations(demo.id, limit=5, persist=True)
    recs = result["recommendations"]
    assert len(recs) == 5
    assert recs[0]["recommendation_type"] in {"weak_topic", "study_schedule"}
    assert result["quiz_readiness"]["method"] == "ml_logistic_regression"
    assert result["quiz_readiness"]["is_ml_trained"] is True

    # Ensure dismissed/completed records are preserved while active queue refreshes
    first_rec = Recommendation.query.filter_by(user_id=demo.id, is_dismissed=False).first()
    first_rec.is_dismissed = True
    db.session.commit()

    generate_recommendations(demo.id, limit=4, persist=True)
    assert Recommendation.query.filter_by(user_id=demo.id, is_dismissed=True).count() == 1
    assert Recommendation.query.filter_by(user_id=demo.id, is_dismissed=False).count() == 4


def test_adaptive_learning_path_and_smart_study_planner(seeded_app):
    """Verify adaptive path generation and collision-free smart study timetable."""
    demo = User.query.filter_by(username="alex_morgan").first()
    math_subj = Subject.query.filter_by(slug="mathematics-linear-algebra").first()

    # Global adaptive path
    path_data = generate_adaptive_learning_path(demo.id, max_steps=6, persist=True)
    assert path_data["total_steps"] == 6
    assert path_data["steps"][0]["priority_label"] == "high"
    assert LearningPath.query.filter_by(user_id=demo.id, subject_id=None).count() == 1

    # Subject-scoped adaptive path
    subj_path = generate_adaptive_learning_path(
        demo.id, subject_id=math_subj.id, max_steps=4, persist=True
    )
    assert all(step["subject_id"] == math_subj.id for step in subj_path["steps"])

    # Smart study schedule for 3 days starting today (today already has 17:00-18:00 booked)
    today = date.today()
    existing_today = StudySession.query.filter_by(
        user_id=demo.id, scheduled_date=today
    ).all()
    assert len(existing_today) == 1

    plan = generate_smart_study_schedule(
        demo.id,
        days=3,
        start_date=today,
        preferred_start_hour=17,
        persist=True,
    )
    assert plan["daily_budget_minutes"] == 150
    assert plan["sessions_generated"] >= 4

    # Verify zero time collisions on today's schedule
    today_sessions = [
        s for s in plan["sessions"] if s["scheduled_date"] == today.isoformat()
    ]
    for sess in today_sessions:
        assert not (sess["start_time"] < "18:00" and "17:00" < sess["end_time"])


def test_ai_ml_error_handling_for_invalid_inputs(seeded_app):
    """Ensure AI/ML functions reject invalid inputs with ValidationError."""
    with pytest.raises(ValidationError):
        analyze_student_performance(99999)
    with pytest.raises(ValidationError):
        generate_recommendations(-1)
    with pytest.raises(ValidationError):
        generate_adaptive_learning_path(1, subject_id=99999)
    with pytest.raises(ValidationError):
        generate_smart_study_schedule(1, days=30)
    with pytest.raises(ValidationError):
        generate_smart_study_schedule(1, preferred_start_hour=2)
