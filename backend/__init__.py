"""Flask application factory for the AI-Powered Personalized Learning Platform."""

import os
from pathlib import Path
from flask import Flask, jsonify, render_template, request
from sqlalchemy import text

from backend.config import config_by_name
from backend.database.db import db, init_db


def create_app(config_name: str | None = None, auto_seed: bool | None = None) -> Flask:
    """Create, configure, and initialize the Flask application instance."""
    resolved_env = config_name or os.getenv("FLASK_ENV", "default")
    config_cls = config_by_name.get(resolved_env, config_by_name["default"])

    project_root = Path(__file__).resolve().parent.parent
    template_dir = project_root / "frontend" / "templates"
    static_dir = project_root / "frontend" / "static"
    instance_dir = project_root / "instance"

    app = Flask(
        __name__,
        instance_path=str(instance_dir),
        template_folder=str(template_dir),
        static_folder=str(static_dir),
        static_url_path="/static",
    )
    app.config.from_object(config_cls)

    # Initialize SQLite database & create schema tables
    init_db(app, create_tables=True)

    # Seed initial curriculum and demo data automatically in non-testing environments
    should_seed = (not app.config.get("TESTING", False)) if auto_seed is None else auto_seed
    if should_seed:
        from backend.database.seed import seed_database, sync_curriculum_topics
        from backend.models import Subject

        with app.app_context():
            if Subject.query.first() is None:
                seed_database(include_demo_user=True)
            else:
                sync_curriculum_topics(commit=True)

    from backend.routes import register_blueprints

    register_blueprints(app)
    _register_core_routes(app)
    _register_cli_commands(app)
    _register_error_handlers(app)

    @app.after_request
    def _prevent_authenticated_caching(response):
        """Prevent browsers from caching private student HTML or API responses."""
        if not request.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"
        return response

    return app


def _register_core_routes(app: Flask) -> None:
    """Register foundational system routes such as health checks."""

    @app.route("/api/health", methods=["GET"])
    def health_check():
        """Verify application and SQLite database connectivity."""
        db.session.execute(text("SELECT 1"))
        return jsonify(
            {
                "status": "ok",
                "app": app.config.get("APP_NAME", "SkillNest — Personalized Learning Platform"),
                "database": "connected",
            }
        ), 200


def _register_cli_commands(app: Flask) -> None:
    """Register helper Flask CLI commands for database seeding."""

    @app.cli.command("seed-db")
    def seed_db_command() -> None:
        """Populate initial subjects, topics, quizzes, and demo student data."""
        from backend.database.seed import seed_database

        summary = seed_database(include_demo_user=True)
        print(f"Database seeded successfully: {summary}")


def _register_error_handlers(app: Flask) -> None:
    """Register consistent JSON error responses for API endpoints."""

    @app.errorhandler(404)
    def handle_not_found(error):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Resource not found", "status": 404}), 404
        return render_template("pages/404.html"), 404

    @app.errorhandler(500)
    def handle_server_error(error):
        db.session.rollback()
        return jsonify({"error": "Internal server error", "status": 500}), 500
