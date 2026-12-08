"""Student performance analyzer combining SQLite metrics with Scikit-learn models."""

from collections import defaultdict
from typing import Any
import numpy as np
from sklearn.cluster import KMeans
from sklearn.linear_model import LinearRegression
from sklearn.preprocessing import StandardScaler

from backend.database.db import db
from backend.models import Question, QuizAttempt, Subject, Topic, TopicProgress, User
from backend.utils.validators import ValidationError, validate_positive_int


STRONG_THRESHOLD = 80.0
DEVELOPING_THRESHOLD = 65.0


def _classify_score(score: float | None) -> str:
    """Classify a percentage score into strong, developing, weak, or unassessed."""
    if score is None:
        return "unassessed"
    if score >= STRONG_THRESHOLD:
        return "strong"
    if score >= DEVELOPING_THRESHOLD:
        return "developing"
    return "weak"


def _compute_trend_analysis(attempts: list[QuizAttempt]) -> dict[str, Any]:
    """Analyze score progression using Scikit-learn LinearRegression when >= 3 attempts exist."""
    history = [
        {
            "attempt_id": a.id,
            "quiz_title": a.quiz.title if a.quiz else f"Quiz #{a.quiz_id}",
            "subject_name": (
                a.quiz.subject.name if a.quiz and a.quiz.subject else "General"
            ),
            "score_percentage": round(float(a.score_percentage), 1),
            "passed": bool(a.passed),
            "completed_at": a.completed_at.isoformat() if a.completed_at else None,
        }
        for a in attempts
    ]

    if len(attempts) < 3:
        avg = (
            round(sum(a.score_percentage for a in attempts) / len(attempts), 1)
            if attempts
            else None
        )
        return {
            "method": "rule_based_insufficient_history",
            "is_ml_trained": False,
            "attempt_count": len(attempts),
            "direction": "insufficient_data",
            "slope_per_attempt": 0.0,
            "predicted_next_score": avg,
            "r2_fit": None,
            "explanation": (
                "Complete at least 3 quizzes to train the Scikit-learn LinearRegression "
                "trend forecaster."
            ),
            "history": history,
        }

    x_indices = np.arange(len(attempts), dtype=float).reshape(-1, 1)
    y_scores = np.array([float(a.score_percentage) for a in attempts], dtype=float)

    regressor = LinearRegression()
    regressor.fit(x_indices, y_scores)

    slope = float(regressor.coef_[0])
    predicted_next = float(np.clip(regressor.predict(np.array([[len(attempts)]]))[0], 0.0, 100.0))
    r2_fit = float(regressor.score(x_indices, y_scores)) if float(np.std(y_scores)) > 0 else 1.0

    if slope > 1.5:
        direction = "improving"
    elif slope < -1.5:
        direction = "declining"
    else:
        direction = "stable"

    return {
        "method": "ml_linear_regression",
        "is_ml_trained": True,
        "attempt_count": len(attempts),
        "direction": direction,
        "slope_per_attempt": round(slope, 2),
        "predicted_next_score": round(predicted_next, 1),
        "r2_fit": round(max(0.0, min(1.0, r2_fit)), 3),
        "explanation": (
            f"LinearRegression fitted across {len(attempts)} chronological attempts "
            f"(slope: {slope:+.2f} pts/attempt)."
        ),
        "history": history,
    }


def _cluster_subjects_with_kmeans(subject_rows: list[dict[str, Any]]) -> str:
    """Group assessed subjects into mastery tiers via StandardScaler + KMeans."""
    assessed = [row for row in subject_rows if row["composite_score"] is not None]
    if len(assessed) < 3:
        for row in assessed:
            status = row["status"]
            row["cluster_tier"] = (
                "High Mastery"
                if status == "strong"
                else ("Consolidating" if status == "developing" else "Needs Priority Focus")
            )
            row["cluster_method"] = "rule_based_threshold"
        return "rule_based_threshold"

    feature_matrix = np.array(
        [
            [
                row["composite_score"],
                row["pass_rate"] if row["pass_rate"] is not None else row["composite_score"],
                float(row["attempt_count"]),
                row["avg_seconds_per_question"] or 60.0,
            ]
            for row in assessed
        ],
        dtype=float,
    )

    unique_rows = np.unique(feature_matrix, axis=0)
    n_clusters = min(3, len(unique_rows))
    if n_clusters < 2:
        for row in assessed:
            row["cluster_tier"] = (
                "High Mastery" if row["composite_score"] >= STRONG_THRESHOLD else "Consolidating"
            )
            row["cluster_method"] = "rule_based_threshold"
        return "rule_based_threshold"

    scaled = StandardScaler().fit_transform(feature_matrix)
    kmeans = KMeans(n_clusters=n_clusters, n_init=10, random_state=42)
    labels = kmeans.fit_predict(scaled)

    # Sort cluster IDs from lowest average composite score to highest
    cluster_means: dict[int, float] = {}
    for cid in range(n_clusters):
        members = [assessed[i]["composite_score"] for i, lbl in enumerate(labels) if lbl == cid]
        cluster_means[cid] = float(np.mean(members))

    ordered_cids = [cid for cid, _ in sorted(cluster_means.items(), key=lambda item: item[1])]
    if n_clusters == 3:
        tier_names = {
            ordered_cids[0]: "Needs Priority Focus",
            ordered_cids[1]: "Consolidating",
            ordered_cids[2]: "High Mastery",
        }
    else:
        tier_names = {
            ordered_cids[0]: "Needs Priority Focus",
            ordered_cids[1]: "High Mastery",
        }

    for idx, row in enumerate(assessed):
        row["cluster_tier"] = tier_names[int(labels[idx])]
        row["cluster_method"] = "ml_kmeans_clustering"

    return "ml_kmeans_clustering"


