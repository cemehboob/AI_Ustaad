"""Adaptive learning path and mastery recommendation heuristics.

NOTE: Placement thresholds (0-39 beginner, 40-74 developing, 75-100 advancing) and
mastery thresholds (latest 3 attempts: <60 remediate, 60-79 reinforce, >=80 advance)
are configurable heuristics for self-paced guidance — NOT formally validated pedagogy
or official grade placements.
"""

from __future__ import annotations

from dataclasses import dataclass

from models.schemas import (
    AttemptResult,
    BilingualText,
    LearningRecommendation,
    Lesson,
    MasteryAction,
    MasteryRecord,
    PlacementLevel,
    UserContext,
)
from repositories.attempts import AttemptsRepository
from repositories.lessons import LessonRepository


@dataclass(frozen=True)
class AdaptationConfig:
    """Configurable heuristic thresholds (not validated pedagogy)."""

    beginner_max: float = 39.99
    developing_max: float = 74.99
    mastery_window: int = 3
    remediate_below: float = 60.0
    advance_at_or_above: float = 80.0


DEFAULT_ADAPTATION_CONFIG = AdaptationConfig()


def determine_placement_level(
    overall_score: float,
    subject_scores: dict[str, float] | None = None,
    config: AdaptationConfig = DEFAULT_ADAPTATION_CONFIG,
) -> PlacementLevel:
    """Map diagnostic percentage to suggested starting level, guarding prerequisite gaps."""
    if overall_score <= config.beginner_max:
        return PlacementLevel.BEGINNER
    if overall_score <= config.developing_max:
        return PlacementLevel.DEVELOPING
    # Prerequisite-gap guard: if any core subject is still < 40%, place at developing
    if subject_scores and any(s < 40.0 for s in subject_scores.values()):
        return PlacementLevel.DEVELOPING
    return PlacementLevel.ADVANCING


def compute_mastery_record(
    lesson: Lesson,
    attempts: list[AttemptResult],
    config: AdaptationConfig = DEFAULT_ADAPTATION_CONFIG,
) -> MasteryRecord:
    """Compute mastery action from the latest N attempts on a lesson."""
    recent = [a.score_percent for a in attempts[: config.mastery_window]]
    avg_score = round(sum(recent) / len(recent), 2) if recent else 0.0
    if not recent or avg_score < config.remediate_below:
        action = MasteryAction.REMEDIATE
    elif avg_score < config.advance_at_or_above:
        action = MasteryAction.REINFORCE
    else:
        action = MasteryAction.ADVANCE
    return MasteryRecord(
        lesson_id=lesson.id,
        subject_slug=lesson.subject_slug,
        level_slug=lesson.level_slug,
        attempts_count=len(attempts),
        recent_scores=recent,
        average_recent_score=avg_score,
        action=action,
    )


class LearningPathService:
    def __init__(
        self,
        lesson_repo: LessonRepository,
        attempts_repo: AttemptsRepository,
        config: AdaptationConfig = DEFAULT_ADAPTATION_CONFIG,
    ) -> None:
        self._lesson_repo = lesson_repo
        self._attempts_repo = attempts_repo
        self._config = config

    def pick_starting_lesson_id(
        self,
        placement: PlacementLevel,
        subject_scores: dict[str, float],
        preferred_subject: str | None = None,
    ) -> str | None:
        lessons = self._lesson_repo.list_lessons(include_unpublished=False)
        if not lessons:
            return None
        target_subject = preferred_subject
        if not target_subject and subject_scores:
            target_subject = min(subject_scores, key=lambda s: subject_scores[s])
        for lesson in lessons:
            if (
                lesson.subject_slug == target_subject
                and lesson.level_slug == placement.value
            ):
                return lesson.id
        for lesson in lessons:
            if lesson.level_slug == placement.value:
                return lesson.id
        return lessons[0].id

    def recommend_next_lesson(
        self, actor: UserContext, preferred_subject: str | None = None
    ) -> LearningRecommendation | None:
        lessons = self._lesson_repo.list_lessons(
            include_unpublished=False, subject_slug=preferred_subject
        )
        if not lessons:
            lessons = self._lesson_repo.list_lessons(include_unpublished=False)
        if not lessons:
            return None

        mastery_map: dict[str, MasteryRecord] = {}
        if actor.is_authenticated and actor.user_id:
            for rec in self._attempts_repo.list_mastery(actor, actor.user_id):
                mastery_map[rec.lesson_id] = rec

        # 1. If any attempted lesson needs remediation, prioritize it first
        for lesson in lessons:
            rec = mastery_map.get(lesson.id)
            if rec and rec.action == MasteryAction.REMEDIATE:
                return LearningRecommendation(
                    lesson_id=lesson.id,
                    lesson_title=lesson.title,
                    subject_slug=lesson.subject_slug,
                    level_slug=lesson.level_slug,
                    action=MasteryAction.REMEDIATE,
                    reason=BilingualText(
                        en=f"Recent average is {rec.average_recent_score:.0f}% (below 60%). Review this lesson and try practice again.",
                        ur=f"حالیہ اوسط {rec.average_recent_score:.0f}% ہے (60% سے کم)۔ اس سبق کو دہرائیں اور دوبارہ مشق کریں۔",
                    ),
                )

        # 2. If any attempted lesson needs reinforcement (60-79%), recommend reinforcing
        for lesson in lessons:
            rec = mastery_map.get(lesson.id)
            if rec and rec.action == MasteryAction.REINFORCE:
                return LearningRecommendation(
                    lesson_id=lesson.id,
                    lesson_title=lesson.title,
                    subject_slug=lesson.subject_slug,
                    level_slug=lesson.level_slug,
                    action=MasteryAction.REINFORCE,
                    reason=BilingualText(
                        en=f"Recent average is {rec.average_recent_score:.0f}% (60–79%). One more practice round will build mastery.",
                        ur=f"حالیہ اوسط {rec.average_recent_score:.0f}% ہے (60–79%)۔ ایک اور مشق سے مہارت مضبوط ہوگی۔",
                    ),
                )

        # 3. Otherwise advance to the first unmastered lesson whose prerequisites are satisfied
        mastered_ids = {
            lid
            for lid, rec in mastery_map.items()
            if rec.action == MasteryAction.ADVANCE
        }
        for lesson in lessons:
            if lesson.id in mastered_ids:
                continue
            prereqs_met = all(p in mastered_ids for p in lesson.prerequisites)
            if prereqs_met:
                return LearningRecommendation(
                    lesson_id=lesson.id,
                    lesson_title=lesson.title,
                    subject_slug=lesson.subject_slug,
                    level_slug=lesson.level_slug,
                    action=MasteryAction.ADVANCE,
                    reason=BilingualText(
                        en="Prerequisites satisfied. Ready for your next lesson!",
                        ur="بنیادی تقاضے مکمل ہیں۔ آپ اگلے سبق کے لیے تیار ہیں!",
                    ),
                )

        # 4. Fallback: first lesson
        first = lessons[0]
        return LearningRecommendation(
            lesson_id=first.id,
            lesson_title=first.title,
            subject_slug=first.subject_slug,
            level_slug=first.level_slug,
            action=MasteryAction.ADVANCE,
            reason=BilingualText(
                en="Start here to build your foundation step by step.",
                ur="مرحلہ وار مضبوط بنیاد بنانے کے لیے یہاں سے شروع کریں۔",
            ),
        )
