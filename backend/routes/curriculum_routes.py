"""Custom Courses, Subjects, and Topics REST API blueprint."""

import json
from flask import Blueprint, g, request

from backend.ai_ml.quiz_generator import is_topic_quiz_supported
from backend.database.db import db
from backend.models import Course, Subject, Topic, TopicProgress
from backend.utils.auth import (
    api_error,
    api_success,
    login_required,
    parse_json_body,
    slugify,
)
from backend.utils.validators import (
    VALID_DIFFICULTIES,
    ValidationError,
    validate_choice,
    validate_non_empty_string,
    validate_positive_int,
)

curriculum_bp = Blueprint("curriculum_api", __name__, url_prefix="/api")


def _unique_slug(model_cls, owner_id: int, base_title: str) -> str:
    """Generate a unique slug within the owner's namespace."""
    base = slugify(base_title)
    candidate = base
    suffix = 2
    while (
        model_cls.query.filter_by(owner_id=owner_id, slug=candidate).first() is not None
        or model_cls.query.filter_by(owner_id=None, slug=candidate).first() is not None
    ):
        candidate = f"{base}-{suffix}"
        suffix += 1
    return candidate


def _unique_topic_slug(subject_id: int, base_title: str) -> str:
    """Generate a unique topic slug inside a subject."""
    base = slugify(base_title, fallback="topic")
    candidate = base
    suffix = 2
    while Topic.query.filter_by(subject_id=subject_id, slug=candidate).first() is not None:
        candidate = f"{base}-{suffix}"
        suffix += 1
    return candidate


def _can_view_resource(owner_id: int | None, user_id: int) -> bool:
    """Shared resources (owner_id=None) or user-owned resources are readable."""
    return owner_id is None or owner_id == user_id


# ---------------------------------------------------------------------------
# Custom Courses CRUD
# ---------------------------------------------------------------------------


@curriculum_bp.route("/courses", methods=["GET"])
@login_required
def list_courses():
    """List courses visible to the current student with optional stream/search filters."""
    user = g.current_user
    stream = request.args.get("stream", "").strip()
    search = request.args.get("search", "").strip().lower()
    include_subjects = request.args.get("include_subjects", "false").lower() == "true"

    query = Course.query.filter(
        Course.owner_id.is_(None) | (Course.owner_id == user.id)
    ).order_by(Course.created_at.desc())

    if stream:
        query = query.filter(Course.educational_stream.ilike(f"%{stream}%"))

    courses = query.all()
    if search:
        courses = [
            c
            for c in courses
            if search in c.title.lower()
            or search in c.description.lower()
            or search in c.educational_stream.lower()
        ]

    return api_success(
        {"courses": [c.to_dict(include_subjects=include_subjects) for c in courses]},
        status=200,
    )


@curriculum_bp.route("/courses", methods=["POST"])
@login_required
def create_course():
    """Create a custom course for any academic, professional, or self-study stream."""
    user = g.current_user
    body, err = parse_json_body()
    if err:
        return err

    try:
        title = validate_non_empty_string(
            body.get("title"), field="title", min_length=2, max_length=140
        )
        description = (
            validate_non_empty_string(
                body.get("description"), field="description", min_length=1, max_length=1000
            )
            if body.get("description")
            else ""
        )
        educational_stream = (
            validate_non_empty_string(
                body.get("educational_stream"),
                field="educational_stream",
                min_length=2,
                max_length=100,
            )
            if body.get("educational_stream")
            else user.educational_background
        )
        learning_goal = (
            validate_non_empty_string(
                body.get("learning_goal"),
                field="learning_goal",
                min_length=2,
                max_length=255,
            )
            if body.get("learning_goal")
            else ""
        )
        difficulty_level = (
            validate_choice(
                body.get("difficulty_level"),
                VALID_DIFFICULTIES,
                field="difficulty_level",
            )
            if body.get("difficulty_level")
            else "intermediate"
        )
        accent_color = (
            validate_non_empty_string(
                body.get("accent_color"), field="accent_color", min_length=4, max_length=30
            )
            if body.get("accent_color")
            else "#6366f1"
        )
    except ValidationError as exc:
        return api_error(exc.message, status=400, field=exc.field)

    course = Course(
        owner_id=user.id,
        title=title,
        slug=_unique_slug(Course, user.id, title),
        description=description,
        educational_stream=educational_stream,
        learning_goal=learning_goal,
        difficulty_level=difficulty_level,
        accent_color=accent_color,
    )
    db.session.add(course)
    db.session.commit()

    return api_success(
        {"course": course.to_dict(include_subjects=True)},
        message="Custom course created successfully.",
        status=201,
    )


