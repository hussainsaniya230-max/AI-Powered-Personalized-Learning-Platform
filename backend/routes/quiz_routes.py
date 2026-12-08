"""Interactive quizzes, automatic scoring, and attempt review REST API blueprint."""

from datetime import datetime, timezone
import json
from flask import Blueprint, g, request

from backend.ai_ml import generate_quiz_questions
from backend.database.db import db
from backend.models import Question, Quiz, QuizAttempt, Subject, Topic, TopicProgress
from backend.utils.auth import api_error, api_success, login_required, parse_json_body
from backend.utils.validators import (
    VALID_DIFFICULTIES,
    ValidationError,
    validate_choice,
    validate_non_empty_string,
    validate_positive_int,
    validate_quiz_answers,
)

quiz_bp = Blueprint("quiz_api", __name__, url_prefix="/api/quizzes")


def _can_access_quiz(quiz: Quiz, user_id: int) -> bool:
    """Verify student can access the quiz and its parent subject."""
    if quiz.owner_id is not None and quiz.owner_id != user_id:
        return False
    if quiz.subject and quiz.subject.owner_id is not None and quiz.subject.owner_id != user_id:
        return False
    return True


def _build_performance_feedback(score_pct: float, passed: bool, passing_score: float) -> str:
    """Generate constructive, non-generic feedback based on quiz performance."""
    if score_pct >= 90.0:
        return "Outstanding mastery! You are ready to advance to higher-difficulty topics."
    if passed:
        return (
            f"Good job passing the {passing_score:.0f}% threshold. "
            "Review any missed explanations below to lock in full mastery."
        )
    return (
        f"Score ({score_pct:.1f}%) is below the {passing_score:.0f}% mastery target. "
        "Review the explanations below and schedule a focused revision session."
    )


@quiz_bp.route("", methods=["GET"])
@login_required
def list_quizzes():
    """List active quizzes visible to the student with personal best stats."""
    user = g.current_user
    subject_id_param = request.args.get("subject_id")
    difficulty = request.args.get("difficulty", "").strip().lower()
    search = request.args.get("search", "").strip().lower()

    query = (
        Quiz.query.join(Subject)
        .filter(
            Quiz.is_active.is_(True),
            Quiz.owner_id.is_(None) | (Quiz.owner_id == user.id),
            Subject.owner_id.is_(None) | (Subject.owner_id == user.id),
        )
        .order_by(Quiz.id.asc())
    )

    if subject_id_param:
        try:
            sid = validate_positive_int(subject_id_param, field="subject_id")
        except ValidationError as exc:
            return api_error(exc.message, status=400, field=exc.field)
        query = query.filter(Quiz.subject_id == sid)

    if difficulty:
        query = query.filter(Quiz.difficulty == difficulty)

    quizzes = query.all()
    if search:
        quizzes = [
            q
            for q in quizzes
            if search in q.title.lower()
            or search in q.description.lower()
            or (q.subject and search in q.subject.name.lower())
        ]

    # Aggregate user's own attempt counts & best scores per quiz
    user_attempts = QuizAttempt.query.filter_by(user_id=user.id).all()
    stats_by_quiz: dict[int, dict] = {}
    for att in user_attempts:
        entry = stats_by_quiz.setdefault(
            att.quiz_id, {"attempt_count": 0, "best_score": None, "last_passed": False}
        )
        entry["attempt_count"] += 1
        if entry["best_score"] is None or att.score_percentage > entry["best_score"]:
            entry["best_score"] = round(att.score_percentage, 1)
            entry["last_passed"] = bool(att.passed)

    payload = []
    for quiz in quizzes:
        q_dict = quiz.to_dict(include_questions=False)
        q_stats = stats_by_quiz.get(
            quiz.id, {"attempt_count": 0, "best_score": None, "last_passed": False}
        )
        q_dict.update(q_stats)
        payload.append(q_dict)

    return api_success({"quizzes": payload}, status=200)


