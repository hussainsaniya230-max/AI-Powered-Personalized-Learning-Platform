"""Integration tests for HTML page routes, auth redirects, templates, and static assets."""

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
    """Flask test client."""
    return app.test_client()


def test_guest_redirects_and_auth_pages(client):
    """Verify unauthenticated HTML requests redirect to /login and auth pages render."""
    root = client.get("/", follow_redirects=False)
    assert root.status_code == 302
    assert "/login" in root.headers["Location"]

    protected_paths = [
        "/dashboard",
        "/courses",
        "/quizzes",
        "/planner",
        "/analytics",
        "/learning-paths",
        "/profile",
    ]
    for path in protected_paths:
        res = client.get(path, follow_redirects=False)
        assert res.status_code == 302
        assert "/login" in res.headers["Location"]

    login_html = client.get("/login")
    assert login_html.status_code == 200
    assert b'id="login-form"' in login_html.data
    assert b"theme-toggle-btn" in login_html.data
    assert b"alex_morgan" not in login_html.data
    assert b"Alex Morgan" not in login_html.data

    register_html = client.get("/register")
    assert register_html.status_code == 200
    assert b'id="register-form"' in register_html.data
    assert b"educational_background" in register_html.data


def test_authenticated_pages_and_static_assets(client):
    """Verify all 7 SaaS pages and static CSS/JS assets load cleanly when authenticated."""
    login_res = client.post(
        "/api/auth/login",
        json={"identifier": "alex_morgan", "password": "Student@123"},
    )
    assert login_res.status_code == 200

    # Authenticated root redirects to /dashboard
    root = client.get("/", follow_redirects=False)
    assert root.status_code == 302
    assert "/dashboard" in root.headers["Location"]

    page_expectations = [
        ("/dashboard", b"dash-subject-chart", b"js/pages/dashboard.js"),
        ("/courses", b"courses-grid", b"js/pages/courses.js"),
        ("/quizzes", b"quizzes-grid", b"js/pages/quizzes.js"),
        ("/planner", b"planner-sessions-grid", b"js/pages/planner.js"),
        ("/analytics", b"analytics-radar-chart", b"js/pages/analytics.js"),
        ("/learning-paths", b"learning-paths-container", b"js/pages/learning_paths.js"),
        ("/profile", b"profile-form", b"js/pages/profile.js"),
    ]
    for path, marker_a, marker_b in page_expectations:
        res = client.get(path)
        assert res.status_code == 200
        assert marker_a in res.data
        assert marker_b in res.data
        assert b"Alex Morgan" in res.data
        assert b"theme-toggle-btn" in res.data

    # Static assets served cleanly
    static_files = [
        "/static/css/theme.css",
        "/static/css/main.css",
        "/static/css/components.css",
        "/static/js/theme.js",
        "/static/js/ui.js",
        "/static/js/charts.js",
        "/static/js/pages/dashboard.js",
    ]
    for asset_path in static_files:
        asset_res = client.get(asset_path)
        assert asset_res.status_code == 200
        asset_res.close()


def test_404_page_vs_api_404_json(client):
    """Verify HTML 404 renders error page while /api/* 404 returns JSON."""
    html_404 = client.get("/non-existent-page")
    assert html_404.status_code == 404
    assert b"Page Not Found" in html_404.data

    api_404 = client.get("/api/non-existent-endpoint")
    assert api_404.status_code == 404
    assert api_404.get_json()["status"] == 404


