"""End-to-end integration tests for all Flask REST API blueprints and privacy rules."""

from datetime import date
import pytest

from backend import create_app
from backend.database.db import db
from backend.database.seed import seed_database


@pytest.fixture()
def app():
    """Isolated Flask app with seeded curriculum and demo student."""
    test_app = create_app(config_name="testing", auto_seed=False)
    with test_app.app_context():
        seed_database(include_demo_user=True)
        yield test_app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    """Flask test client for primary student."""
    return app.test_client()


def _register_and_login(client, username="maria_med", email="maria@med.edu", background="Medicine"):
    res = client.post(
        "/api/auth/register",
        json={
            "full_name": "Maria Alvarez",
            "username": username,
            "email": email,
            "password": "Password123!",
            "educational_background": background,
            "learning_goal": "Master Human Anatomy, Pharmacology, and Clinical Diagnostics",
            "daily_study_hours": 3.0,
            "preferred_difficulty": "intermediate",
        },
    )
    assert res.status_code == 201
    return res.get_json()["data"]["user"]


def test_auth_registration_login_logout_and_guards(app, client):
    """Verify registration, duplicate rejection, login, /me, logout, and 401 guard."""
    # Unauthenticated access must fail with 401
    assert client.get("/api/dashboard").status_code == 401
    assert client.get("/api/auth/me").status_code == 401

    # Register student
    user = _register_and_login(client)
    assert user["username"] == "maria_med"
    assert user["educational_background"] == "Medicine"
    assert "password_hash" not in user

    # Duplicate email/username rejected with 409
    dup = client.post(
        "/api/auth/register",
        json={
            "full_name": "Another",
            "username": "maria_med",
            "email": "other@med.edu",
            "password": "Password123!",
        },
    )
    assert dup.status_code == 409

    # /me works while authenticated
    me_res = client.get("/api/auth/me")
    assert me_res.status_code == 200
    assert me_res.get_json()["data"]["user"]["email"] == "maria@med.edu"

    # Logout clears session
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/auth/me").status_code == 401

    # Invalid password rejected
    bad_login = client.post(
        "/api/auth/login",
        json={"identifier": "maria@med.edu", "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401

    # Valid login works
    good_login = client.post(
        "/api/auth/login",
        json={"identifier": "maria@med.edu", "password": "Password123!"},
    )
    assert good_login.status_code == 200


def test_dashboard_profile_and_topic_progress(app, client):
    """Verify dashboard payload, profile preference updates, and topic progress tracking."""
    # Login as seeded demo student
    login_res = client.post(
        "/api/auth/login",
        json={"identifier": "alex_morgan", "password": "Student@123"},
    )
    assert login_res.status_code == 200

    dash_res = client.get("/api/dashboard")
    assert dash_res.status_code == 200
    dash = dash_res.get_json()["data"]
    assert dash["stats"]["total_attempts"] == 6
    assert len(dash["recent_attempts"]) == 5
    assert len(dash["subject_performance"]) == 5
    assert dash["ml_metadata"]["trend_forecaster"] == "ml_linear_regression"

    # Update profile preferences
    upd = client.patch(
        "/api/profile",
        json={
            "educational_background": "Data Science & Applied Math",
            "daily_study_hours": 3.5,
            "learning_goal": "Prepare for ML Engineer interviews",
        },
    )
    assert upd.status_code == 200
    assert upd.get_json()["data"]["user"]["daily_study_hours"] == 3.5

    # Invalid daily_study_hours rejected cleanly
    bad_upd = client.patch("/api/profile", json={"daily_study_hours": 25})
    assert bad_upd.status_code == 400

    # Mark an unstarted topic completed and check XP reward
    topics_res = client.get("/api/topics")
    topic_id = topics_res.get_json()["data"]["topics"][-1]["id"]
    prog_res = client.post(
        f"/api/topics/{topic_id}/progress",
        json={"status": "completed", "mastery_score": 92, "time_spent_minutes": 40},
    )
    assert prog_res.status_code == 200
    assert prog_res.get_json()["data"]["xp_awarded"] == 40


def test_custom_courses_subjects_topics_and_privacy_isolation(app):
    """Verify multi-stream custom courses/subjects/topics CRUD and strict user privacy."""
    client_a = app.test_client()
    client_b = app.test_client()

    _register_and_login(client_a, username="student_a", email="a@arts.edu", background="Fine Arts")
    _register_and_login(client_b, username="student_b", email="b@finance.edu", background="Finance")

    # Student A creates a custom Fine Arts course, subject, and topic
    c_res = client_a.post(
        "/api/courses",
        json={
            "title": "Renaissance Art & Color Theory",
            "description": "Studio techniques and historical composition.",
            "educational_stream": "Fine Arts",
            "learning_goal": "Master chiaroscuro and perspective drawing",
            "difficulty_level": "beginner",
        },
    )
    assert c_res.status_code == 201
    course_id = c_res.get_json()["data"]["course"]["id"]

    s_res = client_a.post(
        "/api/subjects",
        json={
            "course_id": course_id,
            "name": "Oil Painting Techniques",
            "description": "Layering, glazing, and palette mixing.",
            "category": "Fine Arts",
            "difficulty_level": "beginner",
        },
    )
    assert s_res.status_code == 201
    subject_id = s_res.get_json()["data"]["subject"]["id"]

    t_res = client_a.post(
        "/api/topics",
        json={
            "subject_id": subject_id,
            "title": "Chiaroscuro Lighting & Contrast",
            "description": "Dramatic light-and-shadow modeling.",
            "difficulty": "beginner",
            "estimated_minutes": 50,
            "key_concepts": ["Value Scale", "Rim Light", "Cast Shadow"],
        },
    )
    assert t_res.status_code == 201
    topic_id = t_res.get_json()["data"]["topic"]["id"]

    # Student B CANNOT view, edit, or delete Student A's private course, subject, or topic
    assert client_b.get(f"/api/courses/{course_id}").status_code == 403
    assert client_b.patch(f"/api/courses/{course_id}", json={"title": "Hacked"}).status_code == 403
    assert client_b.delete(f"/api/courses/{course_id}").status_code == 403

    assert client_b.get(f"/api/subjects/{subject_id}").status_code == 403
    assert client_b.delete(f"/api/subjects/{subject_id}").status_code == 403

    assert client_b.get(f"/api/topics/{topic_id}").status_code == 403
    assert client_b.delete(f"/api/topics/{topic_id}").status_code == 403

    # Student B's list endpoints must NOT include Student A's private resources
    b_subjects = [s["id"] for s in client_b.get("/api/subjects").get_json()["data"]["subjects"]]
    assert subject_id not in b_subjects

    # Student A can update and delete their own custom resources
    assert (
        client_a.patch(
            f"/api/subjects/{subject_id}",
            json={"name": "Classical Oil Painting"},
        ).status_code
        == 200
    )
    assert client_a.delete(f"/api/topics/{topic_id}").status_code == 200
    assert client_a.delete(f"/api/subjects/{subject_id}").status_code == 200
    assert client_a.delete(f"/api/courses/{course_id}").status_code == 200


def test_quiz_security_scoring_and_custom_quiz(app):
    """Ensure answers are hidden before submission, scoring is accurate, and attempts are private."""
    client_a = app.test_client()
    client_b = app.test_client()

    _register_and_login(client_a, username="quiz_user_a", email="qa@edu.org")
    _register_and_login(client_b, username="quiz_user_b", email="qb@edu.org")

    # Create a custom subject + custom quiz for Student A
    subj = client_a.post(
        "/api/subjects",
        json={
            "name": "Corporate Finance",
            "description": "Valuation, cash flow, and capital budgeting.",
            "category": "Finance",
        },
    ).get_json()["data"]["subject"]

    quiz_res = client_a.post(
        "/api/quizzes",
        json={
            "subject_id": subj["id"],
            "title": "Time Value of Money Quiz",
            "description": "NPV and discounting fundamentals.",
            "difficulty": "beginner",
            "passing_score": 50,
            "questions": [
                {
                    "question_text": "What does NPV stand for?",
                    "option_a": "Net Present Value",
                    "option_b": "Nominal Price Variance",
                    "option_c": "Net Profit Volume",
                    "option_d": "New Portfolio Value",
                    "correct_option": "A",
                    "explanation": "NPV discounts future cash flows to present value.",
                },
                {
                    "question_text": "A higher discount rate causes present value to:",
                    "option_a": "Increase",
                    "option_b": "Decrease",
                    "option_c": "Stay constant",
                    "option_d": "Double",
                    "correct_option": "B",
                    "explanation": "Dividing by (1+r)^t shrinks present value as r rises.",
                },
            ],
        },
    )
    assert quiz_res.status_code == 201
    quiz_id = quiz_res.get_json()["data"]["quiz"]["id"]

    # Fetch quiz before submission: answers MUST NOT be exposed
    fetch_res = client_a.get(f"/api/quizzes/{quiz_id}")
    assert fetch_res.status_code == 200
    questions = fetch_res.get_json()["data"]["quiz"]["questions"]
    assert len(questions) == 2
    for q in questions:
        assert "correct_option" not in q
        assert "explanation" not in q

    # Submit 1 right, 1 wrong -> 50.0% (passed since passing_score=50)
    submit_res = client_a.post(
        f"/api/quizzes/{quiz_id}/submit",
        json={
            "answers": {
                str(questions[0]["id"]): "A",
                str(questions[1]["id"]): "A",
            },
            "time_taken_seconds": 95,
        },
    )
    assert submit_res.status_code == 201
    submit_data = submit_res.get_json()["data"]
    assert submit_data["attempt"]["score_percentage"] == 50.0
    assert submit_data["attempt"]["correct_count"] == 1
    assert submit_data["attempt"]["passed"] is True
    assert len(submit_data["review"]) == 2
    assert submit_data["review"][0]["correct_option"] == "A"

    attempt_id = submit_data["attempt"]["id"]
    # Student B cannot read Student A's attempt
    assert client_b.get(f"/api/quizzes/attempts/{attempt_id}").status_code == 403
    assert client_a.get(f"/api/quizzes/attempts/{attempt_id}").status_code == 200


def test_study_planner_crud_conflicts_and_ai_generation(app, client):
    """Verify study session CRUD, overlap prevention (409), and AI timetable generation."""
    _register_and_login(client, username="planner_stu", email="plan@edu.org")
    subjects = client.get("/api/subjects").get_json()["data"]["subjects"]
    subj_id = subjects[0]["id"]
    today_str = date.today().isoformat()

    # Create initial session 17:00-18:00
    s1 = client.post(
        "/api/planner/sessions",
        json={
            "subject_id": subj_id,
            "title": "Evening Focus Block",
            "scheduled_date": today_str,
            "start_time": "17:00",
            "duration_minutes": 60,
            "priority": "high",
        },
    )
    assert s1.status_code == 201
    s1_id = s1.get_json()["data"]["session"]["id"]

    # Overlapping session 17:30-18:30 must return 409 Conflict
    conflict = client.post(
        "/api/planner/sessions",
        json={
            "subject_id": subj_id,
            "title": "Overlapping Session",
            "scheduled_date": today_str,
            "start_time": "17:30",
            "duration_minutes": 60,
        },
    )
    assert conflict.status_code == 409

    # Complete the session and verify XP awarded
    upd = client.patch(f"/api/planner/sessions/{s1_id}", json={"status": "completed"})
    assert upd.status_code == 200
    assert upd.get_json()["data"]["xp_awarded"] == 20

    # Generate AI schedule for 3 days without conflicting with 17:00-18:00
    gen = client.post(
        "/api/planner/generate",
        json={"days": 3, "start_date": today_str, "preferred_start_hour": 17},
    )
    assert gen.status_code == 201
    gen_data = gen.get_json()["data"]
    assert gen_data["sessions_generated"] >= 4

    # Delete original session
    assert client.delete(f"/api/planner/sessions/{s1_id}").status_code == 200


def test_analytics_recommendations_and_learning_paths(app, client):
    """Verify analytics reports, ML vs rule-based recommendations, and adaptive paths."""
    client.post(
        "/api/auth/login",
        json={"identifier": "alex_morgan", "password": "Student@123"},
    )

    overview = client.get("/api/analytics/overview")
    assert overview.status_code == 200
    assert overview.get_json()["data"]["ml_metadata"]["trend_forecaster"] == "ml_linear_regression"

    subj_analytics = client.get("/api/analytics/subjects")
    assert subj_analytics.status_code == 200
    assert subj_analytics.get_json()["data"]["quiz_readiness"]["method"] == "ml_logistic_regression"

    report = client.get("/api/analytics/reports")
    assert report.status_code == 200
    rep_data = report.get_json()["data"]
    assert "strengths" in rep_data and "focus_areas" in rep_data

    # Refresh AI recommendations & dismiss one
    recs_res = client.post("/api/recommendations/generate", json={"limit": 5})
    assert recs_res.status_code == 200
    recs = recs_res.get_json()["data"]["recommendations"]
    assert len(recs) == 5
    assert all("source_method" in r for r in recs)

    rec_id = recs[0]["id"]
    dismiss_res = client.patch(f"/api/recommendations/{rec_id}", json={"is_dismissed": True})
    assert dismiss_res.status_code == 200
    assert dismiss_res.get_json()["data"]["recommendation"]["is_dismissed"] is True

    # Generate adaptive learning path & mark first step completed
    lp_res = client.post("/api/learning-paths/generate", json={"max_steps": 5})
    assert lp_res.status_code == 201
    lp = lp_res.get_json()["data"]["learning_path"]
    assert len(lp["steps"]) == 5

    paths_list = client.get("/api/learning-paths").get_json()["data"]["learning_paths"]
    path_id = paths_list[0]["id"]
    step_id = paths_list[0]["steps"][0]["id"]

    step_upd = client.patch(
        f"/api/learning-paths/{path_id}/steps/{step_id}",
        json={"status": "completed"},
    )
    assert step_upd.status_code == 200
    assert step_upd.get_json()["data"]["learning_path"]["completed_steps"] >= 1
