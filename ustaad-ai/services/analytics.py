"""Administrator aggregate analytics service (strictly de-identified, no private learner browsing)."""

from __future__ import annotations

from typing import Any

from models.permissions import Permission, require_permission
from models.schemas import ContentStatus, UserContext
from repositories.attempts import AttemptsRepository
from repositories.lessons import LessonRepository


class AnalyticsService:
    def __init__(
        self, lesson_repo: LessonRepository, attempts_repo: AttemptsRepository
    ) -> None:
        self._lesson_repo = lesson_repo
        self._attempts_repo = attempts_repo

    def get_aggregate_overview(self, actor: UserContext) -> dict[str, Any]:
        require_permission(actor.role, Permission.READ_AGGREGATE_ANALYTICS)
        all_lessons = self._lesson_repo.list_lessons(include_unpublished=True)
        published_count = sum(
            1 for l in all_lessons if l.status == ContentStatus.PUBLISHED
        )
        draft_count = sum(1 for l in all_lessons if l.status == ContentStatus.DRAFT)
        archived_count = sum(
            1 for l in all_lessons if l.status == ContentStatus.ARCHIVED
        )
        metrics = self._attempts_repo.get_aggregate_metrics()
        return {
            "total_lessons": len(all_lessons),
            "published_lessons": published_count,
            "draft_lessons": draft_count,
            "archived_lessons": archived_count,
            **metrics,
        }
