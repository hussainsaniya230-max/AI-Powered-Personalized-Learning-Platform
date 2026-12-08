"""Smart Study Planner CRUD and AI schedule generation REST API blueprint."""

from datetime import datetime, timezone
from flask import Blueprint, g, request

from backend.ai_ml import generate_smart_study_schedule
from backend.database.db import db
from backend.models import StudySession, Subject, Topic, TopicProgress
from backend.utils.auth import api_error, api_success, login_required, parse_json_body
from backend.utils.validators import (
    VALID_PRIORITIES,
    VALID_SESSION_STATUSES,
    ValidationError,
    validate_choice,
    validate_iso_date,
    validate_non_empty_string,
    validate_positive_int,
    validate_time_hhmm,
)

planner_bp = Blueprint("planner_api", __name__, url_prefix="/api/planner")


def _hhmm_to_minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def _minutes_to_hhmm(mins: int) -> str:
    return f"{mins // 60:02d}:{mins % 60:02d}"


def _find_time_conflict(
    user_id: int,
    scheduled_date,
    start_time: str,
    end_time: str,
    exclude_session_id: int | None = None,
) -> StudySession | None:
    """Return an existing non-missed session that overlaps [start_time, end_time)."""
    start_min = _hhmm_to_minutes(start_time)
    end_min = _hhmm_to_minutes(end_time)

    sessions = StudySession.query.filter(
        StudySession.user_id == user_id,
        StudySession.scheduled_date == scheduled_date,
        StudySession.status != "missed",
    ).all()

    for sess in sessions:
        if exclude_session_id is not None and sess.id == exclude_session_id:
            continue
        other_start = _hhmm_to_minutes(sess.start_time)
        other_end = _hhmm_to_minutes(sess.end_time)
        if start_min < other_end and other_start < end_min:
            return sess
    return None


@planner_bp.route("/sessions", methods=["GET"])
@login_required
def list_sessions():
    """List the authenticated student's study sessions with optional filters."""
    user = g.current_user
    start_date_param = request.args.get("start_date")
    end_date_param = request.args.get("end_date")
    status_param = request.args.get("status", "").strip().lower()
    subject_id_param = request.args.get("subject_id")

    query = StudySession.query.filter_by(user_id=user.id).order_by(
        StudySession.scheduled_date.asc(), StudySession.start_time.asc()
    )

    try:
        if start_date_param:
            query = query.filter(
                StudySession.scheduled_date >= validate_iso_date(start_date_param, "start_date")
            )
        if end_date_param:
            query = query.filter(
                StudySession.scheduled_date <= validate_iso_date(end_date_param, "end_date")
            )
        if status_param:
            query = query.filter(
                StudySession.status
                == validate_choice(status_param, VALID_SESSION_STATUSES, "status")
            )
        if subject_id_param:
            query = query.filter(
                StudySession.subject_id
                == validate_positive_int(subject_id_param, "subject_id")
            )
    except ValidationError as exc:
        return api_error(exc.message, status=400, field=exc.field)

    sessions = query.all()
    return api_success(
        {"sessions": [s.to_dict() for s in sessions]},
        status=200,
    )


