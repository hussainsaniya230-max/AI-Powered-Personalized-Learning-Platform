"""Personalized AI recommendation engine using Scikit-learn TF-IDF & LogisticRegression."""

from typing import Any
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics.pairwise import cosine_similarity

from backend.ai_ml.performance_analyzer import analyze_student_performance
from backend.database.db import db
from backend.models import Quiz, QuizAttempt, Recommendation, Subject, Topic, User
from backend.utils.validators import ValidationError, validate_positive_int


DIFFICULTY_NUMERIC = {"beginner": 1.0, "intermediate": 2.0, "advanced": 3.0}


def compute_goal_topic_similarities(
    query_text: str, topics: list[Topic]
) -> dict[int, float]:
    """Rank topic relevance to a student's learning goal using TF-IDF cosine similarity."""
    if not topics:
        return {}

    cleaned_query = (query_text or "").strip()
    if not cleaned_query:
        return {topic.id: 0.0 for topic in topics}

    topic_docs = [
        " ".join(
            [
                topic.title,
                topic.description,
                topic.resource_summary or "",
                topic.subject.name if topic.subject else "",
                " ".join(topic.key_concepts),
                topic.difficulty,
            ]
        )
        for topic in topics
    ]

    corpus = [cleaned_query] + topic_docs
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 1))
    try:
        tfidf_matrix = vectorizer.fit_transform(corpus)
    except ValueError:
        # Occurs if corpus only contains stop words
        return {topic.id: 0.0 for topic in topics}

    similarities = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:]).flatten()
    return {
        topic.id: round(float(np.clip(sim, 0.0, 1.0)), 4)
        for topic, sim in zip(topics, similarities)
    }


def predict_quiz_readiness(
    user_id: int, subject_scores: dict[int, float | None]
) -> dict[str, Any]:
    """Predict quiz pass readiness with LogisticRegression when mixed attempt history exists."""
    attempts = (
        QuizAttempt.query.filter_by(user_id=user_id)
        .order_by(QuizAttempt.completed_at.asc())
        .all()
    )
    all_quizzes = (
        Quiz.query.join(Subject)
        .filter(
            Quiz.is_active.is_(True),
            Quiz.owner_id.is_(None) | (Quiz.owner_id == user_id),
            Subject.owner_id.is_(None) | (Subject.owner_id == user_id),
        )
        .all()
    )

    labels = [1 if a.passed else 0 for a in attempts]
    has_both_classes = len(set(labels)) >= 2

    if len(attempts) >= 4 and has_both_classes:
        x_train = []
        for attempt in attempts:
            quiz = attempt.quiz
            diff_val = DIFFICULTY_NUMERIC.get(
                quiz.difficulty if quiz else "intermediate", 2.0
            )
            subj_score = (
                subject_scores.get(quiz.subject_id) if quiz else None
            )
            prior_val = float(subj_score) if subj_score is not None else 60.0
            time_limit_secs = (quiz.time_limit_minutes * 60) if quiz else 900
            time_ratio = min(
                2.0, float(attempt.time_taken_seconds) / max(60.0, float(time_limit_secs))
            )
            x_train.append([diff_val, prior_val / 100.0, time_ratio])

        clf = LogisticRegression(random_state=42)
        clf.fit(np.array(x_train, dtype=float), np.array(labels, dtype=int))

        predictions = []
        for quiz in all_quizzes:
            diff_val = DIFFICULTY_NUMERIC.get(quiz.difficulty, 2.0)
            subj_score = subject_scores.get(quiz.subject_id)
            prior_val = (float(subj_score) if subj_score is not None else 65.0) / 100.0
            pass_prob = float(
                clf.predict_proba(np.array([[diff_val, prior_val, 0.65]], dtype=float))[0][1]
            )
            predictions.append(
                {
                    "quiz_id": quiz.id,
                    "quiz_title": quiz.title,
                    "subject_name": quiz.subject.name if quiz.subject else None,
                    "difficulty": quiz.difficulty,
                    "predicted_pass_probability": round(pass_prob, 2),
                    "method": "ml_logistic_regression",
                }
            )
        return {
            "method": "ml_logistic_regression",
            "is_ml_trained": True,
            "predictions": sorted(
                predictions, key=lambda x: x["predicted_pass_probability"]
            ),
        }

    # Rule-based readiness fallback when insufficient or single-class history exists
    predictions = []
    for quiz in all_quizzes:
        subj_score = subject_scores.get(quiz.subject_id)
        base_score = float(subj_score) if subj_score is not None else 65.0
        diff_penalty = (DIFFICULTY_NUMERIC.get(quiz.difficulty, 2.0) - 1.0) * 10.0
        est_prob = float(np.clip((base_score - diff_penalty) / 100.0, 0.15, 0.95))
        predictions.append(
            {
                "quiz_id": quiz.id,
                "quiz_title": quiz.title,
                "subject_name": quiz.subject.name if quiz.subject else None,
                "difficulty": quiz.difficulty,
                "predicted_pass_probability": round(est_prob, 2),
                "method": "rule_based_readiness_heuristic",
            }
        )
    return {
        "method": "rule_based_readiness_heuristic",
        "is_ml_trained": False,
        "predictions": sorted(predictions, key=lambda x: x["predicted_pass_probability"]),
    }


