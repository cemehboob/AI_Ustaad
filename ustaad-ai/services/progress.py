"""Student progress, completion tracking, bookmarks, and mastery summaries."""

from __future__ import annotations

from dataclasses import dataclass

from models.permissions import Permission, require_permission
from models.schemas import (
    AttemptResult,
    LearningRecommendation,
    MasteryAction,
    MasteryRecord,
    UserContext,
)
from repositories.attempts import AttemptsRepository
from repositories.lessons import LessonRepository
from services.learning_path import LearningPathService


@dataclass
class ProgressSummary:
    total_published_lessons: int
    attempted_lessons: int
    mastered_lessons: int
    completion_percent: float
    recent_attempts: list[AttemptResult]
    mastery_records: list[MasteryRecord]
    bookmarks: list[str]
    next_recommendation: LearningRecommendation | None


class ProgressService:
    def __init__(
        self,
        lesson_repo: LessonRepository,
        attempts_repo: AttemptsRepository,
        learning_path_service: LearningPathService,
    ) -> None:
        self._lesson_repo = lesson_repo
        self._attempts_repo = attempts_repo
        self._learning_path = learning_path_service

    def get_own_progress(self, actor: UserContext) -> ProgressSummary:
        published = self._lesson_repo.list_lessons(include_unpublished=False)
        total_published = len(published)
        recommendation = self._learning_path.recommend_next_lesson(actor)

        if not actor.is_authenticated or not actor.user_id:
            return ProgressSummary(
                total_published_lessons=total_published,
                attempted_lessons=0,
                mastered_lessons=0,
                completion_percent=0.0,
                recent_attempts=[],
                mastery_records=[],
                bookmarks=[],
                next_recommendation=recommendation,
            )

        require_permission(actor.role, Permission.READ_OWN_PROGRESS)
        attempts = self._attempts_repo.list_attempts(actor, actor.user_id)
        mastery = self._attempts_repo.list_mastery(actor, actor.user_id)
        bookmarks = self._attempts_repo.list_bookmarks(actor, actor.user_id)

        attempted_ids = {a.lesson_id for a in attempts}
        mastered_ids = {
            m.lesson_id for m in mastery if m.action == MasteryAction.ADVANCE
        }
        completion_pct = (
            round((len(mastered_ids) / total_published) * 100.0, 1)
            if total_published > 0
            else 0.0
        )

        return ProgressSummary(
            total_published_lessons=total_published,
            attempted_lessons=len(attempted_ids),
            mastered_lessons=len(mastered_ids),
            completion_percent=completion_pct,
            recent_attempts=attempts[:20],
            mastery_records=mastery,
            bookmarks=bookmarks,
            next_recommendation=recommendation,
        )

    def toggle_bookmark(self, actor: UserContext, lesson_id: str) -> bool:
        if not actor.is_authenticated or not actor.user_id:
            raise PermissionError("Sign in to save bookmarks.")
        require_permission(actor.role, Permission.READ_OWN_PROGRESS)
        return self._attempts_repo.toggle_bookmark(actor, actor.user_id, lesson_id)
