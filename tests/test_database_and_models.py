"""Unit and integration tests for Flask app factory, SQLite schema, models, and seeding."""

from datetime import date
import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from backend import create_app
from backend.database.db import db
from backend.database.seed import CURRICULUM_DATA, seed_database, sync_curriculum_topics
from backend.models import (
    LearningPath,
    LearningPathStep,
    Question,
    Quiz,
    QuizAttempt,
    Recommendation,
    StudySession,
    Subject,
    Topic,
    TopicProgress,
    User,
)


@pytest.fixture()
def app():
    """Provide an isolated Flask app backed by an in-memory SQLite database."""
    test_app = create_app(config_name="testing", auto_seed=False)
    with test_app.app_context():
        yield test_app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    """Provide a Flask test client."""
    return app.test_client()


def test_app_factory_and_health_endpoint(app, client):
    """Verify app factory config, template/static paths, and /api/health endpoint."""
    assert app.config["TESTING"] is True
    assert app.config["SQLALCHEMY_DATABASE_URI"] == "sqlite:///:memory:"
    assert app.template_folder.endswith("frontend\\templates") or app.template_folder.endswith(
        "frontend/templates"
    )

    response = client.get("/api/health")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["status"] == "ok"
    assert payload["database"] == "connected"


def test_all_tables_and_sqlite_foreign_keys_enabled(app):
    """Ensure all 11 core tables exist and SQLite enforces foreign key constraints."""
    inspector = inspect(db.engine)
    table_names = set(inspector.get_table_names())
    expected_tables = {
        "users",
        "subjects",
        "topics",
        "topic_progress",
        "quizzes",
        "questions",
        "quiz_attempts",
        "study_sessions",
        "learning_paths",
        "learning_path_steps",
        "recommendations",
    }
    assert expected_tables.issubset(table_names)

    fk_status = db.session.execute(text("PRAGMA foreign_keys;")).scalar()
    assert fk_status == 1


def test_user_password_hashing_and_serialization(app):
    """Verify Werkzeug password hashing, validation, and safe serialization."""
    user = User(
        full_name="Jamie Chen",
        username="jamie_c",
        email="jamie@example.com",
    )
    with pytest.raises(ValueError):
        user.set_password("123")

    user.set_password("SecurePass!99")
    db.session.add(user)
    db.session.commit()

    assert user.password_hash != "SecurePass!99"
    assert user.check_password("SecurePass!99") is True
    assert user.check_password("WrongPass") is False

    serialized = user.to_dict()
    assert serialized["username"] == "jamie_c"
    assert "password_hash" not in serialized