def generate_recommendations(
    user_id: int, limit: int = 6, persist: bool = False
) -> dict[str, Any]:
    """Generate ranked personalized recommendations combining ML similarity & performance rules."""
    validated_user_id = validate_positive_int(user_id, field="user_id")
    validated_limit = validate_positive_int(limit, field="limit")
    if validated_limit > 20:
        raise ValidationError("limit cannot exceed 20.", field="limit")

    user = db.session.get(User, validated_user_id)
    if user is None:
        raise ValidationError("Student account not found.", field="user_id")

    analysis = analyze_student_performance(validated_user_id)
    all_topics = (
        Topic.query.join(Subject)
        .filter(
            Subject.owner_id.is_(None) | (Subject.owner_id == validated_user_id),
            Topic.owner_id.is_(None) | (Topic.owner_id == validated_user_id),
        )
        .order_by(Topic.subject_id.asc(), Topic.order_index.asc())
        .all()
    )
    topic_by_id = {t.id: t for t in all_topics}

    # Combine student's learning goal + weak subject names into a semantic query
    weak_subj_names = [
        s["subject_name"] for s in analysis["subject_breakdown"] if s["status"] == "weak"
    ]
    semantic_query = f"{user.learning_goal} {' '.join(weak_subj_names)}".strip()
    tfidf_similarities = compute_goal_topic_similarities(semantic_query, all_topics)

    subject_scores = {
        s["subject_id"]: s["composite_score"] for s in analysis["subject_breakdown"]
    }
    readiness = predict_quiz_readiness(validated_user_id, subject_scores)

    candidates: list[dict[str, Any]] = []
    seen_topic_ids: set[int] = set()

    # 1. Weak topics (highest priority: performance deficit + TF-IDF goal relevance)
    for t_info in analysis["topic_breakdown"]["weak"]:
        topic_id = t_info["topic_id"]
        seen_topic_ids.add(topic_id)
        score = t_info["effective_score"] or 0.0
        goal_sim = tfidf_similarities.get(topic_id, 0.0)
        priority = min(0.99, round(0.75 + ((65.0 - score) / 100.0) * 0.2 + goal_sim * 0.1, 2))
        confidence = round(0.86 + min(0.1, goal_sim * 0.15), 2)
        candidates.append(
            {
                "subject_id": t_info["subject_id"],
                "subject_name": t_info["subject_name"],
                "topic_id": topic_id,
                "topic_title": t_info["topic_title"],
                "recommendation_type": "weak_topic",
                "title": f"Strengthen {t_info['topic_title']}",
                "message": (
                    f"Your current mastery in {t_info['topic_title']} ({t_info['subject_name']}) "
                    f"is {score:.1f}%. Review key concepts and retake a practice quiz to cross 70%."
                ),
                "confidence_score": confidence,
                "priority_score": priority,
                "goal_similarity": goal_sim,
                "source_method": (
                    "hybrid_ml_tfidf_and_rules" if goal_sim > 0.05 else "rule_based_threshold"
                ),
            }
        )

    # 2. Developing topics (consolidate to reach strong mastery >= 80%)
    for t_info in analysis["topic_breakdown"]["developing"]:
        topic_id = t_info["topic_id"]
        seen_topic_ids.add(topic_id)
        score = t_info["effective_score"] or 65.0
        goal_sim = tfidf_similarities.get(topic_id, 0.0)
        priority = round(0.68 + ((80.0 - score) / 100.0) * 0.15 + goal_sim * 0.1, 2)
        candidates.append(
            {
                "subject_id": t_info["subject_id"],
                "subject_name": t_info["subject_name"],
                "topic_id": topic_id,
                "topic_title": t_info["topic_title"],
                "recommendation_type": "revision",
                "title": f"Push {t_info['topic_title']} to Mastery",
                "message": (
                    f"You're at {score:.1f}% in {t_info['topic_title']}. "
                    f"One targeted revision session can bring this topic into your strong tier (80%+)."
                ),
                "confidence_score": 0.85,
                "priority_score": priority,
                "goal_similarity": goal_sim,
                "source_method": (
                    "hybrid_ml_tfidf_and_rules" if goal_sim > 0.05 else "rule_based_threshold"
                ),
            }
        )

    # 3. Goal-aligned unassessed topics ranked by Scikit-learn TF-IDF cosine similarity
    unassessed_ranked = sorted(
        analysis["topic_breakdown"]["unassessed"],
        key=lambda t: (
            tfidf_similarities.get(t["topic_id"], 0.0),
            -t["order_index"],
        ),
        reverse=True,
    )
    for t_info in unassessed_ranked[:4]:
        topic_id = t_info["topic_id"]
        if topic_id in seen_topic_ids:
            continue
        seen_topic_ids.add(topic_id)
        goal_sim = tfidf_similarities.get(topic_id, 0.0)
        subj_status = next(
            (
                s["status"]
                for s in analysis["subject_breakdown"]
                if s["subject_id"] == t_info["subject_id"]
            ),
            "unassessed",
        )
        rec_type = "challenge" if subj_status == "strong" else "next_step"
        title_prefix = "Unlock Advanced Challenge" if rec_type == "challenge" else "Recommended Next Topic"
        priority = round(0.55 + goal_sim * 0.35 + (0.05 if rec_type == "challenge" else 0.0), 2)
        topic_obj = topic_by_id.get(topic_id)
        est_mins = topic_obj.estimated_minutes if topic_obj else 45

        candidates.append(
            {
                "subject_id": t_info["subject_id"],
                "subject_name": t_info["subject_name"],
                "topic_id": topic_id,
                "topic_title": t_info["topic_title"],
                "recommendation_type": rec_type,
                "title": f"{title_prefix}: {t_info['topic_title']}",
                "message": (
                    f"Aligned with your learning goal (TF-IDF match: {int(goal_sim * 100)}%). "
                    f"Estimated study time: {est_mins} min ({t_info['difficulty']} level)."
                ),
                "confidence_score": round(0.75 + goal_sim * 0.2, 2),
                "priority_score": min(0.95, priority),
                "goal_similarity": goal_sim,
                "source_method": "ml_tfidf_similarity",
            }
        )

    # 4. Trend-based study habit recommendation (from LinearRegression trend analysis)
    trend = analysis["trend_analysis"]
    if trend["direction"] == "declining":
        candidates.append(
            {
                "subject_id": None,
                "subject_name": "Study Strategy",
                "topic_id": None,
                "topic_title": None,
                "recommendation_type": "study_schedule",
                "title": "Rebalance Weekly Study Cadence",
                "message": (
                    f"Your recent quiz trend shows a {trend['slope_per_attempt']:+.1f} pts/attempt slope. "
                    f"Shorten sessions to 45-minute focused blocks on weak topics before taking new quizzes."
                ),
                "confidence_score": 0.88,
                "priority_score": 0.89,
                "goal_similarity": 0.0,
                "source_method": trend["method"],
            }
        )
    elif trend["direction"] == "improving":
        candidates.append(
            {
                "subject_id": None,
                "subject_name": "Momentum Insight",
                "topic_id": None,
                "topic_title": None,
                "recommendation_type": "study_schedule",
                "title": "Maintain Your Upward Learning Momentum",
                "message": (
                    f"LinearRegression projects your next quiz score around "
                    f"{trend['predicted_next_score']}%. Keep spacing practice across {user.daily_study_hours}h/day."
                ),
                "confidence_score": 0.84,
                "priority_score": 0.58,
                "goal_similarity": 0.0,
                "source_method": trend["method"],
            }
        )

    ranked = sorted(candidates, key=lambda item: item["priority_score"], reverse=True)[
        :validated_limit
    ]

    if persist:
        # Remove only active (non-dismissed, non-completed) recommendations before saving fresh ones
        Recommendation.query.filter_by(
            user_id=validated_user_id, is_dismissed=False, is_completed=False
        ).delete()
        persisted_models = []
        for item in ranked:
            rec = Recommendation(
                user_id=validated_user_id,
                subject_id=item["subject_id"],
                topic_id=item["topic_id"],
                recommendation_type=item["recommendation_type"],
                title=item["title"],
                message=item["message"],
                confidence_score=item["confidence_score"],
                priority_score=item["priority_score"],
            )
            db.session.add(rec)
            persisted_models.append((rec, item))
        db.session.commit()

        # Attach database IDs while keeping transparent source_method metadata
        for rec, item in persisted_models:
            item["id"] = rec.id
            item["is_dismissed"] = rec.is_dismissed
            item["is_completed"] = rec.is_completed

    return {
        "user_id": validated_user_id,
        "recommendations": ranked,
        "quiz_readiness": readiness,
        "ml_metadata": {
            "goal_matching": "ml_tfidf_cosine_similarity",
            "readiness_scoring": readiness["method"],
            "performance_thresholds": "rule_based_mastery_tiers",
        },
    }
