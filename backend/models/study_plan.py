"""StudySession, LearningPath, and LearningPathStep models for planning."""

from datetime import datetime, timezone

from backend.database.db import db


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class StudySession(db.Model):
    """Represents a scheduled or AI-recommended study block in the student's timetable."""

    __tablename__ = "study_sessions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    subject_id = db.Column(
        db.Integer,
        db.ForeignKey("subjects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    topic_id = db.Column(
        db.Integer,
        db.ForeignKey("topics.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    title = db.Column(db.String(160), nullable=False)
    notes = db.Column(db.Text, nullable=False, default="")
    scheduled_date = db.Column(db.Date, nullable=False, index=True)
    start_time = db.Column(db.String(5), nullable=False, default="09:00")  # HH:MM
    end_time = db.Column(db.String(5), nullable=False, default="10:00")  # HH:MM
    duration_minutes = db.Column(db.Integer, nullable=False, default=60)
    priority = db.Column(db.String(20), nullable=False, default="medium")  # high/medium/low
    status = db.Column(
        db.String(20), nullable=False, default="planned"
    )  # planned/in_progress/completed/missed
    is_ai_suggested = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utc_now)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        onupdate=_utc_now,
    )

    # Relationships
    user = db.relationship("User", back_populates="study_sessions")
    subject = db.relationship("Subject")
    topic = db.relationship("Topic")

    def to_dict(self) -> dict:
        """Serialize study session details for timetable rendering."""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "subject_id": self.subject_id,
            "subject_name": self.subject.name if self.subject else None,
            "accent_color": self.subject.accent_color if self.subject else "#6366f1",
            "topic_id": self.topic_id,
            "topic_title": self.topic.title if self.topic else None,
            "title": self.title,
            "notes": self.notes,
            "scheduled_date": self.scheduled_date.isoformat() if self.scheduled_date else None,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "duration_minutes": self.duration_minutes,
            "priority": self.priority,
            "status": self.status,
            "is_ai_suggested": self.is_ai_suggested,
        }

    def __repr__(self) -> str:
        return f"<StudySession id={self.id} title={self.title!r} date={self.scheduled_date}>"


class LearningPath(db.Model):
    """Represents a personalized, ordered sequence of learning milestones for a student."""

    __tablename__ = "learning_paths"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    subject_id = db.Column(
        db.Integer,
        db.ForeignKey("subjects.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    title = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    is_ai_generated = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utc_now)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        onupdate=_utc_now,
    )

    # Relationships
    user = db.relationship("User", back_populates="learning_paths")
    subject = db.relationship("Subject")
    steps = db.relationship(
        "LearningPathStep",
        back_populates="learning_path",
        order_by="LearningPathStep.step_order",
        cascade="all, delete-orphan",
    )

    def to_dict(self) -> dict:
        """Serialize learning path and its ordered steps."""
        total_steps = len(self.steps)
        completed_steps = sum(1 for step in self.steps if step.status == "completed")
        completion_pct = round((completed_steps / total_steps) * 100, 1) if total_steps else 0.0
        return {
            "id": self.id,
            "user_id": self.user_id,
            "subject_id": self.subject_id,
            "subject_name": self.subject.name if self.subject else "All Subjects",
            "title": self.title,
            "description": self.description,
            "is_ai_generated": self.is_ai_generated,
            "completion_percentage": completion_pct,
            "total_steps": total_steps,
            "completed_steps": completed_steps,
            "steps": [step.to_dict() for step in self.steps],
        }

    def __repr__(self) -> str:
        return f"<LearningPath id={self.id} title={self.title!r}>"


class LearningPathStep(db.Model):
    """Represents a single ordered topic milestone within a LearningPath."""

    __tablename__ = "learning_path_steps"

    id = db.Column(db.Integer, primary_key=True)
    learning_path_id = db.Column(
        db.Integer,
        db.ForeignKey("learning_paths.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    topic_id = db.Column(
        db.Integer,
        db.ForeignKey("topics.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    step_order = db.Column(db.Integer, nullable=False, default=1)
    priority_label = db.Column(db.String(20), nullable=False, default="medium")
    status = db.Column(
        db.String(30), nullable=False, default="recommended"
    )  # recommended/in_progress/completed
    ai_reason = db.Column(db.String(255), nullable=False, default="")

    # Relationships
    learning_path = db.relationship("LearningPath", back_populates="steps")
    topic = db.relationship("Topic")

    def to_dict(self) -> dict:
        """Serialize learning path milestone step."""
        return {
            "id": self.id,
            "learning_path_id": self.learning_path_id,
            "topic_id": self.topic_id,
            "topic_title": self.topic.title if self.topic else None,
            "subject_id": self.topic.subject_id if self.topic else None,
            "subject_name": (
                self.topic.subject.name if self.topic and self.topic.subject else None
            ),
            "difficulty": self.topic.difficulty if self.topic else None,
            "estimated_minutes": self.topic.estimated_minutes if self.topic else 45,
            "step_order": self.step_order,
            "priority_label": self.priority_label,
            "status": self.status,
            "ai_reason": self.ai_reason,
        }

    def __repr__(self) -> str:
        return (
            f"<LearningPathStep id={self.id} path_id={self.learning_path_id} "
            f"order={self.step_order}>"
        )
