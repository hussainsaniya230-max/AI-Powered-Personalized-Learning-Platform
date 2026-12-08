"""AI-assisted and curriculum-grounded MCQ generator using optional LLM or Scikit-learn TF-IDF."""

import json
import os
import random
from typing import Any
import urllib.error
import urllib.request
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from backend.models import Question, Quiz, QuizAttempt, Subject, Topic, TopicProgress
from backend.utils.validators import (
    ValidationError,
    validate_non_empty_string,
    validate_positive_int,
)
from backend.database.db import db


DIFFICULTY_ALIASES = {
    "easy": "beginner",
    "beginner": "beginner",
    "medium": "intermediate",
    "intermediate": "intermediate",
    "hard": "advanced",
    "advanced": "advanced",
}

DIFFICULTY_DISPLAY = {
    "beginner": "Easy",
    "intermediate": "Medium",
    "advanced": "Hard",
}


def has_external_llm_configured() -> bool:
    """Return True if an external generative LLM API key is configured."""
    return bool(
        os.getenv("GEMINI_API_KEY", "").strip()
        or os.getenv("OPENAI_API_KEY", "").strip()
    )


def is_topic_quiz_supported(topic: Topic) -> bool:
    """Return True only when the backend can genuinely generate questions for this topic."""
    if has_external_llm_configured():
        return True
    if any(q.is_active and q.questions for q in topic.quizzes):
        return True
    has_concepts = len(topic.key_concepts) >= 2
    has_description = len((topic.description or "").strip()) >= 10
    return has_concepts and has_description


def normalize_quiz_difficulty(raw_difficulty: Any) -> str:
    """Normalize Easy/Medium/Hard or beginner/intermediate/advanced to DB canonical values."""
    if not isinstance(raw_difficulty, str):
        raise ValidationError(
            "difficulty must be Easy, Medium, or Hard.", field="difficulty"
        )
    key = raw_difficulty.strip().lower()
    if key not in DIFFICULTY_ALIASES:
        raise ValidationError(
            "difficulty must be Easy, Medium, or Hard (or beginner/intermediate/advanced).",
            field="difficulty",
        )
    return DIFFICULTY_ALIASES[key]


def _shuffle_question_options(
    question_text: str,
    correct_text: str,
    distractors: list[str],
    explanation: str,
    source_method: str,
    rng: random.Random,
) -> dict[str, Any] | None:
    """Create a 4-option MCQ with shuffled option placement and verified unique choices."""
    unique_distractors: list[str] = []
    seen = {correct_text.strip().lower()}
    for item in distractors:
        cleaned = (item or "").strip()
        if cleaned and cleaned.lower() not in seen:
            seen.add(cleaned.lower())
            unique_distractors.append(cleaned[:250])
        if len(unique_distractors) == 3:
            break

    if len(unique_distractors) < 3:
        return None

    labeled_choices = [(correct_text.strip()[:250], True)] + [
        (d, False) for d in unique_distractors
    ]
    rng.shuffle(labeled_choices)

    keys = ["A", "B", "C", "D"]
    options_map: dict[str, str] = {}
    correct_letter = "A"
    for key, (text_val, is_correct) in zip(keys, labeled_choices):
        options_map[key] = text_val
        if is_correct:
            correct_letter = key

    return {
        "question_text": question_text.strip(),
        "option_a": options_map["A"],
        "option_b": options_map["B"],
        "option_c": options_map["C"],
        "option_d": options_map["D"],
        "correct_option": correct_letter,
        "explanation": explanation.strip(),
        "source_method": source_method,
    }