def analyze_student_performance(user_id: int) -> dict[str, Any]:
    """Analyze a student's quiz attempts and topic mastery from SQLite."""
    validated_user_id = validate_positive_int(user_id, field="user_id")
    user = db.session.get(User, validated_user_id)
    if user is None:
        raise ValidationError("Student account not found.", field="user_id")

    subjects = (
        Subject.query.filter(
            Subject.owner_id.is_(None) | (Subject.owner_id == validated_user_id)
        )
        .order_by(Subject.id.asc())
        .all()
    )
    visible_subject_ids = {s.id for s in subjects}
    topics = (
        Topic.query.filter(
            Topic.subject_id.in_(visible_subject_ids),
            Topic.owner_id.is_(None) | (Topic.owner_id == validated_user_id),
        )
        .order_by(Topic.subject_id.asc(), Topic.order_index.asc())
        .all()
        if visible_subject_ids
        else []
    )
    attempts = (
        QuizAttempt.query.filter_by(user_id=validated_user_id)
        .order_by(QuizAttempt.completed_at.asc(), QuizAttempt.id.asc())
        .all()
    )
    progress_records = TopicProgress.query.filter_by(user_id=validated_user_id).all()
    progress_by_topic = {p.topic_id: p for p in progress_records}

    # Index questions by ID so per-question answers map back to topic_id
    question_lookup: dict[int, Question] = {}
    if attempts:
        quiz_ids = {a.quiz_id for a in attempts}
        for q in Question.query.filter(Question.quiz_id.in_(quiz_ids)).all():
            question_lookup[q.id] = q

    attempts_by_subject: dict[int, list[QuizAttempt]] = defaultdict(list)
    topic_quiz_scores: dict[int, list[float]] = defaultdict(list)
    topic_question_hits: dict[int, list[bool]] = defaultdict(list)

    for attempt in attempts:
        if attempt.quiz:
            attempts_by_subject[attempt.quiz.subject_id].append(attempt)
            if attempt.quiz.topic_id:
                topic_quiz_scores[attempt.quiz.topic_id].append(float(attempt.score_percentage))

        for q_id_str, ans_info in attempt.answers.items():
            try:
                q_id = int(q_id_str)
            except (TypeError, ValueError):
                continue
            question = question_lookup.get(q_id)
            if question and question.topic_id and isinstance(ans_info, dict):
                if "is_correct" in ans_info:
                    topic_question_hits[question.topic_id].append(bool(ans_info["is_correct"]))

    # 1. Subject-wise performance breakdown
    subject_breakdown: list[dict[str, Any]] = []
    for subj in subjects:
        subj_attempts = attempts_by_subject.get(subj.id, [])
        subj_topics = [t for t in topics if t.subject_id == subj.id]
        subj_progress = [
            progress_by_topic[t.id] for t in subj_topics if t.id in progress_by_topic
        ]

        quiz_avg = (
            round(
                sum(float(a.score_percentage) for a in subj_attempts) / len(subj_attempts),
                1,
            )
            if subj_attempts
            else None
        )
        mastery_avg = (
            round(
                sum(float(p.mastery_score) for p in subj_progress) / len(subj_progress),
                1,
            )
            if subj_progress
            else None
        )

        if quiz_avg is not None and mastery_avg is not None:
            composite = round(0.65 * quiz_avg + 0.35 * mastery_avg, 1)
        elif quiz_avg is not None:
            composite = quiz_avg
        elif mastery_avg is not None:
            composite = mastery_avg
        else:
            composite = None

        pass_rate = (
            round(
                (sum(1 for a in subj_attempts if a.passed) / len(subj_attempts)) * 100.0,
                1,
            )
            if subj_attempts
            else None
        )

        total_q = sum(a.total_questions for a in subj_attempts)
        total_secs = sum(a.time_taken_seconds for a in subj_attempts)
        avg_sec_per_q = round(total_secs / total_q, 1) if total_q > 0 else None

        completed_topics = sum(1 for p in subj_progress if p.status == "completed")
        study_minutes = sum(p.time_spent_minutes for p in subj_progress)

        subject_breakdown.append(
            {
                "subject_id": subj.id,
                "subject_name": subj.name,
                "slug": subj.slug,
                "category": subj.category,
                "accent_color": subj.accent_color,
                "attempt_count": len(subj_attempts),
                "quiz_avg_score": quiz_avg,
                "topic_mastery_avg": mastery_avg,
                "composite_score": composite,
                "pass_rate": pass_rate,
                "avg_seconds_per_question": avg_sec_per_q,
                "completed_topics": completed_topics,
                "total_topics": len(subj_topics),
                "study_minutes": study_minutes,
                "status": _classify_score(composite),
                "cluster_tier": "Unassessed" if composite is None else None,
                "cluster_method": "none" if composite is None else None,
            }
        )

    clustering_method = _cluster_subjects_with_kmeans(subject_breakdown)

    # 2. Topic-wise performance breakdown
    topic_breakdown: list[dict[str, Any]] = []
    for topic in topics:
        prog = progress_by_topic.get(topic.id)
        q_scores = topic_quiz_scores.get(topic.id, [])
        q_hits = topic_question_hits.get(topic.id, [])

        quiz_topic_pct: float | None = None
        if q_scores:
            quiz_topic_pct = float(np.mean(q_scores))
        elif q_hits:
            quiz_topic_pct = (sum(1 for h in q_hits if h) / len(q_hits)) * 100.0

        mastery_pct = float(prog.mastery_score) if prog else None

        if quiz_topic_pct is not None and mastery_pct is not None:
            effective_score = round(0.6 * quiz_topic_pct + 0.4 * mastery_pct, 1)
            evidence_source = "quiz_and_progress"
        elif quiz_topic_pct is not None:
            effective_score = round(quiz_topic_pct, 1)
            evidence_source = "quiz_only"
        elif mastery_pct is not None:
            effective_score = round(mastery_pct, 1)
            evidence_source = "progress_only"
        else:
            effective_score = None
            evidence_source = "none"

        topic_breakdown.append(
            {
                "topic_id": topic.id,
                "topic_title": topic.title,
                "slug": topic.slug,
                "subject_id": topic.subject_id,
                "subject_name": topic.subject.name if topic.subject else None,
                "difficulty": topic.difficulty,
                "order_index": topic.order_index,
                "estimated_minutes": topic.estimated_minutes,
                "mastery_score": round(mastery_pct, 1) if mastery_pct is not None else None,
                "quiz_score": round(quiz_topic_pct, 1) if quiz_topic_pct is not None else None,
                "effective_score": effective_score,
                "progress_status": prog.status if prog else "not_started",
                "status": _classify_score(effective_score),
                "evidence_source": evidence_source,
            }
        )

    strong_topics = sorted(
        [t for t in topic_breakdown if t["status"] == "strong"],
        key=lambda x: x["effective_score"] or 0.0,
        reverse=True,
    )
    weak_topics = sorted(
        [t for t in topic_breakdown if t["status"] == "weak"],
        key=lambda x: x["effective_score"] or 0.0,
    )
    developing_topics = sorted(
        [t for t in topic_breakdown if t["status"] == "developing"],
        key=lambda x: x["effective_score"] or 0.0,
    )
    unassessed_topics = [t for t in topic_breakdown if t["status"] == "unassessed"]

    # 3. Overall summary & trend analysis
    trend_analysis = _compute_trend_analysis(attempts)
    overall_avg = (
        round(sum(float(a.score_percentage) for a in attempts) / len(attempts), 1)
        if attempts
        else 0.0
    )
    overall_pass_rate = (
        round((sum(1 for a in attempts if a.passed) / len(attempts)) * 100.0, 1)
        if attempts
        else 0.0
    )

    strong_subjects = [s for s in subject_breakdown if s["status"] == "strong"]
    weak_subjects = [s for s in subject_breakdown if s["status"] == "weak"]

    return {
        "user": user.to_dict(),
        "overall_summary": {
            "total_attempts": len(attempts),
            "average_score": overall_avg,
            "pass_rate": overall_pass_rate,
            "total_xp": user.total_xp,
            "streak_days": user.streak_days,
            "completed_topics_count": sum(
                1 for p in progress_records if p.status == "completed"
            ),
            "total_topics_count": len(topics),
            "strong_subject_count": len(strong_subjects),
            "weak_subject_count": len(weak_subjects),
            "strong_topic_count": len(strong_topics),
            "weak_topic_count": len(weak_topics),
        },
        "subject_breakdown": subject_breakdown,
        "topic_breakdown": {
            "all": topic_breakdown,
            "strong": strong_topics,
            "developing": developing_topics,
            "weak": weak_topics,
            "unassessed": unassessed_topics,
        },
        "trend_analysis": trend_analysis,
        "ml_metadata": {
            "trend_forecaster": trend_analysis["method"],
            "subject_clustering": clustering_method,
            "thresholds": {
                "strong_min": STRONG_THRESHOLD,
                "developing_min": DEVELOPING_THRESHOLD,
            },
        },
    }
