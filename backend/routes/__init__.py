"""Flask route blueprints package and registration helper."""

from flask import Flask

from backend.routes.analytics_routes import analytics_bp
from backend.routes.auth_routes import auth_bp
from backend.routes.curriculum_routes import curriculum_bp
from backend.routes.dashboard_routes import dashboard_bp
from backend.routes.page_routes import page_bp
from backend.routes.planner_routes import planner_bp
from backend.routes.quiz_routes import quiz_bp


def register_blueprints(app: Flask) -> None:
    """Register all modular API and HTML page blueprints onto the Flask application."""
    app.register_blueprint(page_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(curriculum_bp)
    app.register_blueprint(quiz_bp)
    app.register_blueprint(planner_bp)
    app.register_blueprint(analytics_bp)


__all__ = [
    "page_bp",
    "auth_bp",
    "dashboard_bp",
    "curriculum_bp",
    "quiz_bp",
    "planner_bp",
    "analytics_bp",
    "register_blueprints",
]