@curriculum_bp.route("/courses/<int:course_id>", methods=["GET"])
@login_required
def get_course(course_id: int):
    """Fetch a single course visible to the student."""
    course = db.session.get(Course, course_id)
    if course is None:
        return api_error("Course not found.", status=404)
    if not _can_view_resource(course.owner_id, g.current_user.id):
        return api_error("You do not have permission to view this course.", status=403)
    return api_success({"course": course.to_dict(include_subjects=True)}, status=200)


@curriculum_bp.route("/courses/<int:course_id>", methods=["PUT", "PATCH"])
@login_required
def update_course(course_id: int):
    """Update a custom course owned by the authenticated student."""
    user = g.current_user
    course = db.session.get(Course, course_id)
    if course is None:
        return api_error("Course not found.", status=404)
    if course.owner_id != user.id:
        return api_error("You can only modify your own custom courses.", status=403)

    body, err = parse_json_body()
    if err:
        return err

    try:
        if "title" in body:
            course.title = validate_non_empty_string(
                body["title"], field="title", min_length=2, max_length=140
            )
        if "description" in body:
            course.description = (
                validate_non_empty_string(
                    body["description"], field="description", min_length=1, max_length=1000
                )
                if body["description"]
                else ""
            )
        if "educational_stream" in body:
            course.educational_stream = validate_non_empty_string(
                body["educational_stream"],
                field="educational_stream",
                min_length=2,
                max_length=100,
            )
        if "learning_goal" in body:
            course.learning_goal = (
                validate_non_empty_string(
                    body["learning_goal"],
                    field="learning_goal",
                    min_length=2,
                    max_length=255,
                )
                if body["learning_goal"]
                else ""
            )
        if "difficulty_level" in body:
            course.difficulty_level = validate_choice(
                body["difficulty_level"], VALID_DIFFICULTIES, field="difficulty_level"
            )
        if "accent_color" in body:
            course.accent_color = validate_non_empty_string(
                body["accent_color"], field="accent_color", min_length=4, max_length=30
            )
    except ValidationError as exc:
        return api_error(exc.message, status=400, field=exc.field)

    db.session.commit()
    return api_success(
        {"course": course.to_dict(include_subjects=True)},
        message="Course updated successfully.",
        status=200,
    )


@curriculum_bp.route("/courses/<int:course_id>", methods=["DELETE"])
@login_required
def delete_course(course_id: int):
    """Delete a custom course owned by the authenticated student."""
    course = db.session.get(Course, course_id)
    if course is None:
        return api_error("Course not found.", status=404)
    if course.owner_id != g.current_user.id:
        return api_error("You can only delete your own custom courses.", status=403)

    db.session.delete(course)
    db.session.commit()
    return api_success(message="Course deleted successfully.", status=200)


# ---------------------------------------------------------------------------
# Subjects CRUD (Shared + Custom)
# ---------------------------------------------------------------------------


@curriculum_bp.route("/subjects", methods=["GET"])
@login_required
def list_subjects():
    """List subjects visible to the student, optionally filtered by course/category/search."""
    user = g.current_user
    course_id_param = request.args.get("course_id")
    category = request.args.get("category", "").strip()
    search = request.args.get("search", "").strip().lower()
    include_topics = request.args.get("include_topics", "false").lower() == "true"
    custom_only = request.args.get("custom_only", "false").lower() == "true"

    query = Subject.query.filter(
        (Subject.owner_id == user.id)
        if custom_only
        else (Subject.owner_id.is_(None) | (Subject.owner_id == user.id))
    ).order_by(Subject.id.asc())

    if course_id_param:
        try:
            cid = validate_positive_int(course_id_param, field="course_id")
        except ValidationError as exc:
            return api_error(exc.message, status=400, field=exc.field)
        query = query.filter(Subject.course_id == cid)

    if category:
        query = query.filter(Subject.category.ilike(f"%{category}%"))

    subjects = query.all()
    if search:
        subjects = [
            s
            for s in subjects
            if search in s.name.lower()
            or search in s.description.lower()
            or search in s.category.lower()
        ]

    progress_by_topic = {
        p.topic_id: p.to_dict()
        for p in TopicProgress.query.filter_by(user_id=user.id).all()
    }

    serialized = []
    for subj in subjects:
        item = subj.to_dict(include_topics=False)
        if include_topics:
            visible_topics = [
                t
                for t in subj.topics
                if _can_view_resource(t.owner_id, user.id)
            ]
            item["topics"] = [
                {
                    **t.to_dict(),
                    "progress": progress_by_topic.get(t.id),
                    "quiz_supported": is_topic_quiz_supported(t),
                }
                for t in visible_topics
            ]
            item["topic_count"] = len(visible_topics)
        serialized.append(item)

    return api_success({"subjects": serialized}, status=200)


