"""Subject, Topic, and TopicProgress models for curriculum & mastery tracking."""

from datetime import datetime, timezone
import json

from backend.database.db import db


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Course(db.Model):
    """Represents a custom or curated course spanning any educational stream."""

    __tablename__ = "courses"
    __table_args__ = (
        db.UniqueConstraint("owner_id", "slug", name="uq_course_owner_slug"),
    )

    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    title = db.Column(db.String(140), nullable=False)
    slug = db.Column(db.String(140), nullable=False, index=True)
    description = db.Column(db.Text, nullable=False, default="")
    educational_stream = db.Column(db.String(100), nullable=False, default="General")
    learning_goal = db.Column(db.String(255), nullable=False, default="")
    difficulty_level = db.Column(db.String(30), nullable=False, default="intermediate")
    accent_color = db.Column(db.String(30), nullable=False, default="#6366f1")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utc_now)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        onupdate=_utc_now,
    )

    # Relationships
    owner = db.relationship("User", back_populates="courses")
    subjects = db.relationship("Subject", back_populates="course")

    def to_dict(self, include_subjects: bool = False) -> dict:
        """Serialize course metadata."""
        data = {
            "id": self.id,
            "owner_id": self.owner_id,
            "is_custom": self.owner_id is not None,
            "title": self.title,
            "slug": self.slug,
            "description": self.description,
            "educational_stream": self.educational_stream,
            "learning_goal": self.learning_goal,
            "difficulty_level": self.difficulty_level,
            "accent_color": self.accent_color,
            "subject_count": len(self.subjects),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_subjects:
            data["subjects"] = [subj.to_dict() for subj in self.subjects]
        return data

    def __repr__(self) -> str:
        return f"<Course id={self.id} title={self.title!r}>"


class Subject(db.Model):
    """Represents a core or custom academic/professional subject area."""

    __tablename__ = "subjects"
    __table_args__ = (
        db.UniqueConstraint("owner_id", "slug", name="uq_subject_owner_slug"),
    )

    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    course_id = db.Column(
        db.Integer,
        db.ForeignKey("courses.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    name = db.Column(db.String(100), nullable=False, index=True)
    slug = db.Column(db.String(100), nullable=False, index=True)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(60), nullable=False, default="General")
    difficulty_level = db.Column(db.String(30), nullable=False, default="intermediate")
    icon = db.Column(db.String(50), nullable=False, default="book-open")
    accent_color = db.Column(db.String(30), nullable=False, default="#6366f1")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utc_now)

    # Relationships
    course = db.relationship("Course", back_populates="subjects")
    topics = db.relationship(
        "Topic",
        back_populates="subject",
        order_by="Topic.order_index",
        cascade="all, delete-orphan",
    )
    quizzes = db.relationship(
        "Quiz",
        back_populates="subject",
        cascade="all, delete-orphan",
    )

    def to_dict(self, include_topics: bool = False) -> dict:
        """Serialize subject data, optionally embedding ordered topics."""
        data = {
            "id": self.id,
            "owner_id": self.owner_id,
            "course_id": self.course_id,
            "course_title": self.course.title if self.course else None,
            "is_custom": self.owner_id is not None,
            "name": self.name,
            "slug": self.slug,
            "description": self.description,
            "category": self.category,
            "difficulty_level": self.difficulty_level,
            "icon": self.icon,
            "accent_color": self.accent_color,
            "topic_count": len(self.topics),
        }
        if include_topics:
            data["topics"] = [topic.to_dict() for topic in self.topics]
        return data

    def __repr__(self) -> str:
        return f"<Subject id={self.id} name={self.name!r}>"


class Topic(db.Model):
    """Represents an individual learning module inside a Subject."""

    __tablename__ = "topics"
    __table_args__ = (
        db.UniqueConstraint("subject_id", "slug", name="uq_topic_subject_slug"),
    )

    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    subject_id = db.Column(
        db.Integer,
        db.ForeignKey("subjects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title = db.Column(db.String(140), nullable=False)
    slug = db.Column(db.String(140), nullable=False)
    description = db.Column(db.Text, nullable=False)
    difficulty = db.Column(db.String(30), nullable=False, default="beginner")
    order_index = db.Column(db.Integer, nullable=False, default=1)
    estimated_minutes = db.Column(db.Integer, nullable=False, default=45)
    resource_summary = db.Column(db.Text, nullable=False, default="")
    key_concepts_json = db.Column(db.Text, nullable=False, default="[]")

    # Relationships
    subject = db.relationship("Subject", back_populates="topics")
    progress_records = db.relationship(
        "TopicProgress",
        back_populates="topic",
        cascade="all, delete-orphan",
    )
    quizzes = db.relationship("Quiz", back_populates="topic")

    @property
    def key_concepts(self) -> list[str]:
        """Decode stored JSON list of key concepts safely."""
        try:
            parsed = json.loads(self.key_concepts_json or "[]")
            return parsed if isinstance(parsed, list) else []
        except json.JSONDecodeError:
            return []

    @key_concepts.setter
    def key_concepts(self, concepts: list[str]) -> None:
        self.key_concepts_json = json.dumps(concepts or [])

    def to_dict(self) -> dict:
        """Serialize topic metadata."""
        return {
            "id": self.id,
            "owner_id": self.owner_id,
            "is_custom": self.owner_id is not None,
            "subject_id": self.subject_id,
            "subject_name": self.subject.name if self.subject else None,
            "title": self.title,
            "slug": self.slug,
            "description": self.description,
            "difficulty": self.difficulty,
            "order_index": self.order_index,
            "estimated_minutes": self.estimated_minutes,
            "resource_summary": self.resource_summary,
            "key_concepts": self.key_concepts,
        }

    def __repr__(self) -> str:
        return f"<Topic id={self.id} title={self.title!r}>"


class TopicProgress(db.Model):
    """Tracks an individual student's mastery and completion state per topic."""

    __tablename__ = "topic_progress"
    __table_args__ = (
        db.UniqueConstraint("user_id", "topic_id", name="uq_user_topic_progress"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    topic_id = db.Column(
        db.Integer,
        db.ForeignKey("topics.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status = db.Column(db.String(30), nullable=False, default="not_started")
    mastery_score = db.Column(db.Float, nullable=False, default=0.0)
    time_spent_minutes = db.Column(db.Integer, nullable=False, default=0)
    last_studied_at = db.Column(db.DateTime(timezone=True), default=_utc_now)
    completed_at = db.Column(db.DateTime(timezone=True), nullable=True)

    # Relationships
    user = db.relationship("User", back_populates="topic_progress")
    topic = db.relationship("Topic", back_populates="progress_records")

    def to_dict(self) -> dict:
        """Serialize topic mastery progress."""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "topic_id": self.topic_id,
            "topic_title": self.topic.title if self.topic else None,
            "subject_id": self.topic.subject_id if self.topic else None,
            "status": self.status,
            "mastery_score": round(self.mastery_score, 1),
            "time_spent_minutes": self.time_spent_minutes,
            "last_studied_at": (
                self.last_studied_at.isoformat() if self.last_studied_at else None
            ),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }

    def __repr__(self) -> str:
        return (
            f"<TopicProgress user_id={self.user_id} topic_id={self.topic_id} "
            f"mastery={self.mastery_score}>"
        )
