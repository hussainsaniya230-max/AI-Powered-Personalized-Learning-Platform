"""Quiz, Question, and QuizAttempt models for interactive assessments."""

from datetime import datetime, timezone
import json

from backend.database.db import db


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Quiz(db.Model):
    """Represents a timed, scored assessment linked to a subject and optional topic."""

    __tablename__ = "quizzes"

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
    topic_id = db.Column(
        db.Integer,
        db.ForeignKey("topics.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    title = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, nullable=False)
    difficulty = db.Column(db.String(30), nullable=False, default="intermediate")
    time_limit_minutes = db.Column(db.Integer, nullable=False, default=15)
    passing_score = db.Column(db.Float, nullable=False, default=70.0)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utc_now)

    # Relationships
    subject = db.relationship("Subject", back_populates="quizzes")
    topic = db.relationship("Topic", back_populates="quizzes")
    questions = db.relationship(
        "Question",
        back_populates="quiz",
        order_by="Question.order_index",
        cascade="all, delete-orphan",
    )
    attempts = db.relationship(
        "QuizAttempt",
        back_populates="quiz",
        cascade="all, delete-orphan",
    )

    def to_dict(self, include_questions: bool = False, include_answers: bool = False) -> dict:
        """Serialize quiz metadata and optionally its ordered questions."""
        data = {
            "id": self.id,
            "owner_id": self.owner_id,
            "is_custom": self.owner_id is not None,
            "subject_id": self.subject_id,
            "subject_name": self.subject.name if self.subject else None,
            "topic_id": self.topic_id,
            "topic_title": self.topic.title if self.topic else None,
            "title": self.title,
            "description": self.description,
            "difficulty": self.difficulty,
            "time_limit_minutes": self.time_limit_minutes,
            "passing_score": self.passing_score,
            "question_count": len(self.questions),
            "is_active": self.is_active,
        }
        if include_questions:
            data["questions"] = [
                q.to_dict(include_answer=include_answers) for q in self.questions
            ]
        return data

    def __repr__(self) -> str:
        return f"<Quiz id={self.id} title={self.title!r}>"


class Question(db.Model):
    """Represents a multiple-choice question belonging to a Quiz."""

    __tablename__ = "questions"

    id = db.Column(db.Integer, primary_key=True)
    quiz_id = db.Column(
        db.Integer,
        db.ForeignKey("quizzes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    topic_id = db.Column(
        db.Integer,
        db.ForeignKey("topics.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    question_text = db.Column(db.Text, nullable=False)
    option_a = db.Column(db.String(255), nullable=False)
    option_b = db.Column(db.String(255), nullable=False)
    option_c = db.Column(db.String(255), nullable=False)
    option_d = db.Column(db.String(255), nullable=False)
    correct_option = db.Column(db.String(1), nullable=False)  # A, B, C, or D
    explanation = db.Column(db.Text, nullable=False, default="")
    difficulty_weight = db.Column(db.Float, nullable=False, default=1.0)
    order_index = db.Column(db.Integer, nullable=False, default=1)

    # Relationships
    quiz = db.relationship("Quiz", back_populates="questions")
    topic = db.relationship("Topic")

    def to_dict(self, include_answer: bool = False) -> dict:
        """Serialize question; hide answer key during active quiz taking."""
        data = {
            "id": self.id,
            "quiz_id": self.quiz_id,
            "topic_id": self.topic_id,
            "question_text": self.question_text,
            "options": {
                "A": self.option_a,
                "B": self.option_b,
                "C": self.option_c,
                "D": self.option_d,
            },
            "difficulty_weight": self.difficulty_weight,
            "order_index": self.order_index,
        }
        if include_answer:
            data["correct_option"] = self.correct_option
            data["explanation"] = self.explanation
        return data

    def __repr__(self) -> str:
        return f"<Question id={self.id} quiz_id={self.quiz_id}>"


class QuizAttempt(db.Model):
    """Stores a completed student quiz attempt, score, timing, and answer details."""

    __tablename__ = "quiz_attempts"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    quiz_id = db.Column(
        db.Integer,
        db.ForeignKey("quizzes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    score_percentage = db.Column(db.Float, nullable=False)
    correct_count = db.Column(db.Integer, nullable=False)
    total_questions = db.Column(db.Integer, nullable=False)
    time_taken_seconds = db.Column(db.Integer, nullable=False, default=0)
    passed = db.Column(db.Boolean, nullable=False, default=False)
    xp_earned = db.Column(db.Integer, nullable=False, default=0)
    answers_json = db.Column(db.Text, nullable=False, default="{}")
    completed_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        index=True,
    )

    # Relationships
    user = db.relationship("User", back_populates="quiz_attempts")
    quiz = db.relationship("Quiz", back_populates="attempts")

    @property
    def answers(self) -> dict:
        """Decode stored per-question answer breakdown JSON safely."""
        try:
            parsed = json.loads(self.answers_json or "{}")
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}

    @answers.setter
    def answers(self, value: dict) -> None:
        self.answers_json = json.dumps(value or {})

    def to_dict(self) -> dict:
        """Serialize quiz attempt summary."""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "quiz_id": self.quiz_id,
            "quiz_title": self.quiz.title if self.quiz else None,
            "subject_id": self.quiz.subject_id if self.quiz else None,
            "subject_name": (
                self.quiz.subject.name if self.quiz and self.quiz.subject else None
            ),
            "score_percentage": round(self.score_percentage, 1),
            "correct_count": self.correct_count,
            "total_questions": self.total_questions,
            "time_taken_seconds": self.time_taken_seconds,
            "passed": self.passed,
            "xp_earned": self.xp_earned,
            "answers": self.answers,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }

    def __repr__(self) -> str:
        return (
            f"<QuizAttempt id={self.id} user_id={self.user_id} "
            f"quiz_id={self.quiz_id} score={self.score_percentage}>"
        )