def test_two_users_dashboard_profile_and_data_separation(app):
    """Verify two different students see only their own names, profiles, courses, quizzes, and stats."""
    client_one = app.test_client()
    client_two = app.test_client()

    # Register User 1: Elena Vance (Law)
    reg_one = client_one.post(
        "/api/auth/register",
        json={
            "full_name": "Elena Vance",
            "username": "elena_law",
            "email": "elena@law.edu",
            "password": "ElenaPass#2026",
            "educational_background": "Constitutional Law",
            "learning_goal": "Master Contract and Constitutional Law case studies",
            "daily_study_hours": 3.0,
        },
    )
    assert reg_one.status_code == 201

    # Register User 2: Marcus Cole (Architecture)
    reg_two = client_two.post(
        "/api/auth/register",
        json={
            "full_name": "Marcus Cole",
            "username": "marcus_arch",
            "email": "marcus@arch.edu",
            "password": "MarcusPass#2026",
            "educational_background": "Urban Architecture",
            "learning_goal": "Design sustainable structural systems",
            "daily_study_hours": 4.0,
        },
    )
    assert reg_two.status_code == 201

    # User 1 creates private course, subject, topic, progress, and study session
    c1 = client_one.post(
        "/api/courses",
        json={"title": "Comparative Constitutional Law", "educational_stream": "Law"},
    ).get_json()["data"]["course"]
    s1 = client_one.post(
        "/api/subjects",
        json={
            "course_id": c1["id"],
            "name": "Judicial Review",
            "description": "Precedents and statutory interpretation.",
            "category": "Law",
        },
    ).get_json()["data"]["subject"]
    t1 = client_one.post(
        "/api/topics",
        json={
            "subject_id": s1["id"],
            "title": "Separation of Powers",
            "description": "Executive, legislative, and judicial balance.",
        },
    ).get_json()["data"]["topic"]
    client_one.post(
        f"/api/topics/{t1['id']}/progress",
        json={"status": "completed", "mastery_score": 95, "time_spent_minutes": 90},
    )

    # User 2 takes a seeded quiz (0 courses created) and stays separate
    quizzes_two = client_two.get("/api/quizzes").get_json()["data"]["quizzes"]
    q2 = client_two.get(f"/api/quizzes/{quizzes_two[0]['id']}").get_json()["data"]["quiz"]
    first_qid = str(q2["questions"][0]["id"])
    client_two.post(
        f"/api/quizzes/{q2['id']}/submit",
        json={"answers": {first_qid: "A"}, "time_taken_seconds": 60},
    )

    # Verify HTML Dashboard & Profile display ONLY each user's own name (never Alex Morgan or peer)
    dash_html_1 = client_one.get("/dashboard")
    assert dash_html_1.status_code == 200
    assert b"Elena Vance" in dash_html_1.data
    assert b"Marcus Cole" not in dash_html_1.data
    assert b"Alex Morgan" not in dash_html_1.data
    assert "no-store" in dash_html_1.headers.get("Cache-Control", "")

    dash_html_2 = client_two.get("/dashboard")
    assert dash_html_2.status_code == 200
    assert b"Marcus Cole" in dash_html_2.data
    assert b"Elena Vance" not in dash_html_2.data
    assert b"Alex Morgan" not in dash_html_2.data

    prof_html_1 = client_one.get("/profile")
    assert b"elena_law" in prof_html_1.data
    assert b"marcus_arch" not in prof_html_1.data

    prof_html_2 = client_two.get("/profile")
    assert b"marcus_arch" in prof_html_2.data
    assert b"elena_law" not in prof_html_2.data

    # Verify JSON API dashboard statistics, courses, attempts, study hours, and progress are isolated
    dash_api_1 = client_one.get("/api/dashboard").get_json()["data"]
    assert dash_api_1["user"]["full_name"] == "Elena Vance"
    assert dash_api_1["stats"]["total_attempts"] == 0
    assert dash_api_1["stats"]["completed_topics_count"] == 1
    assert dash_api_1["stats"]["study_hours_logged"] == 1.5
    assert dash_api_1["stats"]["total_xp"] == 40

    dash_api_2 = client_two.get("/api/dashboard").get_json()["data"]
    assert dash_api_2["user"]["full_name"] == "Marcus Cole"
    assert dash_api_2["stats"]["total_attempts"] == 1
    assert len(dash_api_2["recent_attempts"]) == 1

    # Verify User 2 cannot see User 1's custom course or subject
    courses_two = client_two.get("/api/courses").get_json()["data"]["courses"]
    assert all(c["id"] != c1["id"] for c in courses_two)
    subjects_two = client_two.get("/api/subjects").get_json()["data"]["subjects"]
    assert all(s["id"] != s1["id"] for s in subjects_two)

