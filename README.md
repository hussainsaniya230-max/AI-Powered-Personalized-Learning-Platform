# LuminaAI — AI-Powered Personalized Learning Platform

A full-stack, SaaS-style personalized learning platform built with **Python Flask**, **SQLite**, **Scikit-learn**, **Chart.js**, and modern **HTML5 / CSS3 / JavaScript**. Designed for students across **any educational background** (Computer Science, Medicine, Business & Finance, Law, Engineering, Fine Arts, or Self-Study) with animated rainbow glassmorphism UI and persisted Light/Dark themes.

---

## Key Features

- **Secure Authentication & Data Privacy:** Student registration, salted password hashing (`Werkzeug`), HTTPOnly session cookies, and strict per-user ownership isolation across custom courses, quiz attempts, study plans, and recommendations.
- **Personalized Student Dashboard:** Live KPI cards (quiz average, topic completion, XP & streak, study hours logged), Chart.js visualizations, recent quiz history, and upcoming focus blocks.
- **Custom Courses, Subjects & Topics:** Create, edit, and delete custom courses, subjects, and modules tailored to any academic or professional stream, plus track topic mastery and completion.
- **Interactive Timed Quizzes & Custom Quiz Builder:** Take timed multiple-choice quizzes (with answers strictly hidden prior to submission), get instant automated scoring with per-question explanations, or publish custom quizzes for your own subjects.
- **Smart Study Planner & Timetable:** Schedule manual study sessions with automatic `409 Conflict` overlap protection, or generate collision-free weekly timetables calibrated to your daily study hours and weak topics.
- **Scikit-learn AI/ML Engine (Transparently Labeled):**
  - `LinearRegression`: Forecasts next-quiz score trajectory when 3+ chronological quiz attempts exist.
  - `StandardScaler` + `KMeans`: Clusters assessed subjects into data-driven mastery tiers (`High Mastery`, `Consolidating`, `Needs Priority Focus`).
  - `TfidfVectorizer` + `cosine_similarity`: Aligns curriculum and custom topics with each student's individual learning goal.
  - `LogisticRegression`: Predicts quiz pass probability when mixed pass/fail attempt history exists (falling back transparently to rule-based heuristics during cold start).
- **Learning Analytics & Progress Reports:** Interactive Chart.js Bar, Radar, Doughnut, and Forecast Line charts, subject-wise breakdowns, strength/weakness highlights, and print-ready reporting.
- **Adaptive Learning Paths & Recommendations:** Dynamic milestone roadmaps (global or per-subject) synchronized with topic progress, paired with ML vs. Rule-Based provenance tags.
- **Modern SaaS UI/UX:** Glassmorphism surfaces, animated rainbow aurora backdrop and glow borders, Light/Dark mode toggle saved in `localStorage`, skeleton loaders, inline form validation, and toast notifications.

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | HTML5, CSS3 (Custom Properties, Glassmorphism, Responsive Grid), Vanilla JavaScript, Chart.js v4 |
| **Backend** | Python 3.13, Flask 3.1, Flask-SQLAlchemy, Werkzeug Security |
| **Database** | SQLite (with `PRAGMA foreign_keys=ON` enforcement) |
| **AI / ML** | Scikit-learn (`LinearRegression`, `KMeans`, `StandardScaler`, `TfidfVectorizer`, `LogisticRegression`), NumPy |
| **Testing** | Pytest |

---

## Folder Structure

```text
AI powered personalized Learning Platform/
├── .env.example                    # Environment configuration template
├── .gitignore                      # Ignores venv, .env, SQLite DBs, and caches
├── README.md                       # Project documentation
├── requirements.txt                # Python package dependencies
├── run.py                          # Flask entry point
├── backend/
│   ├── __init__.py                 # Flask application factory, CLI & error handlers
│   ├── config.py                   # Development, Testing, and Production configs
│   ├── ai_ml/                      # Scikit-learn analytics & planner AI
│   │   ├── __init__.py
│   │   ├── performance_analyzer.py
│   │   ├── recommender.py
│   │   └── study_planner_ai.py
│   ├── database/                   # SQLite connection, migrations & seed script
│   │   ├── __init__.py
│   │   ├── db.py
│   │   └── seed.py
│   ├── models/                     # SQLAlchemy relational models
│   │   ├── __init__.py
│   │   ├── user.py
│   │   ├── subject.py              # Course, Subject, Topic, TopicProgress
│   │   ├── quiz.py                 # Quiz, Question, QuizAttempt
│   │   ├── study_plan.py           # StudySession, LearningPath, LearningPathStep
│   │   └── recommendation.py
│   ├── routes/                     # Modular Flask Blueprints
│   │   ├── __init__.py
│   │   ├── page_routes.py          # Jinja2 HTML views
│   │   ├── auth_routes.py
│   │   ├── dashboard_routes.py
│   │   ├── curriculum_routes.py
│   │   ├── quiz_routes.py
│   │   ├── planner_routes.py
│   │   └── analytics_routes.py
│   └── utils/                      # Auth decorators & input validators
│       ├── __init__.py
│       ├── auth.py
│       └── validators.py
├── frontend/
│   ├── static/
│   │   ├── css/                    # theme.css, main.css, components.css
│   │   ├── img/
│   │   └── js/                     # theme.js, ui.js, charts.js & pages/*.js
│   └── templates/
│       ├── base.html
│       ├── auth/                   # login.html, register.html
│       ├── components/             # sidebar.html, topbar.html
│       └── pages/                  # dashboard, courses, quizzes, planner, analytics, learning_paths, profile, 404
├── instance/                       # Local SQLite DB location (gitignored)
└── tests/                          # Automated unit, API, frontend & E2E tests
    ├── test_database_and_models.py
    ├── test_ai_ml.py
    ├── test_api_routes.py
    ├── test_frontend_pages.py
    └── test_e2e_journey.py
```

