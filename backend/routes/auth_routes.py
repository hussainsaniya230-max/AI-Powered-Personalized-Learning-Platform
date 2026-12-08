"""Authentication & session management REST API blueprint."""

from datetime import datetime, timezone
from flask import Blueprint, g, session

from backend.database.db import db
from backend.models import User
from backend.utils.auth import api_error, api_success, login_required, parse_json_body
from backend.utils.validators import (
    VALID_DIFFICULTIES,
    ValidationError,
    validate_choice,
    validate_daily_study_hours,
    validate_email,
    validate_non_empty_string,
    validate_password,
    validate_username,
)

auth_bp = Blueprint("auth_api", __name__, url_prefix="/api/auth")


@auth_bp.route("/register", methods=["POST"])
def register():
    """Register a new student account, hash password securely, and start session."""
    body, err = parse_json_body()
    if err:
        return err

    try:
        full_name = validate_non_empty_string(
            body.get("full_name"), field="full_name", min_length=2, max_length=120
        )
        username = validate_username(body.get("username"))
        email = validate_email(body.get("email"))
        password = validate_password(body.get("password"))

        educational_background = (
            validate_non_empty_string(
                body.get("educational_background"),
                field="educational_background",
                min_length=2,
                max_length=120,
            )
            if body.get("educational_background")
            else "General"
        )
        learning_goal = (
            validate_non_empty_string(
                body.get("learning_goal"),
                field="learning_goal",
                min_length=3,
                max_length=255,
            )
            if body.get("learning_goal")
            else "Master core concepts and build steady study habits"
        )
        daily_study_hours = (
            validate_daily_study_hours(body.get("daily_study_hours"))
            if body.get("daily_study_hours") is not None
            else 2.0
        )
        preferred_difficulty = (
            validate_choice(
                body.get("preferred_difficulty"),
                VALID_DIFFICULTIES,
                field="preferred_difficulty",
            )
            if body.get("preferred_difficulty")
            else "intermediate"
        )
    except ValidationError as exc:
        return api_error(exc.message, status=400, field=exc.field)

    if User.query.filter_by(email=email).first() is not None:
        return api_error("An account with this email already exists.", status=409, field="email")
    if User.query.filter_by(username=username).first() is not None:
        return api_error("This username is already taken.", status=409, field="username")

    user = User(
        full_name=full_name,
        username=username,
        email=email,
        role="student",
        educational_background=educational_background,
        learning_goal=learning_goal,
        daily_study_hours=daily_study_hours,
        preferred_difficulty=preferred_difficulty,
    )
    user.set_password(password)

    db.session.add(user)
    db.session.commit()

    session.clear()
    session["user_id"] = user.id
    session.permanent = True
    g.current_user = user

    return api_success(
        {"user": user.to_dict()},
        message="Account registered successfully.",
        status=201,
    )


@auth_bp.route("/login", methods=["POST"])
def login():
    """Authenticate student by email or username and establish a secure session."""
    body, err = parse_json_body()
    if err:
        return err

    identifier_raw = body.get("identifier") or body.get("email") or body.get("username")
    password_raw = body.get("password")

    if not isinstance(identifier_raw, str) or not identifier_raw.strip():
        return api_error("Email or username is required.", status=400, field="identifier")
    if not isinstance(password_raw, str) or not password_raw:
        return api_error("Password is required.", status=400, field="password")

    identifier = identifier_raw.strip()
    user = User.query.filter(
        (User.email == identifier.lower()) | (User.username == identifier)
    ).first()

    if user is None or not user.check_password(password_raw):
        return api_error("Invalid username/email or password.", status=401)

    user.last_active_at = datetime.now(timezone.utc)
    db.session.commit()

    session.clear()
    session["user_id"] = user.id
    session.permanent = True
    g.current_user = user

    return api_success(
        {"user": user.to_dict()},
        message="Logged in successfully.",
        status=200,
    )


@auth_bp.route("/logout", methods=["POST"])
def logout():
    """Clear the current user session."""
    session.clear()
    g.pop("current_user", None)
    return api_success(message="Logged out successfully.", status=200)


@auth_bp.route("/me", methods=["GET"])
@login_required
def current_session_user():
    """Return the authenticated student's profile."""
    return api_success({"user": g.current_user.to_dict()}, status=200)
