"""Authentication decorators, JSON response helpers, and request utilities."""

from functools import wraps
import re
from typing import Any, Callable
from flask import current_app, g, jsonify, redirect, request, session, url_for

from backend.database.db import db
from backend.models import User


def api_success(
    data: dict[str, Any] | list[Any] | None = None,
    message: str | None = None,
    status: int = 200,
) -> tuple[Any, int]:
    """Return a consistent JSON success envelope."""
    payload: dict[str, Any] = {"status": "success"}
    if message is not None:
        payload["message"] = message
    if data is not None:
        payload["data"] = data
    return jsonify(payload), status


def api_error(
    message: str, status: int = 400, field: str | None = None
) -> tuple[Any, int]:
    """Return a consistent JSON error envelope."""
    payload: dict[str, Any] = {
        "status": "error",
        "error": message,
    }
    if field is not None:
        payload["field"] = field
    return jsonify(payload), status


def parse_json_body() -> tuple[dict[str, Any] | None, tuple[Any, int] | None]:
    """Safely parse a JSON request body and return an error tuple if invalid."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None, api_error("Request body must be a valid JSON object.", status=400)
    return data, None


def slugify(text: str, fallback: str = "item") -> str:
    """Convert arbitrary text into a URL-safe lowercase slug."""
    cleaned = re.sub(r"[^a-z0-9]+", "-", (text or "").strip().lower()).strip("-")
    return cleaned[:120] or fallback


def get_current_user() -> User | None:
    """Return the currently logged-in User from Flask session, or None."""
    user_id = session.get("user_id")
    if not user_id:
        g.pop("current_user", None)
        return None
    cached = getattr(g, "current_user", None)
    if cached is not None and cached.id == user_id:
        return cached
    user = db.session.get(User, user_id)
    if user is None:
        session.pop("user_id", None)
        g.pop("current_user", None)
        return None
    g.current_user = user
    return user


def login_required(view: Callable) -> Callable:
    """Require an authenticated student session for API and protected routes."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        user = get_current_user()
        if user is None:
            if request.path.startswith("/api/"):
                return api_error("Authentication required. Please log in.", status=401)
            if "pages.login_page" in current_app.view_functions:
                return redirect(url_for("pages.login_page"))
            return api_error("Authentication required.", status=401)
        g.current_user = user
        return view(*args, **kwargs)

    return wrapped
