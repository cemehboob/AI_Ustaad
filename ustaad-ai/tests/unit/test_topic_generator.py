"""Tests for Admin-only Topic Generator, per-subject approval rules, and RBAC enforcement."""

from __future__ import annotations

import pytest

from models.permissions import AuthorizationError
from models.schemas import ContentStatus
from services.topic_generator import TopicGeneratorConfig, TopicGeneratorService


def test_student_and_guest_cannot_access_topic_generator(env: dict) -> None:
    svc = TopicGeneratorService(lesson_repo=env["lesson_repo"])
    for actor in (env["guest"], env["student1"]):
        with pytest.raises(AuthorizationError):
            svc.get_config(actor)
        with pytest.raises(AuthorizationError):
            svc.save_config(actor, TopicGeneratorConfig())
        with pytest.raises(AuthorizationError):
            svc.generate_topics_now(actor, subjects=["math"], count_per_subject=1)


def test_admin_generates_ten_topics_per_subject_with_per_subject_approval(env: dict) -> None:
    lesson_repo = env["lesson_repo"]
    content = env["content"]
    admin = env["admin"]
    student = env["student1"]

    svc = TopicGeneratorService(lesson_repo=lesson_repo)
    cfg = TopicGeneratorConfig(
        mode="automatic",
        topics_per_subject=10,
        target_subjects=["math", "islamiat"],
        approval_required_by_subject={
            "math": False,      # Auto-publish immediately
            "islamiat": True,   # Approval required (save as draft)
        },
    )
    svc.save_config(admin, cfg)

    before_math_pub = len(content.list_lessons(student, subject_slug="math"))
    before_isl_pub = len(content.list_lessons(student, subject_slug="islamiat"))

    res = svc.generate_topics_now(admin)
    assert res["total_created"] == 20
    assert res["published_count"] == 10
    assert res["draft_count"] == 10

    # Math auto-published -> student immediately sees 10 new lessons
    after_math_pub = len(content.list_lessons(student, subject_slug="math"))
    assert after_math_pub == before_math_pub + 10

    # Islamiat requires approval -> hidden from student, visible as DRAFT to admin
    after_isl_pub = len(content.list_lessons(student, subject_slug="islamiat"))
    assert after_isl_pub == before_isl_pub

    admin_isl_all = content.list_lessons(admin, subject_slug="islamiat", include_unpublished=True)
    draft_isl = [l for l in admin_isl_all if l.status == ContentStatus.DRAFT]
    assert len(draft_isl) == 10

    # Each generated lesson has 5 objective questions and audit entries were recorded
    sample_id = res["created_ids"][0]
    assert len(lesson_repo.get_private_questions_internal(sample_id)) == 5
    assert len(content.list_audit_log(admin)) >= 20
