"""Unit and integration tests for the AI-assisted & curriculum-grounded Quiz Generator."""

import io
import json
import pytest

from backend import create_app
from backend.ai_ml.quiz_generator import generate_quiz_questions
from backend.database.db import db
from backend.database.seed import seed_database
from backend.models import Subject, User
from backend.utils.validators import ValidationError


@pytest.fixture()
def app():
    """Isolated Flask app with seeded curriculum."""
    test_app = create_app(config_name="testing", auto_seed=False)
    with test_app.app_context():
        seed_database(include_demo_user=True)
        yield test_app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def test_generate_quiz_from_seeded_curriculum(app):
    """Verify Scikit-learn TF-IDF retrieval + concept synthesis on seeded subjects."""
    demo = User.query.filter_by(username="alex_morgan").first()
    py_subj = Subject.query.filter_by(slug="python-algorithms").first()

    result = generate_quiz_questions(
        user_id=demo.id,
        subject_id=py_subj.id,
        topic_query="Python Data Structures",
        difficulty="Easy",
        num_questions=5,
    )

    draft = result["quiz_draft"]
    meta = result["generation_metadata"]

    assert meta["llm_configured"] is False
    assert draft["difficulty"] == "beginner"
    assert draft["difficulty_label"] == "Easy"
    assert len(draft["questions"]) == 5

    for q in draft["questions"]:
        opts = [q["option_a"], q["option_b"], q["option_c"], q["option_d"]]
        assert all(isinstance(o, str) and len(o) > 0 for o in opts)
        assert len(set(opts)) == 4
        assert q["correct_option"] in {"A", "B", "C", "D"}
        assert len(q["explanation"]) > 0
        assert q["source_method"] in {"ml_tfidf_retrieval", "rule_based_concept_synthesis"}


def test_generate_and_publish_from_custom_topic_and_privacy(app):
    """Verify student custom topic generates MCQs, publishes to DB, scores, and stays private."""
    client_a = app.test_client()
    client_b = app.test_client()

    client_a.post(
        "/api/auth/register",
        json={
            "full_name": "Dr. Tara Lin",
            "username": "tara_pharm",
            "email": "tara@med.edu",
            "password": "PharmPass#2026",
            "educational_background": "Pharmacology",
        },
    )
    client_b.post(
        "/api/auth/register",
        json={
            "full_name": "Samira Khan",
            "username": "samira_cs",
            "email": "samira@cs.edu",
            "password": "CsPass#2026",
        },
    )

    # Create custom subject & topic with key concepts
    subj = client_a.post(
        "/api/subjects",
        json={
            "name": "Clinical Pharmacology",
            "description": "Drug absorption, metabolism, and therapeutic dosing.",
            "category": "Medicine",
        },
    ).get_json()["data"]["subject"]

    client_a.post(
        "/api/topics",
        json={
            "subject_id": subj["id"],
            "title": "Pharmacokinetics & Half-Life",
            "description": "ADME processes governing drug concentration over time.",
            "difficulty": "intermediate",
            "resource_summary": "Compare first-order clearance and steady-state plasma levels.",
            "key_concepts": ["Bioavailability", "Half-Life", "First-Pass Metabolism", "Clearance"],
        },
    )

    # Generate 4 MCQs via REST API
    gen_res = client_a.post(
        "/api/quizzes/generate",
        json={
            "subject_id": subj["id"],
            "topic": "Pharmacokinetics",
            "difficulty": "Hard",
            "num_questions": 4,
        },
    )
    assert gen_res.status_code == 200
    payload = gen_res.get_json()["data"]
    assert payload["generation_metadata"]["llm_configured"] is False
    questions = payload["quiz_draft"]["questions"]
    assert len(questions) == 4

    # Regenerate excluding first question prompt
    regen_res = client_a.post(
        "/api/quizzes/generate",
        json={
            "subject_id": subj["id"],
            "topic": "Pharmacokinetics",
            "difficulty": "Hard",
            "num_questions": 4,
            "exclude_question_texts": [questions[0]["question_text"]],
            "variation_seed": 2,
        },
    )
    assert regen_res.status_code == 200
    regen_questions = regen_res.get_json()["data"]["quiz_draft"]["questions"]
    assert len(regen_questions) == 4

    # Edit first question & publish to SQLite
    edited_questions = list(questions)
    edited_questions[0]["explanation"] = "Edited by student before publishing."
    pub_res = client_a.post(
        "/api/quizzes",
        json={
            "subject_id": subj["id"],
            "topic_id": payload["quiz_draft"]["topic_id"],
            "title": payload["quiz_draft"]["title"],
            "description": payload["quiz_draft"]["description"],
            "difficulty": payload["quiz_draft"]["difficulty"],
            "time_limit_minutes": 8,
            "passing_score": 50,
            "questions": edited_questions,
        },
    )
    assert pub_res.status_code == 201
    quiz_id = pub_res.get_json()["data"]["quiz"]["id"]

    # Answers remain hidden before submission; Student B is forbidden
    assert client_b.get(f"/api/quizzes/{quiz_id}").status_code == 403
    take_res = client_a.get(f"/api/quizzes/{quiz_id}")
    assert take_res.status_code == 200
    live_qs = take_res.get_json()["data"]["quiz"]["questions"]
    assert all("correct_option" not in q for q in live_qs)

    # Submit exact correct answers from preview -> 100%
    answer_map = {
        str(live_q["id"]): orig_q["correct_option"]
        for live_q, orig_q in zip(live_qs, edited_questions)
    }
    sub_res = client_a.post(
        f"/api/quizzes/{quiz_id}/submit",
        json={"answers": answer_map, "time_taken_seconds": 75},
    )
    assert sub_res.status_code == 201
    assert sub_res.get_json()["data"]["attempt"]["score_percentage"] == 100.0
    assert sub_res.get_json()["data"]["review"][0]["explanation"] == "Edited by student before publishing."


