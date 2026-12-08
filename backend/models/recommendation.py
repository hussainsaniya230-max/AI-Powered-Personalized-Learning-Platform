"""Recommendation model for persisted AI-generated learning suggestions."""

from datetime import datetime, timezone

from backend.database.db import db


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Recommendation(db.Model):
    """Stores an actionable AI learning recommendation tailored to a student."""

    __tablename__ = "recommendations"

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
    topic_id = db.Column(
        db.Integer,
        db.ForeignKey("topics.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    recommendation_type = db.Column(
        db.String(40), nullable=False, default="weak_topic"
    )  # weak_topic / next_step / revision / study_schedule / challenge
    title = db.Column(db.String(160), nullable=False)
    message = db.Column(db.Text, nullable=False)
    confidence_score = db.Column(db.Float, nullable=False, default=0.85)
    priority_score = db.Column(db.Float, nullable=False, default=0.5)
    is_dismissed = db.Column(db.Boolean, nullable=False, default=False)
    is_completed = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utc_now)

    # Relationships
    user = db.relationship("User", back_populates="recommendations")
    subject = db.relationship("Subject")
    topic = db.relationship("Topic")

    def to_dict(self) -> dict:
        """Serialize recommendation for dashboard and analytics views."""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "subject_id": self.subject_id,
            "subject_name": self.subject.name if self.subject else None,
            "topic_id": self.topic_id,
            "topic_title": self.topic.title if self.topic else None,
            "recommendation_type": self.recommendation_type,
            "title": self.title,
            "message": self.message,
            "confidence_score": round(self.confidence_score, 2),
            "priority_score": round(self.priority_score, 2),
            "is_dismissed": self.is_dismissed,
            "is_completed": self.is_completed,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self) -> str:
        return (
            f"<Recommendation id={self.id} type={self.recommendation_type!r} "
            f"user_id={self.user_id}>"
        )
