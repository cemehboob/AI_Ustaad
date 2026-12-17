"""Integration tests for full non-AI vertical slice, idempotency, persistence, and admin publishing."""

from __future__ import annotations

import json
from pathlib import Path

from models.schemas import (
    AttemptSubmission,
    BilingualText,
    ContentStatus,
    Lesson,
    Locale,
    QuestionResponseInput,
    WorkedExample,
)


def test_seed_curriculum_meets_minimum_counts_and_bilingual_parity(env: dict) -> None:
    manifest_path = Path(__file__).resolve().parent.parent.parent / "data/seed_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["counts"]["subjects"] >= 3
    assert manifest["counts"]["lessons"] >= 9
    assert manifest["counts"]["questions"] >= 45

    content = env["content"]
    guest = env["guest"]
    subjects = content.list_subjects(guest)
    assert len(subjects) == 10
    expected_slugs = {
        "math",
        "english",
        "urdu",
        "science",
        "biology",
        "physics",
        "islamiat",
        "social_science",
        "pakistan_studies",
        "general_knowledge",
    }
    assert {s["slug"] for s in subjects} == expected_slugs

    lessons = content.list_lessons(guest, include_unpublished=False)
    assert len(lessons) == 30
    total_q = 0
    for l in lessons:
        assert l.title.en and l.title.ur
        qs = content.get_public_questions(guest, l.id)
        assert len(qs) >= 5
        total_q += len(qs)
    assert total_q == 150

    diag = content.get_diagnostic_questions(guest)
    assert 8 <= len(diag) <= 12

    # Subject-scoped diagnostic MUST return strictly questions for that subject only
    for subj_slug in ("math", "biology", "islamiat", "physics"):
        subj_diag = content.get_diagnostic_questions(guest, subject_slug=subj_slug)
        assert len(subj_diag) == 9
        for q in subj_diag:
            lesson_obj = content.get_lesson(guest, q.lesson_id)
            assert lesson_obj is not None and lesson_obj.subject_slug == subj_slug


def test_guest_and_student_full_non_ai_flow_with_idempotency(env: dict) -> None:
    assessment = env["assessment"]
    progress = env["progress"]
    guest = env["guest"]
    student = env["student1"]

    # 1. Guest completes diagnostic without persistence
    diag_qs = env["content"].get_diagnostic_questions(guest)
    diag_res = assessment.evaluate_diagnostic(
        guest, [QuestionResponseInput(question_id=q.id, answer="b") for q in diag_qs]
    )
    assert 0.0 <= diag_res.score_percent <= 100.0
    assert diag_res.recommended_lesson_id is not None

    # 2. Student submits math-l1-place-value practice with all correct answers
    sub = AttemptSubmission(
        idempotency_key="idem-math-l1-attempt-1",
        lesson_id="math-l1-place-value",
        question_set_version=1,
        responses=[
            QuestionResponseInput(question_id="math-l1-q1", answer="b"),
            QuestionResponseInput(question_id="math-l1-q2", answer="450"),
            QuestionResponseInput(question_id="math-l1-q3", answer=True),
            QuestionResponseInput(question_id="math-l1-q4", answer="65"),
            QuestionResponseInput(question_id="math-l1-q5", answer="c"),
        ],
    )
    res1 = assessment.submit_practice(student, sub)
    assert res1.score_percent == 100.0
    assert res1.persisted is True

    # 3. Duplicate submission with same idempotency_key returns exact same attempt (no duplicate row)
    res2 = assessment.submit_practice(student, sub)
    assert res2.attempt_id == res1.attempt_id

    # 4. Reload progress verifies persistence, mastery, and next lesson advancement
    summary = progress.get_own_progress(student)
    assert len(summary.recent_attempts) == 1
    assert summary.mastered_lessons == 1
    assert summary.next_recommendation is not None
    assert summary.next_recommendation.lesson_id != "math-l1-place-value"

    # 5. Bookmarks save and toggle cleanly
    assert progress.toggle_bookmark(student, "urdu-l1-huruf-alfaz") is True
    assert "urdu-l1-huruf-alfaz" in progress.get_own_progress(student).bookmarks
    assert progress.toggle_bookmark(student, "urdu-l1-huruf-alfaz") is False


def test_auth_logout_and_password_reset(env: dict) -> None:
    auth = env["auth"]
    signed_in = auth.sign_in("student1@example.com", "StrongPass123")
    assert signed_in.ok is True and signed_in.user is not None

    after_logout = auth.sign_out(signed_in.user)
    assert after_logout.is_guest is True
    assert after_logout.user_id is None

    reset = auth.request_password_reset("student1@example.com")
    assert reset.ok is True


def test_admin_draft_publish_and_audit_history(env: dict) -> None:
    content = env["content"]
    admin = env["admin"]
    student = env["student1"]

    draft = Lesson(
        id="math-l1-draft-test",
        subject_slug="math",
        level_slug="beginner",
        level_order=1,
        topic_slug="draft-topic",
        slug="math-l1-draft-test",
        version=1,
        status=ContentStatus.DRAFT,
        title=BilingualText(en="Draft Lesson", ur="مسودہ سبق"),
        objective=BilingualText(en="Obj", ur="مقصد"),
        summary=BilingualText(en="Sum", ur="خلاصہ"),
        explanation=[BilingualText(en="Body", ur="متن")],
        worked_example=WorkedExample(
            problem=BilingualText(en="P", ur="سوال"),
            steps=[BilingualText(en="S", ur="مرحلہ")],
            solution=BilingualText(en="Sol", ur="حل"),
        ),
    )
    content.save_lesson_draft(admin, draft, summary="Created draft")

    # Unpublished draft is hidden from students
    assert content.get_lesson(student, "math-l1-draft-test") is None
    assert "math-l1-draft-test" not in [l.id for l in content.list_lessons(student)]

    # Admin publishes it -> now visible to students and recorded in audit log
    content.set_lesson_status(admin, "math-l1-draft-test", ContentStatus.PUBLISHED)
    assert content.get_lesson(student, "math-l1-draft-test") is not None

    audit = content.list_audit_log(admin)
    assert len(audit) >= 2
    assert audit[0].action == "publish"
    assert audit[0].lesson_id == "math-l1-draft-test"
