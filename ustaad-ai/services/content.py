"""Curriculum content service with server-side RBAC enforcement and audit logging."""

from __future__ import annotations

from typing import Any

from models.permissions import Permission, require_permission
from models.schemas import (
    ContentAuditEntry,
    ContentStatus,
    Lesson,
    QuestionPrivate,
    QuestionPublic,
    UserContext,
)
from repositories.lessons import LessonRepository


class ContentService:
    def __init__(self, lesson_repo: LessonRepository) -> None:
        self._repo = lesson_repo

    def list_subjects(self, actor: UserContext) -> list[dict[str, Any]]:
        require_permission(actor.role, Permission.READ_PUBLISHED_CONTENT)
        return self._repo.list_subjects()

    def list_lessons(
        self,
        actor: UserContext,
        *,
        subject_slug: str | None = None,
        level_slug: str | None = None,
        include_unpublished: bool = False,
    ) -> list[Lesson]:
        require_permission(actor.role, Permission.READ_PUBLISHED_CONTENT)
        if include_unpublished:
            require_permission(actor.role, Permission.MANAGE_CURRICULUM)
        return self._repo.list_lessons(
            include_unpublished=include_unpublished,
            subject_slug=subject_slug,
            level_slug=level_slug,
        )

    def get_lesson(
        self, actor: UserContext, lesson_id: str, *, include_unpublished: bool = False
    ) -> Lesson | None:
        require_permission(actor.role, Permission.READ_PUBLISHED_CONTENT)
        if include_unpublished:
            require_permission(actor.role, Permission.MANAGE_CURRICULUM)
        return self._repo.get_lesson(lesson_id, include_unpublished=include_unpublished)

    def get_public_questions(
        self, actor: UserContext, lesson_id: str
    ) -> list[QuestionPublic]:
        """Always returns student-safe QuestionPublic objects (never includes answer_spec)."""
        require_permission(actor.role, Permission.READ_PUBLISHED_CONTENT)
        return self._repo.get_public_questions(lesson_id, include_unpublished=False)

    def get_diagnostic_questions(
        self, actor: UserContext, subject_slug: str | None = None
    ) -> list[QuestionPublic]:
        require_permission(actor.role, Permission.READ_PUBLISHED_CONTENT)
        return self._repo.get_diagnostic_public_questions(subject_slug=subject_slug)

    # --- Admin-only curriculum lifecycle operations ---
    def save_lesson_draft(
        self, actor: UserContext, lesson: Lesson, *, summary: str = "Updated lesson draft"
    ) -> Lesson:
        require_permission(actor.role, Permission.MANAGE_CURRICULUM)
        existing = self._repo.get_lesson(lesson.id, include_unpublished=True)
        action = "update" if existing else "create"
        if existing:
            lesson.version = existing.version + 1
        return self._repo.upsert_lesson(
            lesson,
            actor_user_id=actor.user_id or "admin",
            action=action,
            summary=summary,
        )

    def set_lesson_status(
        self,
        actor: UserContext,
        lesson_id: str,
        new_status: ContentStatus,
        *,
        summary: str | None = None,
    ) -> Lesson:
        require_permission(actor.role, Permission.PUBLISH_CURRICULUM)
        lesson = self._repo.get_lesson(lesson_id, include_unpublished=True)
        if not lesson:
            raise ValueError(f"Lesson '{lesson_id}' not found.")
        lesson.status = new_status
        lesson.version += 1
        action_map = {
            ContentStatus.PUBLISHED: "publish",
            ContentStatus.DRAFT: "unpublish",
            ContentStatus.ARCHIVED: "archive",
        }
        return self._repo.upsert_lesson(
            lesson,
            actor_user_id=actor.user_id or "admin",
            action=action_map[new_status],
            summary=summary or f"Status changed to {new_status.value}",
        )

    def list_admin_questions(
        self, actor: UserContext, lesson_id: str
    ) -> list[QuestionPrivate]:
        require_permission(actor.role, Permission.READ_ANSWER_KEYS)
        return self._repo.get_private_questions_internal(lesson_id)

    def save_admin_question(
        self, actor: UserContext, question: QuestionPrivate
    ) -> QuestionPrivate:
        require_permission(actor.role, Permission.MANAGE_CURRICULUM)
        return self._repo.upsert_question(question)

    def list_audit_log(
        self, actor: UserContext, limit: int = 50
    ) -> list[ContentAuditEntry]:
        require_permission(actor.role, Permission.READ_CONTENT_AUDIT)
        return self._repo.list_audit_entries(limit=limit)