---

## Installation Instructions

### 1. Clone the repository & enter the project folder
```powershell
git clone <your-repo-url>
cd "AI powered personalized Learning Platform"
```

### 2. Create and activate a virtual environment
**Windows PowerShell:**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```
**macOS / Linux:**
```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Python dependencies
```powershell
pip install -r requirements.txt
```

### 4. Configure environment variables
```powershell
Copy-Item .env.example .env
```
*(On macOS/Linux: `cp .env.example .env`.)* Update `SECRET_KEY` in `.env` with a strong random string before production use.

---

## Database Setup

- On first startup, `create_app()` automatically initializes `instance/learning_platform.db`, creates all tables (`users`, `courses`, `subjects`, `topics`, `topic_progress`, `quizzes`, `questions`, `quiz_attempts`, `study_sessions`, `learning_paths`, `learning_path_steps`, `recommendations`), and seeds initial curriculum data (5 subjects, 20 topics, 7 quizzes, 35 questions) plus a demo student.
- To run seeding manually at any time (idempotent):
  ```powershell
  flask --app run seed-db
  ```

---

## How to Run the Application

```powershell
python run.py
```
Then open your browser at:
`http://127.0.0.1:5000`

### Running Automated Tests
```powershell
pytest -v
```

---

## Demo Account Information

You can register your own account for any educational stream, or sign in with the seeded demo student:

- **Username:** `alex_morgan`
- **Email:** `alex@lumina.ai`
- **Password:** `Student@123`

---

## API Overview

All JSON endpoints return a consistent `{ "status": "success" | "error", ... }` envelope:

- **System:** `GET /api/health`
- **Authentication:** `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`
- **Dashboard & Profile:** `GET /api/dashboard`, `GET/PUT/PATCH /api/profile`, `POST/PUT/PATCH /api/topics/<id>/progress`
- **Custom Curriculum:** `GET/POST /api/courses`, `GET/PUT/PATCH/DELETE /api/courses/<id>`, `GET/POST /api/subjects`, `GET/PUT/PATCH/DELETE /api/subjects/<id>`, `GET/POST /api/topics`, `GET/PUT/PATCH/DELETE /api/topics/<id>`
- **Quizzes:** `GET/POST /api/quizzes`, `GET /api/quizzes/<id>` *(answers omitted)*, `POST /api/quizzes/<id>/submit`, `GET /api/quizzes/attempts`, `GET /api/quizzes/attempts/<id>`
- **Study Planner:** `GET/POST /api/planner/sessions`, `PUT/PATCH/DELETE /api/planner/sessions/<id>`, `POST /api/planner/generate`
- **Analytics, Paths & AI:** `GET /api/analytics/overview`, `GET /api/analytics/subjects`, `GET /api/analytics/reports`, `GET /api/recommendations`, `POST /api/recommendations/generate`, `PATCH/PUT /api/recommendations/<id>`, `GET /api/learning-paths`, `POST /api/learning-paths/generate`, `PATCH/PUT /api/learning-paths/<path_id>/steps/<step_id>`

---

## Screenshots

*(Add rendered screenshots of your local workspace under `docs/screenshots/` and link them below)*

- **Student Dashboard (Dark & Light Mode):** KPI cards, Subject Mastery Bar Chart, and LinearRegression Forecast Line Chart.
- **Courses, Subjects & Topics Explorer:** Custom multi-stream course creation and inline topic progress updates.
- **Interactive Quiz Runner:** Timed multiple-choice interface and post-submission explanation review.
- **Smart Study Planner:** Collision-free timetable and AI schedule generator.
- **Analytics & Adaptive Learning Paths:** Radar/Doughnut charts, K-Means mastery tiers, and ML-tagged recommendation cards.

---

## Future Improvements

- Spaced-repetition (SM-2) flashcard decks tied to weak topics.
- Exportable CSV/PDF study reports and calendar `.ics` feed export for the study timetable.
- Collaborative study groups and instructor-published course templates.
- Optional LLM-powered explanation tutoring alongside the local Scikit-learn engine.
