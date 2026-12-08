"""SQLAlchemy database instance, SQLite foreign key setup, and initialization helpers."""

from pathlib import Path
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import event, text
from sqlalchemy.engine import Engine

db = SQLAlchemy()


@event.listens_for(Engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, connection_record) -> None:
    """Ensure SQLite enforces foreign key constraints on every connection."""
    module_name = type(dbapi_connection).__module__
    if "sqlite3" in module_name:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.close()


def _ensure_sqlite_column_migrations() -> None:
    """Safely add newly introduced columns to existing SQLite tables without data loss."""
    if db.engine.dialect.name != "sqlite":
        return

    migrations = {
        "users": [
            (
                "educational_background",
                "VARCHAR(120) NOT NULL DEFAULT 'General'",
            ),
        ],
        "subjects": [
            ("owner_id", "INTEGER REFERENCES users(id) ON DELETE CASCADE"),
            ("course_id", "INTEGER REFERENCES courses(id) ON DELETE SET NULL"),
        ],
        "topics": [
            ("owner_id", "INTEGER REFERENCES users(id) ON DELETE CASCADE"),
        ],
        "quizzes": [
            ("owner_id", "INTEGER REFERENCES users(id) ON DELETE CASCADE"),
        ],
    }

    for table_name, columns in migrations.items():
        rows = db.session.execute(text(f"PRAGMA table_info({table_name});")).fetchall()
        existing_cols = {row[1] for row in rows}
        for col_name, col_def in columns:
            if col_name not in existing_cols:
                db.session.execute(
                    text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_def};")
                )
    db.session.commit()


def init_db(app: Flask, create_tables: bool = True) -> None:
    """Bind SQLAlchemy to the Flask app and optionally create database tables."""
    # Ensure the instance folder exists for file-backed SQLite databases.
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    db.init_app(app)

    if create_tables:
        # Import models before create_all so SQLAlchemy registers all tables.
        from backend import models  # noqa: F401

        with app.app_context():
            db.create_all()
            _ensure_sqlite_column_migrations()