@planner_bp.route("/sessions", methods=["POST"])
@login_required
def create_session():
    """Create a manual study session while preventing time-slot conflicts."""
    user = g.current_user
    body, err = parse_json_body()
    if err:
        return err

    try:
        subject_id = validate_positive_int(body.get("subject_id"), field="subject_id")
        subject = db.session.get(Subject, subject_id)
        if subject is None or (subject.owner_id is not None and subject.owner_id != user.id):
            return api_error("Subject not found.", status=404, field="subject_id")

        topic_id = body.get("topic_id")
        if topic_id is not None:
            topic_id = validate_positive_int(topic_id, field="topic_id")
            topic = db.session.get(Topic, topic_id)
            if topic is None or topic.subject_id != subject.id or (
                topic.owner_id is not None and topic.owner_id != user.id
            ):
                return api_error("Topic not found in this subject.", status=404, field="topic_id")

        title = validate_non_empty_string(
            body.get("title"), field="title", min_length=2, max_length=160
        )
        notes = (
            validate_non_empty_string(
                body.get("notes"), field="notes", min_length=1, max_length=1000
            )
            if body.get("notes")
            else ""
        )
        scheduled_date = validate_iso_date(body.get("scheduled_date"), field="scheduled_date")
        start_time = validate_time_hhmm(body.get("start_time", "09:00"), field="start_time")

        if body.get("end_time"):
            end_time = validate_time_hhmm(body["end_time"], field="end_time")
            duration_minutes = _hhmm_to_minutes(end_time) - _hhmm_to_minutes(start_time)
            if duration_minutes < 15 or duration_minutes > 480:
                raise ValidationError(
                    "Session duration between start_time and end_time must be 15-480 minutes.",
                    field="end_time",
                )
        else:
            duration_minutes = (
                validate_positive_int(body.get("duration_minutes"), field="duration_minutes")
                if body.get("duration_minutes") is not None
                else 60
            )
            if duration_minutes < 15 or duration_minutes > 480:
                raise ValidationError(
                    "duration_minutes must be between 15 and 480.",
                    field="duration_minutes",
                )
            end_total = _hhmm_to_minutes(start_time) + duration_minutes
            if end_total > 23 * 60 + 59:
                raise ValidationError(
                    "Session extends past midnight; choose an earlier start_time.",
                    field="start_time",
                )
            end_time = _minutes_to_hhmm(end_total)

        priority = (
            validate_choice(body.get("priority"), VALID_PRIORITIES, field="priority")
            if body.get("priority")
            else "medium"
        )
    except ValidationError as exc:
        return api_error(exc.message, status=400, field=exc.field)

    conflict = _find_time_conflict(user.id, scheduled_date, start_time, end_time)
    if conflict is not None:
        return api_error(
            f"Time slot conflicts with '{conflict.title}' ({conflict.start_time}-{conflict.end_time}).",
            status=409,
            field="start_time",
        )

    session_item = StudySession(
        user_id=user.id,
        subject_id=subject.id,
        topic_id=topic_id,
        title=title,
        notes=notes,
        scheduled_date=scheduled_date,
        start_time=start_time,
        end_time=end_time,
        duration_minutes=duration_minutes,
        priority=priority,
        status="planned",
        is_ai_suggested=False,
    )
    db.session.add(session_item)
    db.session.commit()

    return api_success(
        {"session": session_item.to_dict()},
        message="Study session scheduled successfully.",
        status=201,
    )


