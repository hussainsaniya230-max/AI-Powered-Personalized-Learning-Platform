"""Adaptive learning path generator and constraint-aware smart study planner."""

from datetime import date, timedelta
from typing import Any

from backend.ai_ml.performance_analyzer import analyze_student_performance
from backend.ai_ml.recommender import compute_goal_topic_similarities
from backend.database.db import db
from backend.models import (
    LearningPath,
    LearningPathStep,
    StudySession,
    Subject,
    Topic,
    User,
)
from backend.utils.validators import (
    ValidationError,
    validate_iso_date,
    validate_positive_int,
)


def _minutes_to_hhmm(total_minutes: int) -> str:
    """Convert minutes since midnight (0-1439) to HH:MM string."""
    clamped = max(0, min(23 * 60 + 59, total_minutes))
    return f"{clamped // 60:02d}:{clamped % 60:02d}"


def _hhmm_to_minutes(hhmm: str) -> int:
    """Convert HH:MM string to minutes since midnight."""
    parts = hhmm.split(":")
    return int(parts[0]) * 60 + int(parts[1])


def _intervals_overlap(start_a: int, end_a: int, start_b: int, end_b: int) -> bool:
    """Return True if two [start, end) minute intervals overlap."""
    return start_a < end_b and start_b < end_a