def test_model_relationships_and_cascades(app):
    """Test foreign keys, ordered relationships, unique constraints, and cascade deletes."""
    user = User(full_name="Taylor Reed", username="taylor_r", email="taylor@example.com")
    user.set_password("Taylor#2026")

    subject = Subject(
        name="Physics",
        slug="physics",
        description="Mechanics and electromagnetism.",
        category="Science",
    )
    db.session.add_all([user, subject])
    db.session.flush()

    t1 = Topic(
        subject_id=subject.id,
        title="Kinematics",
        slug="kinematics",
        description="Motion in 1D and 2D.",
        order_index=1,
    )
    t2 = Topic(
        subject_id=subject.id,
        title="Newtonian Dynamics",
        slug="newtonian-dynamics",
        description="Forces and momentum.",
        order_index=2,
    )
    t1.key_concepts = ["Velocity", "Acceleration"]
    db.session.add_all([t1, t2])
    db.session.flush()

    assert [t.title for t in subject.topics] == ["Kinematics", "Newtonian Dynamics"]
    assert t1.key_concepts == ["Velocity", "Acceleration"]

    quiz = Quiz(
        subject_id=subject.id,
        topic_id=t1.id,
        title="Kinematics Checkpoint",
        description="Basic kinematics quiz.",
    )
    db.session.add(quiz)
    db.session.flush()

    question = Question(
        quiz_id=quiz.id,
        topic_id=t1.id,
        question_text="What is the SI unit of acceleration?",
        option_a="m/s",
        option_b="m/s^2",
        option_c="N",
        option_d="J",
        correct_option="B",
        explanation="Acceleration is change in velocity per second: m/s^2.",
        order_index=1,
    )
    db.session.add(question)
    db.session.flush()

    hidden_quiz_dict = quiz.to_dict(include_questions=True, include_answers=False)
    assert "correct_option" not in hidden_quiz_dict["questions"][0]
    revealed_quiz_dict = quiz.to_dict(include_questions=True, include_answers=True)
    assert revealed_quiz_dict["questions"][0]["correct_option"] == "B"

    attempt = QuizAttempt(
        user_id=user.id,
        quiz_id=quiz.id,
        score_percentage=100.0,
        correct_count=1,
        total_questions=1,
        time_taken_seconds=45,
        passed=True,
        xp_earned=50,
    )
    attempt.answers = {str(question.id): {"selected": "B", "is_correct": True}}

    progress = TopicProgress(
        user_id=user.id,
        topic_id=t1.id,
        status="completed",
        mastery_score=95.0,
        time_spent_minutes=30,
    )
    session_item = StudySession(
        user_id=user.id,
        subject_id=subject.id,
        topic_id=t1.id,
        title="Review Kinematics",
        scheduled_date=date.today(),
    )
    path = LearningPath(user_id=user.id, subject_id=subject.id, title="Physics Path")
    db.session.add_all([attempt, progress, session_item, path])
    db.session.flush()

    step = LearningPathStep(
        learning_path_id=path.id,
        topic_id=t1.id,
        step_order=1,
        status="completed",
    )
    rec = Recommendation(
        user_id=user.id,
        subject_id=subject.id,
        topic_id=t2.id,
        recommendation_type="next_step",
        title="Advance to Newtonian Dynamics",
        message="You mastered Kinematics.",
    )
    db.session.add_all([step, rec])
    db.session.commit()

    assert path.to_dict()["completion_percentage"] == 100.0
    assert attempt.answers[str(question.id)]["selected"] == "B"

    # Verify unique constraint on (user_id, topic_id) in TopicProgress
    duplicate_progress = TopicProgress(user_id=user.id, topic_id=t1.id, mastery_score=50.0)
    db.session.add(duplicate_progress)
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()

    # Deleting user cascades to all user-owned records
    db.session.delete(user)
    db.session.commit()

    assert QuizAttempt.query.count() == 0
    assert TopicProgress.query.count() == 0
    assert StudySession.query.count() == 0
    assert LearningPath.query.count() == 0
    assert LearningPathStep.query.count() == 0
    assert Recommendation.query.count() == 0


def test_seed_database_completeness_and_idempotency(app):
    """Verify seed_database populates full sample data and stays idempotent on rerun."""
    expected_topics = sum(len(s["topics"]) for s in CURRICULUM_DATA)
    first_summary = seed_database(include_demo_user=True)
    assert first_summary["subjects_created"] == 5
    assert first_summary["topics_created"] == expected_topics
    assert expected_topics == 60
    assert first_summary["quizzes_created"] == 7
    assert first_summary["questions_created"] == 35
    assert first_summary["demo_user_created"] is True

    demo_user = User.query.filter_by(username="alex_morgan").first()
    assert demo_user is not None
    assert demo_user.check_password("Student@123") is True
    assert demo_user.quiz_attempts.count() == 6
    assert demo_user.topic_progress.count() == 8
    assert demo_user.study_sessions.count() == 3
    assert demo_user.learning_paths.count() == 1
    assert demo_user.recommendations.count() == 3

    # Running seed_database again must not duplicate any records
    second_summary = seed_database(include_demo_user=True)
    assert second_summary["subjects_created"] == 0
    assert second_summary["topics_created"] == 0
    assert second_summary["quizzes_created"] == 0
    assert second_summary["questions_created"] == 0
    assert second_summary["demo_user_created"] is False
    assert Subject.query.count() == 5
    assert Quiz.query.count() == 7

    # Non-destructive sync_curriculum_topics restores only missing shared topics
    removed_topic = Topic.query.filter_by(slug="python-loops").first()
    assert removed_topic is not None
    db.session.delete(removed_topic)
    db.session.commit()

    sync_res = sync_curriculum_topics(commit=True)
    assert sync_res["topics_created"] == 1
    assert Topic.query.filter_by(slug="python-loops").first() is not None
    assert demo_user.quiz_attempts.count() == 6