def test_honest_limitation_when_no_llm_and_unmatched_topic(app, client):
    """Verify backend returns honest 422 explanation rather than fake questions."""
    client.post(
        "/api/auth/register",
        json={
            "full_name": "Leo Vance",
            "username": "leo_v",
            "email": "leo@uni.edu",
            "password": "LeoPass#2026",
        },
    )
    subj = client.post(
        "/api/subjects",
        json={
            "name": "Astrophysics",
            "description": "Stellar evolution and cosmology.",
            "category": "Physics",
        },
    ).get_json()["data"]["subject"]

    res = client.post(
        "/api/quizzes/generate",
        json={
            "subject_id": subj["id"],
            "topic": "Quantum Chromodynamics",
            "difficulty": "Medium",
            "num_questions": 5,
        },
    )
    assert res.status_code == 422
    assert "No external LLM API key" in res.get_json()["error"]

    with pytest.raises(ValidationError):
        generate_quiz_questions(user_id=1, subject_id=99999, topic_query="Vectors")


def test_optional_external_llm_provider_path(app, monkeypatch):
    """Verify optional external LLM JSON parsing works cleanly when API key is configured."""
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-mocked-key")

    class _MockHttpResponse:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def read(self):
            mock_mcqs = [
                {
                    "question_text": "Which particle mediates the strong nuclear force?",
                    "option_a": "Gluon",
                    "option_b": "Photon",
                    "option_c": "W Boson",
                    "option_d": "Graviton",
                    "correct_option": "A",
                    "explanation": "Gluons mediate the strong interaction in QCD.",
                }
            ]
            return json.dumps(
                {"choices": [{"message": {"content": json.dumps(mock_mcqs)}}]}
            ).encode("utf-8")

    monkeypatch.setattr("urllib.request.urlopen", lambda req, timeout=20: _MockHttpResponse())

    demo = User.query.filter_by(username="alex_morgan").first()
    subj = Subject.query.first()
    result = generate_quiz_questions(
        user_id=demo.id,
        subject_id=subj.id,
        topic_query="Quantum Chromodynamics",
        difficulty="Hard",
        num_questions=1,
    )
    assert result["generation_metadata"]["llm_configured"] is True
    assert result["generation_metadata"]["mode_used"] == "external_llm_openai"
    assert result["quiz_draft"]["questions"][0]["correct_option"] == "A"


def test_quizzes_page_renders_ai_generator_ui(client):
    """Verify /quizzes HTML contains the AI Quiz Generator form and preview controls."""
    client.post(
        "/api/auth/login",
        json={"identifier": "alex_morgan", "password": "Student@123"},
    )
    page = client.get("/quizzes")
    assert page.status_code == 200
    assert b'id="ai-quiz-config-form"' in page.data
    assert b'id="ai-quiz-topic-select"' in page.data
    assert b'id="ai-quiz-custom-topic-group"' in page.data
    assert b'id="generate-quiz-btn"' in page.data
    assert b'id="regenerate-quiz-btn"' in page.data

    css_res = client.get("/static/css/components.css")
    assert css_res.status_code == 200
    assert b".quiz-preview-card" in css_res.data
    assert b".quiz-preview-textarea" in css_res.data
    css_res.close()

    js_res = client.get("/static/js/pages/quizzes.js")
    assert js_res.status_code == 200
    assert b"autoResizeTextarea" in js_res.data
    assert b"Correct Answer" in js_res.data
    assert b"Option ${opt.key}" in js_res.data
    assert b"quiz_supported" in js_res.data
    assert b"Enter Custom Topic" in js_res.data
    js_res.close()


