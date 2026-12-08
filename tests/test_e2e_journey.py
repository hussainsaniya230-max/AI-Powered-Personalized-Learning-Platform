"""Complete end-to-end student journey and multi-user privacy verification tests."""

from datetime import date
import pytest

from backend import create_app
from backend.database.db import db
from backend.database.seed import seed_database


@pytest.fixture()
def app():
    """Isolated Flask app with seeded curriculum."""
    test_app = create_app(config_name="testing", auto_seed=False)
    with test_app.app_context():
        seed_database(include_demo_user=True)
        yield test_app
        db.session.remove()
        db.drop_all()


def test_complete_student_journey_and_privacy(app):
    """Simulate a full student lifecycle from registration to logout and cross-user isolation."""
    student_client = app.test_client()
    peer_client = app.test_client()

    # 1. Registration & initial dashboard loading
    reg = student_client.post(
        "/api/auth/register",
        json={
            "full_name": "Nadia Patel",
            "username": "nadia_bio",
            "email": "nadia@bio.edu",
            "password": "BioStudent#2026",
            "educational_background": "Molecular Biology",
            "learning_goal": "Master Genetics, Cell Signaling, and Biochemical Pathways",
            "daily_study_hours": 2.5,
            "preferred_difficulty": "intermediate",
        },
    )
    assert reg.status_code == 201
    assert student_client.get("/dashboard").status_code == 200

    dash = student_client.get("/api/dashboard")
    assert dash.status_code == 200
    assert dash.get_json()["data"]["user"]["educational_background"] == "Molecular Biology"

    # 2. Custom course, subject, and topic creation
    course = student_client.post(
        "/api/courses",
        json={
            "title": "Cellular & Molecular Biology",
            "educational_stream": "Molecular Biology",
            "learning_goal": "Understand DNA replication and metabolic regulation",
            "difficulty_level": "intermediate",
            "description": "Core biology track.",
        },
    )
    assert course.status_code == 201
    course_id = course.get_json()["data"]["course"]["id"]

    subject = student_client.post(
        "/api/subjects",
        json={
            "course_id": course_id,
            "name": "Molecular Genetics",
            "category": "Biology",
            "description": "Gene expression, transcription, and epigenetics.",
        },
    )
    assert subject.status_code == 201
    subject_id = subject.get_json()["data"]["subject"]["id"]

    topic = student_client.post(
        "/api/topics",
        json={
            "subject_id": subject_id,
            "title": "CRISPR-Cas9 Gene Editing",
            "description": "Guide RNA design and double-strand break repair.",
            "difficulty": "intermediate",
            "estimated_minutes": 50,
            "key_concepts": ["sgRNA", "PAM Sequence", "NHEJ", "HDR"],
        },
    )
    assert topic.status_code == 201
    topic_id = topic.get_json()["data"]["topic"]["id"]

    # 3. Custom quiz creation, answer-hiding check, submission & scoring
    quiz = student_client.post(
        "/api/quizzes",
        json={
            "subject_id": subject_id,
            "topic_id": topic_id,
            "title": "CRISPR Mechanisms Quiz",
            "description": "Assess understanding of Cas9 targeting.",
            "difficulty": "intermediate",
            "passing_score": 50,
            "questions": [
                {
                    "question_text": "What sequence motif is required adjacent to the Cas9 target site?",
                    "option_a": "TATA box",
                    "option_b": "PAM sequence",
                    "option_c": "Poly-A tail",
                    "option_d": "Shine-Dalgarno",
                    "correct_option": "B",
                    "explanation": "Cas9 requires a Protospacer Adjacent Motif (PAM) to bind and cleave DNA.",
                },
                {
                    "question_text": "Which repair pathway introduces precise edits using a donor template?",
                    "option_a": "NHEJ",
                    "option_b": "Base excision",
                    "option_c": "Homology-Directed Repair (HDR)",
                    "option_d": "Mismatch repair",
                    "correct_option": "C",
                    "explanation": "HDR uses a homologous DNA template for precise knock-in editing.",
                },
            ],
        },
    )
    assert quiz.status_code == 201
    quiz_id = quiz.get_json()["data"]["quiz"]["id"]

    fetched = student_client.get(f"/api/quizzes/{quiz_id}").get_json()["data"]["quiz"]
    assert all("correct_option" not in q for q in fetched["questions"])

    submit = student_client.post(
        f"/api/quizzes/{quiz_id}/submit",
        json={
            "answers": {
                str(fetched["questions"][0]["id"]): "B",
                str(fetched["questions"][1]["id"]): "A",
            },
            "time_taken_seconds": 120,
        },
    )
    assert submit.status_code == 201
    assert submit.get_json()["data"]["attempt"]["score_percentage"] == 50.0
    attempt_id = submit.get_json()["data"]["attempt"]["id"]

    # 4. Study planner manual session + AI timetable generation
    today_str = date.today().isoformat()
    manual_sess = student_client.post(
        "/api/planner/sessions",
        json={
            "subject_id": subject_id,
            "topic_id": topic_id,
            "title": "Review HDR vs NHEJ diagrams",
            "scheduled_date": today_str,
            "start_time": "17:00",
            "duration_minutes": 60,
            "priority": "high",
        },
    )
    assert manual_sess.status_code == 201

    ai_plan = student_client.post(
        "/api/planner/generate",
        json={"days": 3, "start_date": today_str, "preferred_start_hour": 17},
    )
    assert ai_plan.status_code == 201
    assert ai_plan.get_json()["data"]["sessions_generated"] >= 3

    # 5. Analytics, progress report, AI recommendations & learning paths
    ov = student_client.get("/api/analytics/overview")
    assert ov.status_code == 200
    assert ov.get_json()["data"]["overall_summary"]["total_attempts"] == 1

    rep = student_client.get("/api/analytics/reports")
    assert rep.status_code == 200

    recs = student_client.post("/api/recommendations/generate", json={"limit": 5})
    assert recs.status_code == 200
    assert len(recs.get_json()["data"]["recommendations"]) >= 1

    lpath = student_client.post(
        "/api/learning-paths/generate",
        json={"subject_id": subject_id, "max_steps": 4},
    )
    assert lpath.status_code == 201
    assert lpath.get_json()["data"]["learning_path"]["steps"][0]["topic_id"] == topic_id

    # 6. Profile update
    prof = student_client.patch(
        "/api/profile",
        json={"daily_study_hours": 3.0, "learning_goal": "Prepare for Genetics final exam"},
    )
    assert prof.status_code == 200
    assert prof.get_json()["data"]["user"]["daily_study_hours"] == 3.0

    # 7. Peer student privacy verification
    peer_login = peer_client.post(
        "/api/auth/login",
        json={"identifier": "alex_morgan", "password": "Student@123"},
    )
    assert peer_login.status_code == 200
    assert peer_client.get(f"/api/courses/{course_id}").status_code == 403
    assert peer_client.get(f"/api/subjects/{subject_id}").status_code == 403
    assert peer_client.get(f"/api/topics/{topic_id}").status_code == 403
    assert peer_client.get(f"/api/quizzes/{quiz_id}").status_code == 403
    assert peer_client.get(f"/api/quizzes/attempts/{attempt_id}").status_code == 403

    # 8. Logout
    assert student_client.post("/api/auth/logout").status_code == 200
    assert student_client.get("/api/auth/me").status_code == 401
    assert student_client.get("/dashboard", follow_redirects=False).status_code == 302