@curriculum_bp.route("/subjects", methods=["POST"])
@login_required
def create_subject():
    """Create a custom subject in any discipline, optionally linked to a custom course."""
    user = g.current_user
    body, err = parse_json_body()
    if err:
        return err

    try:
        name = validate_non_empty_string(
            body.get("name"), field="name", min_length=2, max_length=100
        )
        description = validate_non_empty_string(
            body.get("description"), field="description", min_length=3, max_length=1000
        )
        category = (
            validate_non_empty_string(
                body.get("category"), field="category", min_length=2, max_length=60
            )
            if body.get("category")
            else "Custom"
        )
        difficulty_level = (
            validate_choice(
                body.get("difficulty_level"),
                VALID_DIFFICULTIES,
                field="difficulty_level",
            )
            if body.get("difficulty_level")
            else "intermediate"
        )
        icon = (
            validate_non_empty_string(
                body.get("icon"), field="icon", min_length=2, max_length=50
            )
            if body.get("icon")
            else "book-open"
        )
        accent_color = (
            validate_non_empty_string(
                body.get("accent_color"), field="accent_color", min_length=4, max_length=30
            )
            if body.get("accent_color")
            else "#6366f1"
        )
        course_id = body.get("course_id")
        if course_id is not None:
            course_id = validate_positive_int(course_id, field="course_id")
            course = db.session.get(Course, course_id)
            if course is None:
                return api_error("Parent course not found.", status=404, field="course_id")
            if course.owner_id is not None and course.owner_id != user.id:
                return api_error(
                    "You can only attach subjects to your own courses.",
                    status=403,
                    field="course_id",
                )
    except ValidationError as exc:
        return api_error(exc.message, status=400, field=exc.field)

    subject = Subject(
        owner_id=user.id,
        course_id=course_id,
        name=name,
        slug=_unique_slug(Subject, user.id, name),
        description=description,
        category=category,
        difficulty_level=difficulty_level,
        icon=icon,
        accent_color=accent_color,
    )
    db.session.add(subject)
    db.session.commit()

    return api_success(
        {"subject": subject.to_dict(include_topics=True)},
        message="Custom subject created successfully.",
        status=201,
    )


@curriculum_bp.route("/subjects/<int:subject_id>", methods=["GET"])
@login_required
def get_subject(subject_id: int):
    """Fetch a subject with its accessible topics and the student's progress."""
    user = g.current_user
    subject = db.session.get(Subject, subject_id)
    if subject is None:
        return api_error("Subject not found.", status=404)
    if not _can_view_resource(subject.owner_id, user.id):
        return api_error("You do not have permission to view this subject.", status=403)

    progress_by_topic = {
        p.topic_id: p.to_dict()
        for p in TopicProgress.query.filter_by(user_id=user.id).all()
    }
    visible_topics = [
        {**t.to_dict(), "progress": progress_by_topic.get(t.id)}
        for t in subject.topics
        if _can_view_resource(t.owner_id, user.id)
    ]

    data = subject.to_dict(include_topics=False)
    data["topics"] = visible_topics
    data["topic_count"] = len(visible_topics)
    return api_success({"subject": data}, status=200)


@curriculum_bp.route("/subjects/<int:subject_id>", methods=["PUT", "PATCH"])
@login_required
def update_subject(subject_id: int):
    """Update a custom subject owned by the authenticated student."""
    user = g.current_user
    subject = db.session.get(Subject, subject_id)
    if subject is None:
        return api_error("Subject not found.", status=404)
    if subject.owner_id != user.id:
        return api_error("You can only edit your own custom subjects.", status=403)

    body, err = parse_json_body()
    if err:
        return err

    try:
        if "name" in body:
            subject.name = validate_non_empty_string(
                body["name"], field="name", min_length=2, max_length=100
            )
        if "description" in body:
            subject.description = validate_non_empty_string(
                body["description"], field="description", min_length=3, max_length=1000
            )
        if "category" in body:
            subject.category = validate_non_empty_string(
                body["category"], field="category", min_length=2, max_length=60
            )
        if "difficulty_level" in body:
            subject.difficulty_level = validate_choice(
                body["difficulty_level"], VALID_DIFFICULTIES, field="difficulty_level"
            )
        if "accent_color" in body:
            subject.accent_color = validate_non_empty_string(
                body["accent_color"], field="accent_color", min_length=4, max_length=30
            )
        if "icon" in body:
            subject.icon = validate_non_empty_string(
                body["icon"], field="icon", min_length=2, max_length=50
            )
        if "course_id" in body:
            cid = body["course_id"]
            if cid is None:
                subject.course_id = None
            else:
                cid = validate_positive_int(cid, field="course_id")
                course = db.session.get(Course, cid)
                if course is None or (course.owner_id is not None and course.owner_id != user.id):
                    return api_error("Target course not found.", status=404, field="course_id")
                subject.course_id = cid
    except ValidationError as exc:
        return api_error(exc.message, status=400, field=exc.field)

    db.session.commit()
    return api_success(
        {"subject": subject.to_dict(include_topics=True)},
        message="Subject updated successfully.",
        status=200,
    )


