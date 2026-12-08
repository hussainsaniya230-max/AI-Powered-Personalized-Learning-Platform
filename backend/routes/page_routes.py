"""HTML page routes blueprint serving the Jinja2 SaaS frontend."""

from flask import Blueprint, g, redirect, render_template, url_for

from backend.utils.auth import get_current_user, login_required

page_bp = Blueprint("pages", __name__)


@page_bp.route("/", methods=["GET"])
def index():
    """Redirect authenticated users to dashboard and guests to login."""
    if get_current_user() is not None:
        return redirect(url_for("pages.dashboard_page"))
    return redirect(url_for("pages.login_page"))


@page_bp.route("/login", methods=["GET"])
def login_page():
    """Render student login page (or redirect if already signed in)."""
    if get_current_user() is not None:
        return redirect(url_for("pages.dashboard_page"))
    return render_template("auth/login.html", active_page="login")


@page_bp.route("/register", methods=["GET"])
def register_page():
    """Render student registration page (or redirect if already signed in)."""
    if get_current_user() is not None:
        return redirect(url_for("pages.dashboard_page"))
    return render_template("auth/register.html", active_page="register")


@page_bp.route("/dashboard", methods=["GET"])
@login_required
def dashboard_page():
    """Render personalized student dashboard."""
    return render_template(
        "pages/dashboard.html", active_page="dashboard", user=g.current_user
    )


@page_bp.route("/courses", methods=["GET"])
@login_required
def courses_page():
    """Render custom courses, subjects, and topics management hub."""
    return render_template(
        "pages/courses.html", active_page="courses", user=g.current_user
    )


@page_bp.route("/quizzes", methods=["GET"])
@login_required
def quizzes_page():
    """Render interactive quizzes, runner, and attempt history page."""
    return render_template(
        "pages/quizzes.html", active_page="quizzes", user=g.current_user
    )


@page_bp.route("/planner", methods=["GET"])
@login_required
def planner_page():
    """Render smart study planner and AI timetable page."""
    return render_template(
        "pages/planner.html", active_page="planner", user=g.current_user
    )


@page_bp.route("/analytics", methods=["GET"])
@login_required
def analytics_page():
    """Render learning analytics, Chart.js visualizations, and performance reports."""
    return render_template(
        "pages/analytics.html", active_page="analytics", user=g.current_user
    )


@page_bp.route("/learning-paths", methods=["GET"])
@login_required
def learning_paths_page():
    """Render personalized adaptive learning paths and AI recommendations page."""
    return render_template(
        "pages/learning_paths.html", active_page="learning_paths", user=g.current_user
    )


@page_bp.route("/profile", methods=["GET"])
@login_required
def profile_page():
    """Render student profile, educational background, and learning goal settings."""
    return render_template(
        "pages/profile.html", active_page="profile", user=g.current_user
    )