def _try_external_llm_generation(
    subject_name: str,
    topic_query: str,
    difficulty_label: str,
    num_questions: int,
) -> tuple[list[dict[str, Any]] | None, str | None]:
    """Use configured external LLM API if GEMINI_API_KEY or OPENAI_API_KEY is present."""
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    openai_key = os.getenv("OPENAI_API_KEY", "").strip()

    if not gemini_key and not openai_key:
        return None, None

    prompt = (
        f"Generate exactly {num_questions} multiple-choice questions for Subject: '{subject_name}', "
        f"Topic: '{topic_query}', Difficulty: '{difficulty_label}'. "
        "Return ONLY a JSON array of objects, each with keys: "
        "question_text, option_a, option_b, option_c, option_d, correct_option (A/B/C/D), explanation."
    )

    try:
        if openai_key:
            req_body = json.dumps(
                {
                    "model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
                    "messages": [
                        {"role": "system", "content": "Output valid JSON array only."},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.4,
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                "https://api.openai.com/v1/chat/completions",
                data=req_body,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {openai_key}",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw_payload = json.loads(resp.read().decode("utf-8"))
            content = raw_payload["choices"][0]["message"]["content"]
            provider_name = "external_llm_openai"
        else:
            model_name = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{model_name}:generateContent?key={gemini_key}"
            )
            req_body = json.dumps(
                {
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"responseMimeType": "application/json"},
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                url,
                data=req_body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw_payload = json.loads(resp.read().decode("utf-8"))
            content = raw_payload["candidates"][0]["content"]["parts"][0]["text"]
            provider_name = "external_llm_gemini"

        cleaned = content.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`")
            if cleaned.lower().startswith("json"):
                cleaned = cleaned[4:].strip()
        parsed = json.loads(cleaned)
        if not isinstance(parsed, list):
            return None, None

        normalized: list[dict[str, Any]] = []
        for item in parsed[:num_questions]:
            if not isinstance(item, dict):
                continue
            correct = str(item.get("correct_option", "")).strip().upper()
            if correct not in {"A", "B", "C", "D"}:
                continue
            normalized.append(
                {
                    "question_text": str(item.get("question_text", "")).strip(),
                    "option_a": str(item.get("option_a", "")).strip()[:250],
                    "option_b": str(item.get("option_b", "")).strip()[:250],
                    "option_c": str(item.get("option_c", "")).strip()[:250],
                    "option_d": str(item.get("option_d", "")).strip()[:250],
                    "correct_option": correct,
                    "explanation": str(item.get("explanation", "")).strip(),
                    "source_method": provider_name,
                }
            )
        if normalized:
            return normalized, provider_name
    except (urllib.error.URLError, KeyError, ValueError, json.JSONDecodeError):
        return None, None

    return None, None


def _compute_tfidf_similarities(query: str, docs: list[str]) -> list[float]:
    """Compute TF-IDF cosine similarity between query and each document."""
    if not docs or not query.strip():
        return [0.0 for _ in docs]
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 1))
    try:
        matrix = vectorizer.fit_transform([query] + docs)
    except ValueError:
        return [0.0 for _ in docs]
    sims = cosine_similarity(matrix[0:1], matrix[1:]).flatten()
    return [float(np.clip(val, 0.0, 1.0)) for val in sims]


def generate_quiz_questions(
    user_id: int,
    subject_id: int,
    topic_query: str,
    difficulty: str = "medium",
    num_questions: int = 5,
    exclude_question_texts: list[str] | None = None,
    variation_seed: int = 0,
) -> dict[str, Any]:
    """Generate a draft MCQ quiz grounded in external LLM (if set) or local ML + SQLite data."""
    validated_uid = validate_positive_int(user_id, field="user_id")
    validated_sid = validate_positive_int(subject_id, field="subject_id")
    cleaned_topic = validate_non_empty_string(
        topic_query, field="topic", min_length=2, max_length=160
    )
    canonical_diff = normalize_quiz_difficulty(difficulty)
    difficulty_label = DIFFICULTY_DISPLAY[canonical_diff]

    try:
        count_int = int(num_questions)
    except (TypeError, ValueError) as exc:
        raise ValidationError(
            "num_questions must be an integer between 1 and 10.", field="num_questions"
        ) from exc
    if count_int < 1 or count_int > 10:
        raise ValidationError(
            "num_questions must be between 1 and 10.", field="num_questions"
        )

    subject = db.session.get(Subject, validated_sid)
    if subject is None or (
        subject.owner_id is not None and subject.owner_id != validated_uid
    ):
        raise ValidationError("Subject not found or inaccessible.", field="subject_id")

    # 1. Attempt real external LLM generation only if API key is configured
    llm_questions, llm_provider = _try_external_llm_generation(
        subject.name, cleaned_topic, difficulty_label, count_int
    )
    if llm_questions:
        return {
            "quiz_draft": {
                "subject_id": subject.id,
                "subject_name": subject.name,
                "topic_id": None,
                "title": f"{cleaned_topic} ({difficulty_label} AI Quiz)",
                "description": (
                    f"AI-generated {difficulty_label.lower()} assessment on {cleaned_topic} "
                    f"for {subject.name}."
                ),
                "difficulty": canonical_diff,
                "difficulty_label": difficulty_label,
                "time_limit_minutes": max(5, count_int * 2),
                "passing_score": 70.0,
                "questions": llm_questions,
            },
            "generation_metadata": {
                "llm_configured": True,
                "mode_used": llm_provider,
                "requested_count": count_int,
                "generated_count": len(llm_questions),
                "honest_notice": (
                    f"Generated dynamically via configured external LLM ({llm_provider}). "
                    "Review or edit questions before publishing."
                ),
            },
        }

    # 2. Local Genuine Alternative: Scikit-learn TF-IDF + Adaptive Weakness Ranking + Concept Synthesis
    rng = random.Random(42 + int(variation_seed))
    excluded_norm = {
        t.strip().lower() for t in (exclude_question_texts or []) if isinstance(t, str)
    }

    visible_subjects = Subject.query.filter(
        Subject.owner_id.is_(None) | (Subject.owner_id == validated_uid)
    ).all()
    visible_subject_ids = {s.id for s in visible_subjects}

    all_visible_topics = Topic.query.filter(
        Topic.subject_id.in_(visible_subject_ids),
        Topic.owner_id.is_(None) | (Topic.owner_id == validated_uid),
    ).all()
    subject_topics = [t for t in all_visible_topics if t.subject_id == subject.id]

    # Load student weakness signals (TopicProgress + past wrong answers)
    progress_by_topic = {
        p.topic_id: p
        for p in TopicProgress.query.filter_by(user_id=validated_uid).all()
    }
    missed_question_ids: set[int] = set()
    for att in QuizAttempt.query.filter_by(user_id=validated_uid).all():
        for qid_str, info in att.answers.items():
            if isinstance(info, dict) and info.get("is_correct") is False:
                try:
                    missed_question_ids.add(int(qid_str))
                except (TypeError, ValueError):
                    continue

    # Rank subject topics with TF-IDF against the entered topic string
    topic_docs = [
        f"{t.title} {t.description} {t.resource_summary} {' '.join(t.key_concepts)}"
        for t in subject_topics
    ]
    topic_sims = _compute_tfidf_similarities(cleaned_topic, topic_docs)
    topic_sim_map = {t.id: sim for t, sim in zip(subject_topics, topic_sims)}

    # Also check exact / partial title and concept matches
    query_lower = cleaned_topic.lower()
    for t in subject_topics:
        title_lower = t.title.strip().lower()
        haystack = f"{t.title} {' '.join(t.key_concepts)} {t.description}".lower()
        if title_lower == query_lower:
            topic_sim_map[t.id] = 1.0
        elif query_lower in title_lower:
            topic_sim_map[t.id] = max(topic_sim_map.get(t.id, 0.0), 0.78)
        elif query_lower in haystack:
            topic_sim_map[t.id] = max(topic_sim_map.get(t.id, 0.0), 0.52)

    ranked_topics = sorted(
        subject_topics,
        key=lambda t: (
            topic_sim_map.get(t.id, 0.0)
            + (0.12 if t.difficulty == canonical_diff else 0.0)
            + (
                0.15
                if t.id in progress_by_topic and progress_by_topic[t.id].mastery_score < 70.0
                else 0.0
            )
        ),
        reverse=True,
    )
    best_topic = (
        ranked_topics[0]
        if ranked_topics and topic_sim_map.get(ranked_topics[0].id, 0.0) >= 0.08
        else None
    )
    best_sim = topic_sim_map.get(best_topic.id, 0.0) if best_topic else 0.0

    # 2a. Rank Question Bank candidates in this subject via TF-IDF + student personalization
    subject_questions = (
        Question.query.join(Quiz)
        .filter(
            Quiz.subject_id == subject.id,
            Quiz.is_active.is_(True),
            Quiz.owner_id.is_(None) | (Quiz.owner_id == validated_uid),
        )
        .all()
    )
    q_docs = [
        " ".join(
            [
                q.question_text,
                q.explanation or "",
                q.topic.title if q.topic else "",
                " ".join(q.topic.key_concepts) if q.topic else "",
                q.quiz.title if q.quiz else "",
            ]
        )
        for q in subject_questions
    ]
    q_sims = _compute_tfidf_similarities(cleaned_topic, q_docs)

    scored_questions: list[tuple[float, Question]] = []
    for q, sim in zip(subject_questions, q_sims):
        t_sim = topic_sim_map.get(q.topic_id, 0.0) if q.topic_id else 0.0
        text_hit = 0.45 if query_lower in q.question_text.lower() else 0.0
        base_rel = max(sim, t_sim, text_hit)
        if base_rel < 0.06:
            continue
        # If the user matched a specific topic strongly, keep unrelated topics' questions out
        if (
            best_topic is not None
            and best_sim >= 0.70
            and q.topic_id is not None
            and q.topic_id != best_topic.id
            and sim < 0.28
        ):
            continue

        diff_bonus = 0.18 if (q.quiz and q.quiz.difficulty == canonical_diff) else 0.0
        weak_bonus = 0.2 if q.id in missed_question_ids else 0.0
        novelty_penalty = -0.5 if q.question_text.strip().lower() in excluded_norm else 0.0
        jitter = rng.uniform(0.0, 0.05) if variation_seed > 0 else 0.0
        scored_questions.append(
            (base_rel + diff_bonus + weak_bonus + novelty_penalty + jitter, q)
        )

    scored_questions.sort(key=lambda pair: pair[0], reverse=True)

    generated: list[dict[str, Any]] = []
    used_prompts: set[str] = set()

    for _, q in scored_questions:
        if len(generated) >= count_int:
            break
        prompt_key = q.question_text.strip().lower()
        if prompt_key in used_prompts:
            continue

        correct_map = {
            "A": q.option_a,
            "B": q.option_b,
            "C": q.option_c,
            "D": q.option_d,
        }
        correct_text = correct_map.get(q.correct_option, q.option_a)
        distractors = [v for k, v in correct_map.items() if k != q.correct_option]
        shuffled = _shuffle_question_options(
            question_text=q.question_text,
            correct_text=correct_text,
            distractors=distractors,
            explanation=q.explanation or f"Grounded in {subject.name} curriculum.",
            source_method="ml_tfidf_retrieval",
            rng=rng,
        )
        if shuffled:
            used_prompts.add(prompt_key)
            generated.append(shuffled)

    # 2b. Synthesize additional MCQs from real SQLite Topic metadata & key_concepts
    min_topic_sim = 0.45 if best_sim >= 0.70 else 0.08
    matching_topics = [
        t
        for t in ranked_topics
        if topic_sim_map.get(t.id, 0.0) >= min_topic_sim and is_topic_quiz_supported(t)
    ]
    if matching_topics and len(generated) < count_int:
        all_concepts_pool = [
            c
            for t in all_visible_topics
            for c in t.key_concepts
        ]
        all_desc_pool = [
            t.description for t in all_visible_topics if t.description
        ]
        all_summary_pool = [
            t.resource_summary for t in all_visible_topics if t.resource_summary
        ]

        synthesis_candidates: list[dict[str, Any]] = []

        for topic in matching_topics:
            concepts = topic.key_concepts
            other_concepts = [
                c for c in all_concepts_pool if c not in concepts
            ]
            rng.shuffle(other_concepts)

            other_descs = [
                d for d in all_desc_pool if d != topic.description
            ]
            rng.shuffle(other_descs)

            other_summaries = [
                s for s in all_summary_pool if s != topic.resource_summary
            ]
            rng.shuffle(other_summaries)

            # Template 1: Distinct Key Concept identification prompts
            for c_idx, concept in enumerate(concepts):
                companion = concepts[(c_idx + 1) % len(concepts)] if len(concepts) > 1 else ""
                prompt_templates = [
                    f"Which core concept is directly studied under '{topic.title}' in {subject.name}?",
                    f"In '{topic.title}', which concept pairs directly with '{companion}'?",
                    f"Which of the following is an essential sub-topic inside '{topic.title}'?",
                    f"When mastering '{topic.title}' ({subject.name}), which topic skill applies?",
                    f"Which concept is a foundational building block covered in '{topic.title}'?",
                ]
                q_text = prompt_templates[c_idx % len(prompt_templates)]
                sampled_distractors = (
                    rng.sample(other_concepts, min(len(other_concepts), 6))
                    if other_concepts
                    else []
                )
                item = _shuffle_question_options(
                    question_text=q_text,
                    correct_text=concept,
                    distractors=sampled_distractors,
                    explanation=(
                        f"'{concept}' is one of the key concepts in {topic.title}: "
                        f"{topic.description}"
                    ),
                    source_method="rule_based_concept_synthesis",
                    rng=rng,
                )
                if item:
                    synthesis_candidates.append(item)

            # Template 2: Topic learning objective match
            if topic.description and len(other_descs) >= 3:
                item = _shuffle_question_options(
                    question_text=f"Which description best defines the scope of '{topic.title}'?",
                    correct_text=topic.description,
                    distractors=other_descs,
                    explanation=(
                        topic.resource_summary
                        or f"This accurately summarizes {topic.title} ({topic.difficulty} level)."
                    ),
                    source_method="rule_based_concept_synthesis",
                    rng=rng,
                )
                if item:
                    synthesis_candidates.append(item)

            # Template 3: Recommended practice / resource summary (Medium/Hard)
            if topic.resource_summary and len(other_summaries) >= 3:
                item = _shuffle_question_options(
                    question_text=(
                        f"What is the recommended core focus when studying '{topic.title}'?"
                    ),
                    correct_text=topic.resource_summary,
                    distractors=other_summaries,
                    explanation=f"Aligned with {topic.title} study guide in {subject.name}.",
                    source_method="rule_based_concept_synthesis",
                    rng=rng,
                )
                if item:
                    synthesis_candidates.append(item)

            # Template 4: Odd-one-out concept exclusion (Hard)
            if len(concepts) >= 3 and other_concepts:
                outsider = other_concepts[0]
                item = _shuffle_question_options(
                    question_text=(
                        f"Which of the following concepts does NOT belong to '{topic.title}'?"
                    ),
                    correct_text=outsider,
                    distractors=concepts[:3],
                    explanation=(
                        f"'{outsider}' belongs to a different module, whereas "
                        f"{', '.join(concepts[:3])} are core concepts in {topic.title}."
                    ),
                    source_method="rule_based_concept_synthesis",
                    rng=rng,
                )
                if item:
                    synthesis_candidates.append(item)

        # Prefer unseen questions on regeneration before falling back
        fresh_synth = [
            s
            for s in synthesis_candidates
            if s["question_text"].lower() not in excluded_norm
        ]
        fallback_synth = [
            s
            for s in synthesis_candidates
            if s["question_text"].lower() in excluded_norm
        ]
        for cand in fresh_synth + fallback_synth:
            if len(generated) >= count_int:
                break
            key = cand["question_text"].lower()
            if key in used_prompts:
                continue
            used_prompts.add(key)
            generated.append(cand)

    # 3. Honest limitation error if no grounded curriculum/question data exists
    if not generated:
        raise ValidationError(
            f"No external LLM API key (GEMINI_API_KEY / OPENAI_API_KEY) is configured, "
            f"and no matching topics, key concepts, or question-bank records were found for "
            f"'{cleaned_topic}' in {subject.name}. Add a topic with key concepts/notes under "
            f"Courses & Topics first, or configure an external LLM API key in .env.",
            field="topic",
        )

    methods_used = sorted({q["source_method"] for q in generated})
    if len(methods_used) > 1:
        mode_used = "ml_tfidf_and_concept_synthesis"
    else:
        mode_used = methods_used[0]

    notice = (
        "No external LLM API key is configured. Questions were genuinely generated using "
        "Scikit-learn TF-IDF relevance ranking and rule-based synthesis from your SQLite "
        "curriculum/custom topics (not generative AI)."
    )
    if len(generated) < count_int:
        notice += (
            f" Found {len(generated)} grounded question(s) for '{cleaned_topic}' "
            f"(requested {count_int}). Add more key concepts to this topic or edit below."
        )

    return {
        "quiz_draft": {
            "subject_id": subject.id,
            "subject_name": subject.name,
            "topic_id": best_topic.id if best_topic else None,
            "title": f"{cleaned_topic} ({difficulty_label} Quiz)",
            "description": (
                f"Adaptive {difficulty_label.lower()} quiz on {cleaned_topic} in {subject.name}."
            ),
            "difficulty": canonical_diff,
            "difficulty_label": difficulty_label,
            "time_limit_minutes": max(5, len(generated) * 2),
            "passing_score": 70.0,
            "questions": generated,
        },
        "generation_metadata": {
            "llm_configured": False,
            "mode_used": mode_used,
            "methods_used": methods_used,
            "requested_count": count_int,
            "generated_count": len(generated),
            "honest_notice": notice,
        },
    }