def generate_adaptive_learning_path(
    user_id: int,
    subject_id: int | None = None,
    max_steps: int = 8,
    persist: bool = False,
) -> dict[str, Any]:
    """Build an ordered, adaptive topic roadmap tailored to quiz scores and goals."""
    validated_user_id = validate_positive_int(user_id, field="user_id")
    validated_max_steps = validate_positive_int(max_steps, field="max_steps")
    if validated_max_steps > 20:
        raise ValidationError("max_steps cannot exceed 20.", field="max_steps")

    user = db.session.get(User, validated_user_id)
    if user is None:
        raise ValidationError("Student account not found.", field="user_id")

    validated_subject_id: int | None = None
    subject_obj: Subject | None = None
    if subject_id is not None:
        validated_subject_id = validate_positive_int(subject_id, field="subject_id")
        subject_obj = db.session.get(Subject, validated_subject_id)
        if subject_obj is None or (
            subject_obj.owner_id is not None and subject_obj.owner_id != validated_user_id
        ):
            raise ValidationError("Subject not found.", field="subject_id")

    analysis = analyze_student_performance(validated_user_id)
    topic_query = (
        Topic.query.join(Subject)
        .filter(
            Subject.owner_id.is_(None) | (Subject.owner_id == validated_user_id),
            Topic.owner_id.is_(None) | (Topic.owner_id == validated_user_id),
        )
        .order_by(Topic.subject_id.asc(), Topic.order_index.asc())
    )
    if validated_subject_id is not None:
        topic_query = topic_query.filter(Topic.subject_id == validated_subject_id)
    candidate_topics = topic_query.all()

    if not candidate_topics:
        raise ValidationError("No curriculum topics available to build a path.")

    tfidf_scores = compute_goal_topic_similarities(user.learning_goal, candidate_topics)
    topic_metrics = {
        item["topic_id"]: item for item in analysis["topic_breakdown"]["all"]
    }

    scored_candidates: list[tuple[float, dict[str, Any]]] = []
    for topic in candidate_topics:
        metrics = topic_metrics.get(topic.id, {})
        status = metrics.get("status", "unassessed")
        progress_status = metrics.get("progress_status", "not_started")
        eff_score = metrics.get("effective_score")
        goal_sim = tfidf_scores.get(topic.id, 0.0)
        diff_match = 0.08 if topic.difficulty == user.preferred_difficulty else 0.0

        # Skip fully mastered completed topics unless the path is scoped to a single subject
        if progress_status == "completed" and (eff_score or 0.0) >= 85.0 and validated_subject_id is None:
            continue

        if status == "weak":
            urgency = 100.0 - (eff_score or 0.0) + goal_sim * 20.0
            priority_label = "high"
            step_status = "in_progress" if progress_status == "in_progress" else "recommended"
            reason = (
                f"Priority recovery: current score is {eff_score:.1f}% "
                f"(below 65% mastery threshold)."
            )
            method = "rule_based_deficit_and_ml_tfidf"
        elif status == "developing":
            urgency = 65.0 - ((eff_score or 65.0) - 65.0) + goal_sim * 18.0
            priority_label = "medium"
            step_status = "in_progress" if progress_status == "in_progress" else "recommended"
            reason = (
                f"Consolidate {eff_score:.1f}% mastery to reach the 80%+ strong tier."
            )
            method = "rule_based_deficit_and_ml_tfidf"
        elif progress_status == "completed":
            urgency = 10.0 - topic.order_index
            priority_label = "low"
            step_status = "completed"
            reason = f"Completed with {eff_score:.1f}% mastery."
            method = "rule_based_progress_tracking"
        else:
            # Unassessed: balance prerequisite order (lower order_index) and TF-IDF goal fit
            prereq_bonus = max(0.0, (5 - topic.order_index) * 4.0)
            urgency = 35.0 + goal_sim * 35.0 + diff_match * 50.0 + prereq_bonus
            priority_label = "medium" if goal_sim >= 0.15 else "low"
            step_status = "recommended"
            reason = (
                f"Goal alignment match: {int(goal_sim * 100)}% "
                f"(Module #{topic.order_index}, {topic.difficulty} difficulty)."
            )
            method = "ml_tfidf_similarity_and_prerequisites"

        scored_candidates.append(
            (
                urgency,
                {
                    "topic_id": topic.id,
                    "topic_title": topic.title,
                    "subject_id": topic.subject_id,
                    "subject_name": topic.subject.name if topic.subject else None,
                    "difficulty": topic.difficulty,
                    "estimated_minutes": topic.estimated_minutes,
                    "priority_label": priority_label,
                    "status": step_status,
                    "ai_reason": reason,
                    "goal_similarity": goal_sim,
                    "source_method": method,
                },
            )
        )

    scored_candidates.sort(key=lambda pair: pair[0], reverse=True)
    selected_steps = [item for _, item in scored_candidates[:validated_max_steps]]

    path_title = (
        f"AI-Adaptive {subject_obj.name} Roadmap"
        if subject_obj
        else "AI-Adaptive Mastery Roadmap"
    )
    path_description = (
        f"Personalized sequence tailored to your goal ('{user.learning_goal}') "
        "and recent quiz mastery."
    )

    for idx, step in enumerate(selected_steps, start=1):
        step["step_order"] = idx

    persisted_path_id: int | None = None
    if persist:
        existing_path = LearningPath.query.filter_by(
            user_id=validated_user_id,
            subject_id=validated_subject_id,
            is_ai_generated=True,
        ).first()
        if existing_path is None:
            existing_path = LearningPath(
                user_id=validated_user_id,
                subject_id=validated_subject_id,
                title=path_title,
                description=path_description,
                is_ai_generated=True,
            )
            db.session.add(existing_path)
            db.session.flush()
        else:
            existing_path.title = path_title
            existing_path.description = path_description
            LearningPathStep.query.filter_by(learning_path_id=existing_path.id).delete()

        for step in selected_steps:
            db.session.add(
                LearningPathStep(
                    learning_path_id=existing_path.id,
                    topic_id=step["topic_id"],
                    step_order=step["step_order"],
                    priority_label=step["priority_label"],
                    status=step["status"],
                    ai_reason=step["ai_reason"],
                )
            )
        db.session.commit()
        persisted_path_id = existing_path.id

    total_steps = len(selected_steps)
    completed_steps = sum(1 for s in selected_steps if s["status"] == "completed")
    completion_pct = round((completed_steps / total_steps) * 100, 1) if total_steps else 0.0

    return {
        "id": persisted_path_id,
        "user_id": validated_user_id,
        "subject_id": validated_subject_id,
        "subject_name": subject_obj.name if subject_obj else "All Subjects",
        "title": path_title,
        "description": path_description,
        "is_ai_generated": True,
        "completion_percentage": completion_pct,
        "total_steps": total_steps,
        "completed_steps": completed_steps,
        "steps": selected_steps,
        "ml_metadata": {
            "goal_alignment": "ml_tfidf_cosine_similarity",
            "sequencing": "rule_based_deficit_and_prerequisites",
        },
    }