@curriculum_bp.route("/subjects/<int:subject_id>", methods=["DELETE"])
@login_required
def delete_subject(subject_id: int):
    """Delete a custom subject owned by the authenticated student."""
    subject = db.session.get(Subject, subject_id)
    if subject is None:
        return api_error("Subject not found.", status=404)
    if subject.owner_id != g.current_user.id:
        return api_error("You can only delete your own custom subjects.", status=403)

    db.session.delete(subject)
    db.session.commit()
    return api_success(message="Subject deleted successfully.", status=200)


# ---------------------------------------------------------------------------
# Topics CRUD (Shared + Custom)
# ---------------------------------------------------------------------------


@curriculum_bp.route("/topics", methods=["GET"])
@login_required
def list_topics():
    """List topics visible to the authenticated student."""
    user = g.current_user
    subject_id_param = request.args.get("subject_id")
    difficulty = request.args.get("difficulty", "").strip().lower()
    search = request.args.get("search", "").strip().lower()

    query = (
        Topic.query.join(Subject)
        .filter(
            Subject.owner_id.is_(None) | (Subject.owner_id == user.id),
            Topic.owner_id.is_(None) | (Topic.owner_id == user.id),
        )
        .order_by(Topic.subject_id.asc(), Topic.order_index.asc())
    )

    if subject_id_param:
        try:
            sid = validate_positive_int(subject_id_param, field="subject_id")
        except ValidationError as exc:
            return api_error(exc.message, status=400, field=exc.field)
        query = query.filter(Topic.subject_id == sid)

    if difficulty:
        query = query.filter(Topic.difficulty == difficulty)

    topics = query.all()
    if search:
        topics = [
            t
            for t in topics
            if search in t.title.lower()
            or search in t.description.lower()
            or any(search in kc.lower() for kc in t.key_concepts)
        ]

    progress_by_topic = {
        p.topic_id: p.to_dict()
        for p in TopicProgress.query.filter_by(user_id=user.id).all()
    }
    return api_success(
        {
            "topics": [
                {
                    **t.to_dict(),
                    "progress": progress_by_topic.get(t.id),
                    "quiz_supported": is_topic_quiz_supported(t),
                }
                for t in topics
            ]
        },
        status=200,
    )


