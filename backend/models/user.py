"""User model for authentication, student profile, and gamified progress."""

from datetime import datetime, timezone
from werkzeug.security import check_password_hash, generate_password_hash

from backend.database.db import db


def _utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class User(db.Model):
    """Represents a registered student or administrator account."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    username = db.Column(db.String(60), unique=True, nullable=False, index=True)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(30), nullable=False, default="student")

    # Personalized learning preferences
    educational_background = db.Column(db.String(120), nullable=False, default="General")
    learning_goal = db.Column(
        db.String(255),
        nullable=False,
        default="Master core concepts and improve weekly quiz consistency",
    )
    daily_study_hours = db.Column(db.Float, nullable=False, default=2.0)
    preferred_difficulty = db.Column(db.String(30), nullable=False, default="intermediate")
    avatar_color = db.Column(db.String(30), nullable=False, default="#6366f1")

    # Engagement & progress counters
    streak_days = db.Column(db.Integer, nullable=False, default=1)
    total_xp = db.Column(db.Integer, nullable=False, default=0)
    last_active_at = db.Column(db.DateTime(timezone=True), default=_utc_now)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utc_now)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        onupdate=_utc_now,
    )

    # Relationships
    topic_progress = db.relationship(
        "TopicProgress",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )
    quiz_attempts = db.relationship(
        "QuizAttempt",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )
    study_sessions = db.relationship(
        "StudySession",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )
    learning_paths = db.relationship(
        "LearningPath",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )
    recommendations = db.relationship(
        "Recommendation",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )
    courses = db.relationship(
        "Course",
        back_populates="owner",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )

    def set_password(self, raw_password: str) -> None:
        """Hash and store a plaintext password securely."""
        if not raw_password or len(raw_password) < 6:
            raise ValueError("Password must be at least 6 characters long.")
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        """Verify a plaintext password against the stored hash."""
        if not raw_password or not self.password_hash:
            return False
        return check_password_hash(self.password_hash, raw_password)

    def to_dict(self) -> dict:
        """Serialize safe user profile fields for API responses."""
        return {
            "id": self.id,
            "full_name": self.full_name,
            "username": self.username,
            "email": self.email,
            "role": self.role,
            "educational_background": self.educational_background,
            "learning_goal": self.learning_goal,
            "daily_study_hours": self.daily_study_hours,
            "preferred_difficulty": self.preferred_difficulty,
            "avatar_color": self.avatar_color,
            "streak_days": self.streak_days,
            "total_xp": self.total_xp,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self) -> str:
        return f"<User id={self.id} username={self.username!r}>"