@quiz_bp.route("", methods=["POST"])
@login_required
def create_custom_quiz():
    """Allow a student to create a custom interactive quiz for any subject/topic."""
    user = g.current_user
    body, err = parse_json_body()
    if err:
        return err

    try:
        subject_id = validate_positive_int(body.get("subject_id"), field="subject_id")
        subject = db.session.get(Subject, subject_id)
        if subject is None or (subject.owner_id is not None and subject.owner_id != user.id):
            return api_error("Subject not found or inaccessible.", status=404, field="subject_id")

        topic_id = body.get("topic_id")
        if topic_id is not None:
            topic_id = validate_positive_int(topic_id, field="topic_id")
            topic = db.session.get(Topic, topic_id)
            if topic is None or topic.subject_id != subject.id or (
                topic.owner_id is not None and topic.owner_id != user.id
            ):
                return api_error("Topic not found in this subject.", status=404, field="topic_id")

        title = validate_non_empty_string(
            body.get("title"), field="title", min_length=3, max_length=160
        )
        description = validate_non_empty_string(
            body.get("description"), field="description", min_length=3, max_length=1000
        )
        difficulty = (
            validate_choice(
                body.get("difficulty"), VALID_DIFFICULTIES, field="difficulty"
            )
            if body.get("difficulty")
            else "intermediate"
        )
        time_limit_minutes = (
            validate_positive_int(
                body.get("time_limit_minutes"), field="time_limit_minutes"
            )
            if body.get("time_limit_minutes") is not None
            else 10
        )
        passing_score = float(body.get("passing_score", 70.0))
        if passing_score < 10.0 or passing_score > 100.0:
            raise ValidationError(
                "passing_score must be between 10 and 100.", field="passing_score"
            )

        questions_raw = body.get("questions")
        if not isinstance(questions_raw, list) or not questions_raw:
            raise ValidationError(
                "questions must be a non-empty list of multiple-choice questions.",
                field="questions",
            )
    except ValidationError as exc:
        return api_error(exc.message, status=400, field=exc.field)
    except (TypeError, ValueError):
        return api_error("Invalid passing_score.", status=400, field="passing_score")

    quiz = Quiz(
        owner_id=user.id,
        subject_id=subject.id,
        topic_id=topic_id,
        title=title,
        description=description,
        difficulty=difficulty,
        time_limit_minutes=time_limit_minutes,
        passing_score=passing_score,
        is_active=True,
    )
    db.session.add(quiz)
    db.session.flush()

    try:
        for idx, q_item in enumerate(questions_raw, start=1):
            if not isinstance(q_item, dict):
                raise ValidationError("Each question must be an object.", field="questions")
            q_text = validate_non_empty_string(
                q_item.get("question_text"),
                field="question_text",
                min_length=3,
                max_length=1000,
            )
            opt_a = validate_non_empty_string(
                q_item.get("option_a"), field="option_a", min_length=1, max_length=255
            )
            opt_b = validate_non_empty_string(
                q_item.get("option_b"), field="option_b", min_length=1, max_length=255
            )
            opt_c = validate_non_empty_string(
                q_item.get("option_c"), field="option_c", min_length=1, max_length=255
            )
            opt_d = validate_non_empty_string(
                q_item.get("option_d"), field="option_d", min_length=1, max_length=255
            )
            correct = validate_choice(
                q_item.get("correct_option"), {"a", "b", "c", "d"}, field="correct_option"
            ).upper()
            explanation = (
                validate_non_empty_string(
                    q_item.get("explanation"),
                    field="explanation",
                    min_length=1,
                    max_length=1000,
                )
                if q_item.get("explanation")
                else ""
            )
            db.session.add(
                Question(
                    quiz_id=quiz.id,
                    topic_id=topic_id,
                    question_text=q_text,
                    option_a=opt_a,
                    option_b=opt_b,
                    option_c=opt_c,
                    option_d=opt_d,
                    correct_option=correct,
                    explanation=explanation,
                    order_index=idx,
                )
            )
    except ValidationError as exc:
        db.session.rollback()
        return api_error(exc.message, status=400, field=exc.field)

    db.session.commit()
    return api_success(
        {"quiz": quiz.to_dict(include_questions=True, include_answers=False)},
        message="Custom quiz created successfully.",
        status=201,
    )