@curriculum_bp.route("/topics", methods=["POST"])
@login_required
def create_topic():
    """Add a custom topic under a shared or user-owned subject."""
    user = g.current_user
    body, err = parse_json_body()
    if err:
        return err

    try:
        subject_id = validate_positive_int(body.get("subject_id"), field="subject_id")
        subject = db.session.get(Subject, subject_id)
        if subject is None:
            return api_error("Subject not found.", status=404, field="subject_id")
        if subject.owner_id is not None and subject.owner_id != user.id:
            return api_error(
                "You do not have permission to add topics to this subject.", status=403
            )

        title = validate_non_empty_string(
            body.get("title"), field="title", min_length=2, max_length=140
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
        estimated_minutes = (
            validate_positive_int(
                body.get("estimated_minutes"), field="estimated_minutes"
            )
            if body.get("estimated_minutes") is not None
            else 45
        )
        if estimated_minutes > 600:
            raise ValidationError(
                "estimated_minutes cannot exceed 600.", field="estimated_minutes"
            )

        resource_summary = (
            validate_non_empty_string(
                body.get("resource_summary"),
                field="resource_summary",
                min_length=1,
                max_length=1500,
            )
            if body.get("resource_summary")
            else ""
        )

        key_concepts_raw = body.get("key_concepts", [])
        if not isinstance(key_concepts_raw, list) or not all(
            isinstance(c, str) for c in key_concepts_raw
        ):
            raise ValidationError(
                "key_concepts must be an array of strings.", field="key_concepts"
            )
        key_concepts = [c.strip() for c in key_concepts_raw if c.strip()]

        next_order = (
            max((t.order_index for t in subject.topics), default=0) + 1
            if body.get("order_index") is None
            else validate_positive_int(body.get("order_index"), field="order_index")
        )
    except ValidationError as exc:
        return api_error(exc.message, status=400, field=exc.field)

    topic = Topic(
        owner_id=user.id,
        subject_id=subject.id,
        title=title,
        slug=_unique_topic_slug(subject.id, title),
        description=description,
        difficulty=difficulty,
        order_index=next_order,
        estimated_minutes=estimated_minutes,
        resource_summary=resource_summary,
        key_concepts_json=json.dumps(key_concepts),
    )
    db.session.add(topic)
    db.session.commit()

    return api_success(
        {"topic": topic.to_dict()},
        message="Custom topic created successfully.",
        status=201,
    )


@curriculum_bp.route("/topics/<int:topic_id>", methods=["GET"])
@login_required
def get_topic(topic_id: int):
    """Fetch a single topic and the student's progress."""
    user = g.current_user
    topic = db.session.get(Topic, topic_id)
    if topic is None:
        return api_error("Topic not found.", status=404)
    if not _can_view_resource(topic.owner_id, user.id) or (
        topic.subject and not _can_view_resource(topic.subject.owner_id, user.id)
    ):
        return api_error("You do not have permission to view this topic.", status=403)

    progress = TopicProgress.query.filter_by(user_id=user.id, topic_id=topic.id).first()
    return api_success(
        {
            "topic": {
                **topic.to_dict(),
                "progress": progress.to_dict() if progress else None,
            }
        },
        status=200,
    )


@curriculum_bp.route("/topics/<int:topic_id>", methods=["PUT", "PATCH"])
@login_required
def update_topic(topic_id: int):
    """Update a custom topic owned by the authenticated student."""
    user = g.current_user
    topic = db.session.get(Topic, topic_id)
    if topic is None:
        return api_error("Topic not found.", status=404)
    if topic.owner_id != user.id:
        return api_error("You can only edit your own custom topics.", status=403)

    body, err = parse_json_body()
    if err:
        return err

    try:
        if "title" in body:
            topic.title = validate_non_empty_string(
                body["title"], field="title", min_length=2, max_length=140
            )
        if "description" in body:
            topic.description = validate_non_empty_string(
                body["description"], field="description", min_length=3, max_length=1000
            )
        if "difficulty" in body:
            topic.difficulty = validate_choice(
                body["difficulty"], VALID_DIFFICULTIES, field="difficulty"
            )
        if "estimated_minutes" in body:
            mins = validate_positive_int(
                body["estimated_minutes"], field="estimated_minutes"
            )
            if mins > 600:
                raise ValidationError(
                    "estimated_minutes cannot exceed 600.", field="estimated_minutes"
                )
            topic.estimated_minutes = mins
        if "resource_summary" in body:
            topic.resource_summary = (
                validate_non_empty_string(
                    body["resource_summary"],
                    field="resource_summary",
                    min_length=1,
                    max_length=1500,
                )
                if body["resource_summary"]
                else ""
            )
        if "key_concepts" in body:
            if not isinstance(body["key_concepts"], list) or not all(
                isinstance(c, str) for c in body["key_concepts"]
            ):
                raise ValidationError(
                    "key_concepts must be an array of strings.", field="key_concepts"
                )
            topic.key_concepts = [c.strip() for c in body["key_concepts"] if c.strip()]
        if "order_index" in body:
            topic.order_index = validate_positive_int(
                body["order_index"], field="order_index"
            )
    except ValidationError as exc:
        return api_error(exc.message, status=400, field=exc.field)

    db.session.commit()
    return api_success(
        {"topic": topic.to_dict()},
        message="Topic updated successfully.",
        status=200,
    )


@curriculum_bp.route("/topics/<int:topic_id>", methods=["DELETE"])
@login_required
def delete_topic(topic_id: int):
    """Delete a custom topic owned by the authenticated student."""
    topic = db.session.get(Topic, topic_id)
    if topic is None:
        return api_error("Topic not found.", status=404)
    if topic.owner_id != g.current_user.id:
        return api_error("You can only delete your own custom topics.", status=403)

    db.session.delete(topic)
    db.session.commit()
    return api_success(message="Topic deleted successfully.", status=200)