def generate_smart_study_schedule(
    user_id: int,
    days: int = 7,
    start_date: date | str | None = None,
    preferred_start_hour: int = 17,
    persist: bool = False,
) -> dict[str, Any]:
    """Create a collision-free study timetable matching daily study hours and weak topics."""
    validated_user_id = validate_positive_int(user_id, field="user_id")
    validated_days = validate_positive_int(days, field="days")
    if validated_days > 14:
        raise ValidationError("days cannot exceed 14 for a single plan.", field="days")

    try:
        start_hour_int = int(preferred_start_hour)
    except (TypeError, ValueError) as exc:
        raise ValidationError(
            "preferred_start_hour must be an integer hour (6-21).",
            field="preferred_start_hour",
        ) from exc
    if start_hour_int < 6 or start_hour_int > 21:
        raise ValidationError(
            "preferred_start_hour must be between 6 and 21.",
            field="preferred_start_hour",
        )

    anchor_date = (
        validate_iso_date(start_date, field="start_date")
        if start_date is not None
        else date.today()
    )

    user = db.session.get(User, validated_user_id)
    if user is None:
        raise ValidationError("Student account not found.", field="user_id")

    daily_budget_minutes = max(30, int(round(float(user.daily_study_hours) * 60)))
    roadmap = generate_adaptive_learning_path(
        validated_user_id, max_steps=10, persist=False
    )
    active_topics = [
        s for s in roadmap["steps"] if s["status"] != "completed"
    ] or roadmap["steps"]

    # Fetch existing sessions across the target date window to prevent overlaps
    end_date = anchor_date + timedelta(days=validated_days - 1)
    existing_sessions = StudySession.query.filter(
        StudySession.user_id == validated_user_id,
        StudySession.scheduled_date >= anchor_date,
        StudySession.scheduled_date <= end_date,
        StudySession.status != "missed",
    ).all()

    existing_by_day: dict[date, list[tuple[int, int]]] = {}
    planned_minutes_by_day: dict[date, int] = {}
    for sess in existing_sessions:
        s_min = _hhmm_to_minutes(sess.start_time)
        e_min = _hhmm_to_minutes(sess.end_time)
        existing_by_day.setdefault(sess.scheduled_date, []).append((s_min, e_min))
        planned_minutes_by_day[sess.scheduled_date] = (
            planned_minutes_by_day.get(sess.scheduled_date, 0) + sess.duration_minutes
        )

    generated_sessions: list[dict[str, Any]] = []
    topic_cursor = 0

    for day_offset in range(validated_days):
        current_day = anchor_date + timedelta(days=day_offset)
        already_planned = planned_minutes_by_day.get(current_day, 0)
        remaining_budget = daily_budget_minutes - already_planned
        if remaining_budget < 30:
            continue

        occupied = list(existing_by_day.get(current_day, []))
        cursor_minute = start_hour_int * 60

        while remaining_budget >= 30 and cursor_minute <= 22 * 60:
            block_duration = 60 if remaining_budget >= 60 else remaining_budget
            if block_duration < 30:
                break

            # Advance cursor past any overlapping existing session
            slot_found = False
            while cursor_minute + block_duration <= 23 * 60:
                candidate_end = cursor_minute + block_duration
                if any(
                    _intervals_overlap(cursor_minute, candidate_end, occ_s, occ_e)
                    for occ_s, occ_e in occupied
                ):
                    cursor_minute += 15
                    continue
                slot_found = True
                break

            if not slot_found:
                break

            topic_step = active_topics[topic_cursor % len(active_topics)]
            topic_cursor += 1

            start_str = _minutes_to_hhmm(cursor_minute)
            end_str = _minutes_to_hhmm(cursor_minute + block_duration)
            occupied.append((cursor_minute, cursor_minute + block_duration))

            session_dict = {
                "user_id": validated_user_id,
                "subject_id": topic_step["subject_id"],
                "subject_name": topic_step["subject_name"],
                "topic_id": topic_step["topic_id"],
                "topic_title": topic_step["topic_title"],
                "title": f"AI Focus: {topic_step['topic_title']}",
                "notes": (
                    f"{topic_step['ai_reason']} Scheduled within your "
                    f"{user.daily_study_hours}h/day study plan."
                ),
                "scheduled_date": current_day.isoformat(),
                "start_time": start_str,
                "end_time": end_str,
                "duration_minutes": block_duration,
                "priority": topic_step["priority_label"],
                "status": "planned",
                "is_ai_suggested": True,
                "scheduling_method": "rule_based_constraint_scheduler_with_ml_priority",
            }
            generated_sessions.append(session_dict)

            remaining_budget -= block_duration
            cursor_minute += block_duration + 15  # 15-minute break between study blocks

    if persist and generated_sessions:
        persisted_objs = []
        for item in generated_sessions:
            sess = StudySession(
                user_id=item["user_id"],
                subject_id=item["subject_id"],
                topic_id=item["topic_id"],
                title=item["title"],
                notes=item["notes"],
                scheduled_date=date.fromisoformat(item["scheduled_date"]),
                start_time=item["start_time"],
                end_time=item["end_time"],
                duration_minutes=item["duration_minutes"],
                priority=item["priority"],
                status=item["status"],
                is_ai_suggested=True,
            )
            db.session.add(sess)
            persisted_objs.append((sess, item))
        db.session.commit()
        for sess, item in persisted_objs:
            item["id"] = sess.id

    return {
        "user_id": validated_user_id,
        "start_date": anchor_date.isoformat(),
        "days_requested": validated_days,
        "daily_budget_minutes": daily_budget_minutes,
        "sessions_generated": len(generated_sessions),
        "sessions": generated_sessions,
        "ml_metadata": {
            "topic_ranking": "ml_tfidf_cosine_similarity_and_performance_deficits",
            "timetable_allocation": "rule_based_constraint_scheduler",
        },
    }
