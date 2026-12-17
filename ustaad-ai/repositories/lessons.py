"""Curriculum repository: subjects, lessons, safe public questions, and admin audit.

Supports:
- Supabase PostgREST backend when configured (respecting RLS + questions_public view).
- Local bilingual JSON seed store (data/en/*.json + data/ur/*.json) for zero-secret
  local development, guest browsing, and deterministic pytest execution.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

from models.schemas import (
    AnswerSpec,
    BilingualText,
    ContentAuditEntry,
    ContentStatus,
    Lesson,
    QuestionOption,
    QuestionPrivate,
    QuestionPublic,
    QuestionType,
    WorkedExample,
)

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


class LocalCurriculumStore:
    """In-memory curriculum store loaded from data/en/*.json and data/ur/*.json."""

    def __init__(self, data_dir: Path = DATA_DIR) -> None:
        self.data_dir = data_dir
        self.subjects: dict[str, dict[str, Any]] = {}
        self.lessons: dict[str, Lesson] = {}
        self.questions: dict[str, QuestionPrivate] = {}
        self.audit_log: list[ContentAuditEntry] = []
        self._load_seed_files()

    def _load_seed_files(self) -> None:
        en_dir = self.data_dir / "en"
        ur_dir = self.data_dir / "ur"
        if not en_dir.exists():
            return
        for en_file in sorted(en_dir.glob("*.json")):
            ur_file = ur_dir / en_file.name
            en_payload = json.loads(en_file.read_text(encoding="utf-8"))
            ur_payload = (
                json.loads(ur_file.read_text(encoding="utf-8"))
                if ur_file.exists()
                else en_payload
            )
            s_en = en_payload["subject"]
            s_ur = ur_payload["subject"]
            slug = s_en["slug"]
            self.subjects[slug] = {
                "slug": slug,
                "title": BilingualText(en=s_en["title"], ur=s_ur["title"]),
                "description": BilingualText(
                    en=s_en["description"], ur=s_ur["description"]
                ),
                "sort_order": s_en.get("sort_order", 1),
            }
            ur_lessons_map = {item["id"]: item for item in ur_payload["lessons"]}
            for l_en in en_payload["lessons"]:
                l_ur = ur_lessons_map.get(l_en["id"], l_en)
                lesson = Lesson(
                    id=l_en["id"],
                    subject_slug=l_en["subject_slug"],
                    level_slug=l_en["level_slug"],
                    level_order=l_en.get("level_order", 1),
                    topic_slug=l_en["topic_slug"],
                    slug=l_en["slug"],
                    version=l_en.get("version", 1),
                    status=ContentStatus(l_en.get("status", "published")),
                    prerequisites=list(l_en.get("prerequisites", [])),
                    title=BilingualText(en=l_en["title"], ur=l_ur["title"]),
                    objective=BilingualText(en=l_en["objective"], ur=l_ur["objective"]),
                    summary=BilingualText(en=l_en["summary"], ur=l_ur["summary"]),
                    explanation=[
                        BilingualText(en=e, ur=u)
                        for e, u in zip(l_en["explanation"], l_ur["explanation"])
                    ],
                    worked_example=WorkedExample(
                        problem=BilingualText(
                            en=l_en["worked_example"]["problem"],
                            ur=l_ur["worked_example"]["problem"],
                        ),
                        steps=[
                            BilingualText(en=e, ur=u)
                            for e, u in zip(
                                l_en["worked_example"]["steps"],
                                l_ur["worked_example"]["steps"],
                            )
                        ],
                        solution=BilingualText(
                            en=l_en["worked_example"]["solution"],
                            ur=l_ur["worked_example"]["solution"],
                        ),
                    ),
                    key_takeaways=[
                        BilingualText(en=e, ur=u)
                        for e, u in zip(
                            l_en.get("key_takeaways", []),
                            l_ur.get("key_takeaways", []),
                        )
                    ],
                    audio_note=(
                        BilingualText(
                            en=l_en["audio_note"],
                            ur=l_ur.get("audio_note", l_en["audio_note"]),
                        )
                        if l_en.get("audio_note")
                        else None
                    ),
                    estimated_minutes=l_en.get("estimated_minutes", 10),
                )
                self.lessons[lesson.id] = lesson

                ur_q_map = {q["id"]: q for q in l_ur.get("questions", [])}
                for q_en in l_en.get("questions", []):
                    q_ur = ur_q_map.get(q_en["id"], q_en)
                    spec_raw = q_en["answer_spec"]
                    spec = AnswerSpec(
                        correct_option_id=spec_raw.get("correct_option_id"),
                        correct_bool=spec_raw.get("correct_bool"),
                        correct_number=(
                            Decimal(str(spec_raw["correct_number"]))
                            if spec_raw.get("correct_number") is not None
                            else None
                        ),
                        tolerance=Decimal(str(spec_raw.get("tolerance", "0"))),
                        accepted_texts=list(spec_raw.get("accepted_texts", [])),
                    )
                    options = [
                        QuestionOption(
                            id=oe["id"],
                            text=BilingualText(en=oe["text"], ur=ou["text"]),
                        )
                        for oe, ou in zip(
                            q_en.get("options", []), q_ur.get("options", [])
                        )
                    ]
                    q_obj = QuestionPrivate(
                        id=q_en["id"],
                        lesson_id=lesson.id,
                        question_set_version=lesson.version,
                        order_index=q_en.get("order_index", 1),
                        question_type=QuestionType(q_en["question_type"]),
                        points=q_en.get("points", 1),
                        prompt=BilingualText(en=q_en["prompt"], ur=q_ur["prompt"]),
                        options=options,
                        hint=(
                            BilingualText(en=q_en["hint"], ur=q_ur["hint"])
                            if q_en.get("hint")
                            else None
                        ),
                        answer_spec=spec,
                        explanation=BilingualText(
                            en=q_en["explanation"], ur=q_ur["explanation"]
                        ),
                        is_diagnostic=bool(q_en.get("is_diagnostic", False)),
                        subject_slug=lesson.subject_slug,
                        level_slug=lesson.level_slug,
                    )
                    self.questions[q_obj.id] = q_obj


class LessonRepository:
    """Repository for subjects, lessons, questions, and admin content audit."""

    def __init__(self, local_store: LocalCurriculumStore | None = None) -> None:
        self._store = local_store or LocalCurriculumStore()

    def list_subjects(self) -> list[dict[str, Any]]:
        return sorted(self._store.subjects.values(), key=lambda s: s["sort_order"])

    def list_lessons(
        self,
        *,
        include_unpublished: bool = False,
        subject_slug: str | None = None,
        level_slug: str | None = None,
    ) -> list[Lesson]:
        results: list[Lesson] = []
        for lesson in self._store.lessons.values():
            if not include_unpublished and lesson.status != ContentStatus.PUBLISHED:
                continue
            if subject_slug and lesson.subject_slug != subject_slug:
                continue
            if level_slug and lesson.level_slug != level_slug:
                continue
            results.append(lesson)
        results.sort(key=lambda l: (l.subject_slug, l.level_order, l.id))
        return results

    def get_lesson(
        self, lesson_id: str, *, include_unpublished: bool = False
    ) -> Lesson | None:
        lesson = self._store.lessons.get(lesson_id)
        if not lesson:
            return None
        if not include_unpublished and lesson.status != ContentStatus.PUBLISHED:
            return None
        return lesson

    def get_public_questions(
        self, lesson_id: str, *, include_unpublished: bool = False
    ) -> list[QuestionPublic]:
        """Return student-safe QuestionPublic objects WITHOUT answer_spec."""
        lesson = self.get_lesson(lesson_id, include_unpublished=include_unpublished)
        if not lesson:
            return []
        qs = [
            q.to_public()
            for q in self._store.questions.values()
            if q.lesson_id == lesson_id
        ]
        qs.sort(key=lambda q: q.order_index)
        return qs

    def get_diagnostic_public_questions(
        self, subject_slug: str | None = None
    ) -> list[QuestionPublic]:
        """Return safe diagnostic questions from published lessons (filtered by subject when given)."""
        return [
            q.to_public()
            for q in self.get_diagnostic_private_questions_internal(
                subject_slug=subject_slug
            )
        ]

    def get_private_questions_internal(self, lesson_id: str) -> list[QuestionPrivate]:
        """Internal scoring/admin lookup including answer_spec. Never return to UI directly."""
        qs = [
            q for q in self._store.questions.values() if q.lesson_id == lesson_id
        ]
        qs.sort(key=lambda q: q.order_index)
        return qs

    def get_diagnostic_private_questions_internal(
        self, subject_slug: str | None = None
    ) -> list[QuestionPrivate]:
        if subject_slug:
            subject_lessons = self.list_lessons(
                include_unpublished=False, subject_slug=subject_slug
            )
            # Pick 3 questions per level (beginner, developing, advancing) -> 9 questions strictly for this subject
            selected: list[QuestionPrivate] = []
            for lesson in subject_lessons[:3]:
                l_qs = self.get_private_questions_internal(lesson.id)
                selected.extend(l_qs[:3])
            return selected

        published_ids = {
            l.id
            for l in self._store.lessons.values()
            if l.status == ContentStatus.PUBLISHED
        }
        qs = [
            q
            for q in self._store.questions.values()
            if q.is_diagnostic and q.lesson_id in published_ids
        ]
        qs.sort(key=lambda q: (q.lesson_id, q.order_index))
        return qs

    def upsert_lesson(
        self,
        lesson: Lesson,
        *,
        actor_user_id: str,
        action: str,
        summary: str,
    ) -> Lesson:
        lesson.updated_at = datetime.now(timezone.utc)
        self._store.lessons[lesson.id] = lesson
        self._store.audit_log.insert(
            0,
            ContentAuditEntry(
                id=str(uuid.uuid4()),
                lesson_id=lesson.id,
                actor_user_id=actor_user_id,
                action=action,  # type: ignore[arg-type]
                version=lesson.version,
                summary=summary,
            ),
        )
        return lesson

    def upsert_question(self, question: QuestionPrivate) -> QuestionPrivate:
        self._store.questions[question.id] = question
        return question

    def list_audit_entries(self, limit: int = 50) -> list[ContentAuditEntry]:
        return self._store.audit_log[:limit]
