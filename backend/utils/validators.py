"""Input validation helpers and custom exceptions for backend and AI/ML modules."""

from datetime import date, datetime
import re
from typing import Any


EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
USERNAME_REGEX = re.compile(r"^[A-Za-z0-9_]{3,40}$")
TIME_HHMM_REGEX = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")

VALID_DIFFICULTIES = {"beginner", "intermediate", "advanced"}
VALID_PRIORITIES = {"high", "medium", "low"}
VALID_SESSION_STATUSES = {"planned", "in_progress", "completed", "missed"}


class ValidationError(ValueError):
    """Raised when user or API input fails validation rules."""

    def __init__(self, message: str, field: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.field = field

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"error": self.message}
        if self.field:
            payload["field"] = self.field
        return payload


def validate_positive_int(value: Any, field: str = "id") -> int:
    """Validate that a value can be parsed as a strictly positive integer."""
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{field} must be a valid integer.", field=field) from exc
    if parsed <= 0:
        raise ValidationError(f"{field} must be greater than zero.", field=field)
    return parsed


def validate_non_empty_string(
    value: Any, field: str, min_length: int = 1, max_length: int = 255
) -> str:
    """Validate and trim a required string within length bounds."""
    if not isinstance(value, str):
        raise ValidationError(f"{field} must be a text string.", field=field)
    cleaned = value.strip()
    if len(cleaned) < min_length:
        raise ValidationError(
            f"{field} must be at least {min_length} character(s) long.", field=field
        )
    if len(cleaned) > max_length:
        raise ValidationError(
            f"{field} must be at most {max_length} characters long.", field=field
        )
    return cleaned


def validate_email(email: Any) -> str:
    """Validate email address format and normalize to lowercase."""
    cleaned = validate_non_empty_string(email, field="email", min_length=5, max_length=150)
    normalized = cleaned.lower()
    if not EMAIL_REGEX.match(normalized):
        raise ValidationError("Please provide a valid email address.", field="email")
    return normalized


def validate_username(username: Any) -> str:
    """Validate username characters and length."""
    cleaned = validate_non_empty_string(
        username, field="username", min_length=3, max_length=40
    )
    if not USERNAME_REGEX.match(cleaned):
        raise ValidationError(
            "Username may only contain letters, numbers, and underscores (3-40 chars).",
            field="username",
        )
    return cleaned


def validate_password(password: Any) -> str:
    """Enforce baseline password complexity requirements."""
    if not isinstance(password, str) or len(password) < 6:
        raise ValidationError(
            "Password must be at least 6 characters long.", field="password"
        )
    if len(password) > 128:
        raise ValidationError(
            "Password must be at most 128 characters long.", field="password"
        )
    return password


def validate_daily_study_hours(hours: Any) -> float:
    """Validate daily study hours between 0.5 and 12.0 hours."""
    try:
        parsed = float(hours)
    except (TypeError, ValueError) as exc:
        raise ValidationError(
            "daily_study_hours must be a valid number.", field="daily_study_hours"
        ) from exc
    if parsed < 0.5 or parsed > 12.0:
        raise ValidationError(
            "daily_study_hours must be between 0.5 and 12.0 hours.",
            field="daily_study_hours",
        )
    return round(parsed, 2)


def validate_choice(value: Any, allowed: set[str], field: str) -> str:
    """Validate a string choice against an allowed lowercase vocabulary."""
    if not isinstance(value, str):
        raise ValidationError(f"{field} must be a string.", field=field)
    normalized = value.strip().lower()
    if normalized not in allowed:
        opts = ", ".join(sorted(allowed))
        raise ValidationError(f"{field} must be one of: {opts}.", field=field)
    return normalized


def validate_iso_date(value: Any, field: str = "scheduled_date") -> date:
    """Parse an ISO YYYY-MM-DD date string or return an existing date object."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        raise ValidationError(
            f"{field} must be a YYYY-MM-DD date string.", field=field
        )
    try:
        return date.fromisoformat(value.strip())
    except ValueError as exc:
        raise ValidationError(
            f"{field} must follow YYYY-MM-DD format.", field=field
        ) from exc


def validate_time_hhmm(value: Any, field: str = "start_time") -> str:
    """Validate 24-hour HH:MM time strings."""
    if not isinstance(value, str) or not TIME_HHMM_REGEX.match(value.strip()):
        raise ValidationError(
            f"{field} must be a valid 24-hour HH:MM time (e.g., 17:30).", field=field
        )
    return value.strip()


def validate_quiz_answers(answers: Any) -> dict[str, str]:
    """Validate quiz submission answer mapping `{question_id: 'A'|'B'|'C'|'D'}`."""
    if not isinstance(answers, dict) or not answers:
        raise ValidationError(
            "Answers must be a non-empty object mapping question IDs to options (A-D).",
            field="answers",
        )
    cleaned: dict[str, str] = {}
    for q_id, selected in answers.items():
        validate_positive_int(q_id, field="question_id")
        if not isinstance(selected, str) or selected.strip().upper() not in {"A", "B", "C", "D"}:
            raise ValidationError(
                f"Invalid option for question {q_id}. Expected A, B, C, or D.",
                field="answers",
            )
        cleaned[str(int(q_id))] = selected.strip().upper()
    return cleaned
