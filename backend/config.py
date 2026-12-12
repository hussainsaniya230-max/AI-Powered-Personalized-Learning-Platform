"""Application configuration classes for development, testing, and production."""

from datetime import timedelta
import os
from pathlib import Path
from dotenv import load_dotenv

# Resolve project directories reliably regardless of the current working directory.
BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent
INSTANCE_DIR = PROJECT_ROOT / "instance"

# Load environment variables from .env if present in project root.
load_dotenv(PROJECT_ROOT / ".env")


def _resolve_database_uri(default_path: Path) -> str:
    """Return a normalized SQLAlchemy database URI."""
    env_url = os.getenv("DATABASE_URL")
    if not env_url:
        return f"sqlite:///{default_path.as_posix()}"
    return env_url


class Config:
    """Base configuration shared across all environments."""

    SECRET_KEY = os.getenv("SECRET_KEY", "dev-lumina-ai-secret-key-change-in-prod")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_DATABASE_URI = _resolve_database_uri(INSTANCE_DIR / "learning_platform.db")

    # Session & security settings
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = False
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)

    # Application metadata
    APP_NAME = "SkillNest — Personalized Learning Platform"
    ITEMS_PER_PAGE = 12


class DevelopmentConfig(Config):
    """Local development configuration."""

    DEBUG = True


class TestingConfig(Config):
    """Automated testing configuration using an isolated in-memory SQLite DB."""

    TESTING = True
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SECRET_KEY = "test-secret-key"


class ProductionConfig(Config):
    """Production configuration enforcing secure session cookies."""

    DEBUG = False
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "true").lower() == "true"


config_by_name = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
    "default": DevelopmentConfig,
}