def test_multiple_python_and_cross_subject_topics_generation(app, client):
    """Verify expanded topics across Python and all subjects generate topic-relevant MCQs."""
    client.post(
        "/api/auth/login",
        json={"identifier": "alex_morgan", "password": "Student@123"},
    )

    subj_res = client.get("/api/subjects?include_topics=true")
    assert subj_res.status_code == 200
    subjects = subj_res.get_json()["data"]["subjects"]
    by_slug = {s["slug"]: s for s in subjects}

    py_titles = {t["title"] for t in by_slug["python-algorithms"]["topics"]}
    expected_python = {
        "Variables and Data Types",
        "Operators",
        "Conditional Statements",
        "Loops",
        "Functions",
        "Strings",
        "Lists and Tuples",
        "Sets and Dictionaries",
        "List and Dictionary Comprehensions",
        "Exception Handling",
        "File Handling",
        "Object-Oriented Programming",
        "Modules and Packages",
        "Recursion",
        "Searching and Sorting",
        "Time and Space Complexity",
    }
    assert expected_python.issubset(py_titles)
    assert all(t["quiz_supported"] is True for t in by_slug["python-algorithms"]["topics"])

    # Generate quizzes across multiple distinct Python topics and verify strict relevance
    for topic_name in [
        "Variables and Data Types",
        "Loops",
        "Functions",
        "Exception Handling",
        "Object-Oriented Programming",
        "Time and Space Complexity",
    ]:
        gen = client.post(
            "/api/quizzes/generate",
            json={
                "subject_id": by_slug["python-algorithms"]["id"],
                "topic": topic_name,
                "difficulty": "Medium",
                "num_questions": 5,
            },
        )
        assert gen.status_code == 200
        draft = gen.get_json()["data"]["quiz_draft"]
        assert len(draft["questions"]) == 5
        assert any(
            topic_name.lower() in (q["question_text"] + " " + q["explanation"]).lower()
            for q in draft["questions"]
        )

    # Verify expanded topics across other subjects also generate 5 relevant questions
    cross_subject_checks = [
        ("data-science-ml", "Pandas DataFrames & Grouping"),
        ("web-engineering", "HTTP Lifecycle, Headers & Status Codes"),
        ("mathematics-linear-algebra", "Descriptive Statistics & Distributions"),
        ("database-systems-sql", "Window Functions & Analytics"),
    ]
    for slug, topic_title in cross_subject_checks:
        gen = client.post(
            "/api/quizzes/generate",
            json={
                "subject_id": by_slug[slug]["id"],
                "topic": topic_title,
                "difficulty": "Easy",
                "num_questions": 5,
            },
        )
        assert gen.status_code == 200
        assert len(gen.get_json()["data"]["quiz_draft"]["questions"]) == 5


def test_unsupported_custom_topic_excluded_from_supported_list(app, client):
    """Verify topics lacking concepts/content are flagged quiz_supported=False."""
    client.post(
        "/api/auth/register",
        json={
            "full_name": "Nora Reid",
            "username": "nora_r",
            "email": "nora@edu.org",
            "password": "NoraPass#2026",
        },
    )
    subj = client.post(
        "/api/subjects",
        json={
            "name": "Philosophy",
            "description": "Ethics and metaphysics.",
            "category": "Humanities",
        },
    ).get_json()["data"]["subject"]

    # Topic with no key concepts -> not supported for automated synthesis
    client.post(
        "/api/topics",
        json={
            "subject_id": subj["id"],
            "title": "Stoic Ethics Draft",
            "description": "Placeholder notes only.",
            "key_concepts": [],
        },
    )

    topics = client.get(f"/api/topics?subject_id={subj['id']}").get_json()["data"]["topics"]
    assert len(topics) == 1
    assert topics[0]["quiz_supported"] is False

    gen = client.post(
        "/api/quizzes/generate",
        json={
            "subject_id": subj["id"],
            "topic": "Stoic Ethics Draft",
            "difficulty": "Easy",
            "num_questions": 3,
        },
    )
    assert gen.status_code == 422
    assert "No external LLM API key" in gen.get_json()["error"]
