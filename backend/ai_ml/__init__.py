"""AI/ML analytics, recommendation, and study-planning package."""

from backend.ai_ml.performance_analyzer import analyze_student_performance
from backend.ai_ml.quiz_generator import (
    generate_quiz_questions,
    is_topic_quiz_supported,
)
from backend.ai_ml.recommender import (
    compute_goal_topic_similarities,
    generate_recommendations,
    predict_quiz_readiness,
)
from backend.ai_ml.study_planner_ai import (
    generate_adaptive_learning_path,
    generate_smart_study_schedule,
)

__all__ = [
    "analyze_student_performance",
    "generate_quiz_questions",
    "is_topic_quiz_supported",
    "compute_goal_topic_similarities",
    "generate_recommendations",
    "predict_quiz_readiness",
    "generate_adaptive_learning_path",
    "generate_smart_study_schedule",
]