@quiz_bp.route("/generate", methods=["POST"])
@login_required
def generate_ai_quiz():
    """Generate MCQ quiz questions for preview/editing before publishing to SQLite."""
    body, err = parse_json_body()
    if err:
        return err

    exclude_texts = body.get("exclude_question_texts")
    if exclude_texts is not None and not isinstance(exclude_texts, list):
        return api_error(
            "exclude_question_texts must be a list of strings.",
            status=400,
            field="exclude_question_texts",
        )

    try:
        variation_seed = int(body.get("variation_seed", 0) or 0)
    except (TypeError, ValueError):
        return api_error("variation_seed must be an integer.", status=400, field="variation_seed")

    try:
        result = generate_quiz_questions(
            user_id=g.current_user.id,
            subject_id=body.get("subject_id"),
            topic_query=body.get("topic"),
            difficulty=body.get("difficulty", "medium"),
            num_questions=body.get("num_questions", 5),
            exclude_question_texts=exclude_texts,
            variation_seed=variation_seed,
        )
    except ValidationError as exc:
        status_code = 422 if "No external LLM API key" in exc.message else 400
        return api_error(exc.message, status=status_code, field=exc.field)

    return api_success(
        result,
        message="Quiz questions generated for preview.",
        status=200,
    )


@quiz_bp.route("/<int:quiz_id>", methods=["GET"])
@login_required
def get_quiz(quiz_id: int):
    """Fetch a quiz and its questions WITHOUT revealing correct answers."""
    quiz = db.session.get(Quiz, quiz_id)
    if quiz is None or not quiz.is_active:
        return api_error("Quiz not found.", status=404)
    if not _can_access_quiz(quiz, g.current_user.id):
        return api_error("You do not have access to this quiz.", status=403)

    # Security invariant: include_answers MUST remain False before submission.
    return api_success(
        {"quiz": quiz.to_dict(include_questions=True, include_answers=False)},
        status=200,
    )


