"""Security tests: RBAC, cross-user isolation, role self-elevation denial, answer key hiding, SQL RLS audit."""

from __future__ import annotations

from pathlib import Path

import pytest

from models.permissions import AuthorizationError
from models.schemas import (
    AttemptSubmission,
    ContentStatus,
    QuestionResponseInput,
)


def test_cross_user_isolation_attempts_mastery_profile_bookmarks(env: dict) -> None:
    student1 = env["student1"]
    student2 = env["student2"]
    attempts_repo = env["attempts_repo"]
    profile_repo = env["profile_repo"]

    # Student 1 saves an attempt
    sub = AttemptSubmission(
        idempotency_key="idem-s1-isolation-1",
        lesson_id="math-l1-place-value",
        responses=[QuestionResponseInput(question_id="math-l1-q1", answer="b")],
    )
    env["assessment"].submit_practice(student1, sub)

    # Student 2 MUST NOT read student 1's attempts, mastery, bookmarks, or profile
    with pytest.raises(AuthorizationError):
        attempts_repo.list_attempts(student2, student1.user_id)
    with pytest.raises(AuthorizationError):
        attempts_repo.list_mastery(student2, student1.user_id)
    with pytest.raises(AuthorizationError):
        attempts_repo.list_bookmarks(student2, student1.user_id)
    with pytest.raises(AuthorizationError):
        profile_repo.get_own_profile(student2, student1.user_id)
    with pytest.raises(AuthorizationError):
        profile_repo.update_own_profile(student2, student1.user_id, {"display_name": "Hacked"})


def test_admin_cannot_browse_private_student_records(env: dict) -> None:
    admin = env["admin"]
    student1 = env["student1"]
    # Admins get aggregate analytics, NOT unrestricted browsing of private learner profiles/attempts
    with pytest.raises(AuthorizationError):
        env["profile_repo"].get_own_profile(admin, student1.user_id)
    with pytest.raises(AuthorizationError):
        env["attempts_repo"].list_attempts(admin, student1.user_id)

    # Aggregate analytics IS allowed for admin and denied for student
    agg = env["analytics"].get_aggregate_overview(admin)
    assert "published_lessons" in agg
    with pytest.raises(AuthorizationError):
        env["analytics"].get_aggregate_overview(student1)


def test_student_cannot_self_elevate_role(env: dict) -> None:
    student1 = env["student1"]
    with pytest.raises(AuthorizationError):
        env["profile_repo"].update_own_profile(
            student1, student1.user_id, {"role": "admin"}
        )


def test_student_and_guest_cannot_publish_or_read_answer_keys(env: dict) -> None:
    content = env["content"]
    student1 = env["student1"]
    guest = env["guest"]

    with pytest.raises(AuthorizationError):
        content.set_lesson_status(student1, "math-l1-place-value", ContentStatus.ARCHIVED)
    with pytest.raises(AuthorizationError):
        content.set_lesson_status(guest, "math-l1-place-value", ContentStatus.DRAFT)
    with pytest.raises(AuthorizationError):
        content.list_lessons(student1, include_unpublished=True)
    with pytest.raises(AuthorizationError):
        content.list_admin_questions(student1, "math-l1-place-value")
    with pytest.raises(AuthorizationError):
        content.list_audit_log(student1)


def test_public_questions_never_expose_answer_spec_or_explanation(env: dict) -> None:
    qs = env["content"].get_public_questions(env["student1"], "math-l1-place-value")
    assert len(qs) == 5
    for q in qs:
        dumped = q.model_dump()
        assert "answer_spec" not in dumped
        assert "explanation" not in dumped


def test_sql_migrations_enforce_rls_and_role_protection() -> None:
    mig_dir = Path(__file__).resolve().parent.parent.parent / "migrations"
    schema_sql = (mig_dir / "001_schema.sql").read_text(encoding="utf-8")
    rls_sql = (mig_dir / "002_rls.sql").read_text(encoding="utf-8")

    assert "prevent_role_self_update" in schema_sql
    assert "SET search_path = public" in schema_sql
    assert "ENABLE ROW LEVEL SECURITY" in rls_sql
    assert "CREATE OR REPLACE VIEW public.questions_public" in rls_sql
    assert "questions_admin_only" in rls_sql
    assert "profiles_select_own" in rls_sql
    assert "attempts_own_select" in rls_sql