@planner_bp.route("/sessions/<int:session_id>", methods=["PUT", "PATCH"])
@login_required
def update_session(session_id: int):
    """Update a study session, prevent schedule overlaps, and award XP on completion."""
    user = g.current_user
    session_item = db.session.get(StudySession, session_id)
    if session_item is None:
        return api_error("Study session not found.", status=404)
    if session_item.user_id != user.id:
        return api_error("You can only modify your own study sessions.", status=403)

    body, err = parse_json_body()
    if err:
        return err

    was_completed = session_item.status == "completed"

    try:
        new_date = (
            validate_iso_date(body["scheduled_date"], field="scheduled_date")
            if "scheduled_date" in body
            else session_item.scheduled_date
        )
        new_start = (
            validate_time_hhmm(body["start_time"], field="start_time")
            if "start_time" in body
            else session_item.start_time
        )
        if "end_time" in body:
            new_end = validate_time_hhmm(body["end_time"], field="end_time")
            new_duration = _hhmm_to_minutes(new_end) - _hhmm_to_minutes(new_start)
            if new_duration < 15 or new_duration > 480:
                raise ValidationError(
                    "Session duration must be between 15 and 480 minutes.",
                    field="end_time",
                )
        elif "duration_minutes" in body:
            new_duration = validate_positive_int(
                body["duration_minutes"], field="duration_minutes"
            )
            if new_duration < 15 or new_duration > 480:
                raise ValidationError(
                    "duration_minutes must be between 15 and 480.",
                    field="duration_minutes",
                )
            end_total = _hhmm_to_minutes(new_start) + new_duration
            if end_total > 23 * 60 + 59:
                raise ValidationError(
                    "Session extends past midnight.", field="start_time"
                )
            new_end = _minutes_to_hhmm(end_total)
        elif "start_time" in body:
            end_total = _hhmm_to_minutes(new_start) + session_item.duration_minutes
            if end_total > 23 * 60 + 59:
                raise ValidationError(
                    "Session extends past midnight.", field="start_time"
                )
            new_end = _minutes_to_hhmm(end_total)
            new_duration = session_item.duration_minutes
        else:
            new_end = session_item.end_time
            new_duration = session_item.duration_minutes

        if "title" in body:
            session_item.title = validate_non_empty_string(
                body["title"], field="title", min_length=2, max_length=160
            )
        if "notes" in body:
            session_item.notes = (
                validate_non_empty_string(
                    body["notes"], field="notes", min_length=1, max_length=1000
                )
                if body["notes"]
                else ""
            )
        if "priority" in body:
            session_item.priority = validate_choice(
                body["priority"], VALID_PRIORITIES, field="priority"
            )
        if "status" in body:
            session_item.status = validate_choice(
                body["status"], VALID_SESSION_STATUSES, field="status"
            )
    except ValidationError as exc:
        return api_error(exc.message, status=400, field=exc.field)

    if session_item.status != "missed":
        conflict = _find_time_conflict(
            user.id, new_date, new_start, new_end, exclude_session_id=session_item.id
        )
        if conflict is not None:
            return api_error(
                f"Time slot conflicts with '{conflict.title}' ({conflict.start_time}-{conflict.end_time}).",
                status=409,
                field="start_time",
            )

    session_item.scheduled_date = new_date
    session_item.start_time = new_start
    session_item.end_time = new_end
    session_item.duration_minutes = new_duration

    xp_awarded = 0
    if session_item.status == "completed" and not was_completed:
        xp_awarded = 20
        user.total_xp += xp_awarded
        if session_item.topic_id is not None:
            now = datetime.now(timezone.utc)
            prog = TopicProgress.query.filter_by(
                user_id=user.id, topic_id=session_item.topic_id
            ).first()
            if prog is None:
                prog = TopicProgress(
                    user_id=user.id,
                    topic_id=session_item.topic_id,
                    status="in_progress",
                    mastery_score=40.0,
                    time_spent_minutes=session_item.duration_minutes,
                    last_studied_at=now,
                )
                db.session.add(prog)
            else:
                prog.time_spent_minutes += session_item.duration_minutes
                prog.last_studied_at = now
                if prog.status == "not_started":
                    prog.status = "in_progress"

    db.session.commit()
    return api_success(
        {
            "session": session_item.to_dict(),
            "xp_awarded": xp_awarded,
            "total_xp": user.total_xp,
        },
        message="Study session updated.",
        status=200,
    )


@planner_bp.route("/sessions/<int:session_id>", methods=["DELETE"])
@login_required
def delete_session(session_id: int):
    """Delete a study session owned by the authenticated student."""
    session_item = db.session.get(StudySession, session_id)
    if session_item is None:
        return api_error("Study session not found.", status=404)
    if session_item.user_id != g.current_user.id:
        return api_error("You can only delete your own study sessions.", status=403)

    db.session.delete(session_item)
    db.session.commit()
    return api_success(message="Study session deleted.", status=200)


@planner_bp.route("/generate", methods=["POST"])
@login_required
def generate_ai_schedule():
    """Generate and persist a collision-free AI smart study timetable."""
    body = request.get_json(silent=True) or {}
    if not isinstance(body, dict):
        return api_error("Request body must be a JSON object.", status=400)

    days = body.get("days", 7)
    start_date = body.get("start_date")
    preferred_start_hour = body.get("preferred_start_hour", 17)

    try:
        plan = generate_smart_study_schedule(
            user_id=g.current_user.id,
            days=days,
            start_date=start_date,
            preferred_start_hour=preferred_start_hour,
            persist=True,
        )
    except ValidationError as exc:
        return api_error(exc.message, status=400, field=exc.field)

    return api_success(
        plan,
        message=f"Generated {plan['sessions_generated']} AI-scheduled study session(s).",
        status=201,
    )