@quiz_bp.route("/<int:quiz_id>/submit", methods=["POST"])
@login_required
def submit_quiz(quiz_id: int):
    """Score submitted answers, save QuizAttempt, update mastery/XP, and return feedback."""
    user = g.current_user
    quiz = db.session.get(Quiz, quiz_id)
    if quiz is None or not quiz.is_active:
        return api_error("Quiz not found.", status=404)
    if not _can_access_quiz(quiz, user.id):
        return api_error("You do not have access to this quiz.", status=403)
    if not quiz.questions:
        return api_error("This quiz has no questions.", status=400)

    body, err = parse_json_body()
    if err:
        return err

    try:
        submitted_answers = validate_quiz_answers(body.get("answers"))
        time_taken_raw = body.get("time_taken_seconds", 0)
        try:
            time_taken_seconds = int(time_taken_raw)
        except (TypeError, ValueError) as exc:
            raise ValidationError(
                "time_taken_seconds must be a non-negative integer.",
                field="time_taken_seconds",
            ) from exc
        if time_taken_seconds < 0 or time_taken_seconds > 14400:
            raise ValidationError(
                "time_taken_seconds must be between 0 and 14400.",
                field="time_taken_seconds",
            )
    except ValidationError as exc:
        return api_error(exc.message, status=400, field=exc.field)

    valid_q_ids = {str(q.id) for q in quiz.questions}
    unknown_ids = set(submitted_answers.keys()) - valid_q_ids
    if unknown_ids:
        return api_error(
            f"Unknown question ID(s) submitted for this quiz: {sorted(unknown_ids)}.",
            status=400,
            field="answers",
        )

    correct_count = 0
    total_questions = len(quiz.questions)
    answers_breakdown: dict[str, dict] = {}
    detailed_review: list[dict] = []

    for question in quiz.questions:
        qid_str = str(question.id)
        selected = submitted_answers.get(qid_str)
        is_correct = selected == question.correct_option
        if is_correct:
            correct_count += 1

        answers_breakdown[qid_str] = {
            "selected": selected,
            "correct": question.correct_option,
            "is_correct": is_correct,
        }
        detailed_review.append(
            {
                "question_id": question.id,
                "question_text": question.question_text,
                "options": {
                    "A": question.option_a,
                    "B": question.option_b,
                    "C": question.option_c,
                    "D": question.option_d,
                },
                "selected_option": selected,
                "correct_option": question.correct_option,
                "is_correct": is_correct,
                "explanation": question.explanation,
            }
        )

    score_percentage = round((correct_count / total_questions) * 100.0, 1)
    passed = score_percentage >= quiz.passing_score
    xp_earned = correct_count * 25 + (35 if passed else 10)

    attempt = QuizAttempt(
        user_id=user.id,
        quiz_id=quiz.id,
        score_percentage=score_percentage,
        correct_count=correct_count,
        total_questions=total_questions,
        time_taken_seconds=time_taken_seconds,
        passed=passed,
        xp_earned=xp_earned,
        answers_json=json.dumps(answers_breakdown),
    )
    db.session.add(attempt)

    # Update student XP & activity
    now = datetime.now(timezone.utc)
    user.total_xp += xp_earned
    user.last_active_at = now

    # Sync linked TopicProgress if quiz targets a specific topic
    if quiz.topic_id is not None:
        progress = TopicProgress.query.filter_by(
            user_id=user.id, topic_id=quiz.topic_id
        ).first()
        if progress is None:
            progress = TopicProgress(
                user_id=user.id,
                topic_id=quiz.topic_id,
                status="completed" if passed else "in_progress",
                mastery_score=score_percentage,
                time_spent_minutes=max(1, round(time_taken_seconds / 60)),
                last_studied_at=now,
                completed_at=now if passed else None,
            )
            db.session.add(progress)
        else:
            # Blend existing mastery with latest attempt while allowing recovery
            progress.mastery_score = round(
                0.4 * progress.mastery_score + 0.6 * score_percentage, 1
            )
            progress.time_spent_minutes += max(1, round(time_taken_seconds / 60))
            progress.last_studied_at = now
            if passed:
                progress.status = "completed"
                if progress.completed_at is None:
                    progress.completed_at = now
            elif progress.status == "not_started":
                progress.status = "in_progress"

    db.session.commit()

    feedback_message = _build_performance_feedback(
        score_percentage, passed, quiz.passing_score
    )

    return api_success(
        {
            "attempt": attempt.to_dict(),
            "feedback": feedback_message,
            "review": detailed_review,
            "total_xp": user.total_xp,
        },
        message="Quiz submitted and scored successfully.",
        status=201,
    )


@quiz_bp.route("/attempts", methods=["GET"])
@login_required
def list_user_attempts():
    """List the authenticated student's own quiz attempts."""
    attempts = (
        QuizAttempt.query.filter_by(user_id=g.current_user.id)
        .order_by(QuizAttempt.completed_at.desc(), QuizAttempt.id.desc())
        .all()
    )
    return api_success({"attempts": [a.to_dict() for a in attempts]}, status=200)


@quiz_bp.route("/attempts/<int:attempt_id>", methods=["GET"])
@login_required
def get_attempt_detail(attempt_id: int):
    """Fetch a single quiz attempt with full question review (owner only)."""
    attempt = db.session.get(QuizAttempt, attempt_id)
    if attempt is None:
        return api_error("Quiz attempt not found.", status=404)
    if attempt.user_id != g.current_user.id:
        return api_error("You do not have permission to view this attempt.", status=403)

    review = []
    answers_map = attempt.answers
    if attempt.quiz:
        for question in attempt.quiz.questions:
            ans_entry = answers_map.get(str(question.id), {})
            review.append(
                {
                    "question_id": question.id,
                    "question_text": question.question_text,
                    "options": {
                        "A": question.option_a,
                        "B": question.option_b,
                        "C": question.option_c,
                        "D": question.option_d,
                    },
                    "selected_option": ans_entry.get("selected"),
                    "correct_option": question.correct_option,
                    "is_correct": ans_entry.get("is_correct", False),
                    "explanation": question.explanation,
                }
            )

    return api_success(
        {"attempt": attempt.to_dict(), "review": review},
        status=200,
    )
