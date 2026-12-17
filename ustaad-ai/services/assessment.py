"""Deterministic objective scoring engine and diagnostic assessment service.

Scoring rules (NEVER delegated to an LLM):
- MCQ: exact match against stable option ID.
- True/False: strict boolean equality.
- Numeric: Decimal comparison within explicit +/- tolerance.
- Short text: Unicode NFC normalization, casefold, whitespace collapse, and accepted alternatives.
- Score = (earned eligible points / total eligible points) * 100, with safe zero denominator handling.
- Idempotency key prevents duplicate persisted submissions.
"""

from __future__ import annotations

import re
import unicodedata
import uuid
from decimal import Decimal, InvalidOperation
from typing import Any

from models.permissions import Permission, require_permission
from models.schemas import (
    AttemptResult,
    AttemptSubmission,
    DiagnosticResult,
    QuestionFeedback,
    QuestionPrivate,
    QuestionResponseInput,
    QuestionType,
    UserContext,
)
from repositories.attempts import AttemptsRepository
from repositories.lessons import LessonRepository
from services.learning_path import (
    LearningPathService,
    compute_mastery_record,
    determine_placement_level,
)

# Common Urdu/Arabic-Indic digit mapping to ASCII digits for inclusive numeric entry
_URDU_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def normalize_short_text(value: str) -> str:
    """Unicode NFC + casefold + collapse whitespace + strip trailing punctuation."""
    normalized = unicodedata.normalize("NFC", value).casefold()
    normalized = re.sub(r"\s+", " ", normalized).strip()
    normalized = normalized.strip(".,!?؟۔")
    return normalized


def parse_decimal_safe(value: Any) -> Decimal | None:
    if value is None or isinstance(value, bool):
        return None
    text = str(value).strip().translate(_URDU_DIGITS).replace(",", "")
    if not text:
        return None
    try:
        return Decimal(text)
    except InvalidOperation:
        return None


def parse_bool_safe(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        low = value.strip().lower()
        if low in {"true", "yes", "1", "درست"}:
            return True
        if low in {"false", "no", "0", "غلط"}:
            return False
    return None


def grade_single_question(question: QuestionPrivate, submitted: Any) -> tuple[bool, str]:
    """Deterministically grade one objective question."""
    spec = question.answer_spec
    qtype = question.question_type

    if qtype == QuestionType.MCQ:
        sub_str = "" if submitted is None else str(submitted).strip()
        is_correct = bool(spec.correct_option_id) and sub_str == spec.correct_option_id
        return is_correct, sub_str

    if qtype == QuestionType.TRUE_FALSE:
        sub_bool = parse_bool_safe(submitted)
        is_correct = sub_bool is not None and sub_bool is spec.correct_bool
        return is_correct, "" if sub_bool is None else str(sub_bool)

    if qtype == QuestionType.NUMERIC:
        sub_dec = parse_decimal_safe(submitted)
        if sub_dec is None or spec.correct_number is None:
            return False, "" if submitted is None else str(submitted)
        diff = abs(sub_dec - spec.correct_number)
        is_correct = diff <= abs(spec.tolerance)
        return is_correct, str(sub_dec)

    if qtype == QuestionType.SHORT_TEXT:
        sub_raw = "" if submitted is None else str(submitted)
        sub_norm = normalize_short_text(sub_raw)
        accepted_norm = {normalize_short_text(a) for a in spec.accepted_texts}
        is_correct = bool(sub_norm) and sub_norm in accepted_norm
        return is_correct, sub_raw.strip()

    return False, ""


def compute_score_percent(earned: int, total: int) -> float:
    """Safe zero-denominator score percentage."""
    if total <= 0:
        return 0.0
    return round((earned / total) * 100.0, 2)


class AssessmentService:
    def __init__(
        self,
        lesson_repo: LessonRepository,
        attempts_repo: AttemptsRepository,
        learning_path_service: LearningPathService | None = None,
    ) -> None:
        self._lesson_repo = lesson_repo
        self._attempts_repo = attempts_repo
        self._learning_path = learning_path_service or LearningPathService(
            lesson_repo, attempts_repo
        )

    def submit_practice(
        self, actor: UserContext, submission: AttemptSubmission
    ) -> AttemptResult:
        require_permission(actor.role, Permission.PRACTICE_TRANSIENT)

        # Idempotency check for authenticated users
        if actor.is_authenticated and actor.user_id:
            existing = self._attempts_repo.get_attempt_by_idempotency(
                actor, actor.user_id, submission.idempotency_key
            )
            if existing is not None:
                return existing

        lesson = self._lesson_repo.get_lesson(
            submission.lesson_id, include_unpublished=False
        )
        if lesson is None:
            raise ValueError("Published lesson not found.")

        questions = self._lesson_repo.get_private_questions_internal(lesson.id)
        response_map = {r.question_id: r.answer for r in submission.responses}

        feedback_list: list[QuestionFeedback] = []
        earned_total = 0
        eligible_total = 0

        for q in questions:
            eligible_total += q.points
            submitted_val = response_map.get(q.id)
            is_correct, display_val = grade_single_question(q, submitted_val)
            earned = q.points if is_correct else 0
            earned_total += earned
            feedback_list.append(
                QuestionFeedback(
                    question_id=q.id,
                    is_correct=is_correct,
                    earned_points=earned,
                    max_points=q.points,
                    explanation=q.explanation,
                    submitted_display=display_val,
                )
            )

        score_pct = compute_score_percent(earned_total, eligible_total)
        result = AttemptResult(
            attempt_id=str(uuid.uuid4()),
            idempotency_key=submission.idempotency_key,
            lesson_id=lesson.id,
            question_set_version=lesson.version,
            earned_points=earned_total,
            total_points=eligible_total,
            score_percent=score_pct,
            feedback=feedback_list,
            persisted=False,
        )

        if actor.is_authenticated and actor.user_id:
            require_permission(actor.role, Permission.PERSIST_ATTEMPTS)
            result = self._attempts_repo.save_attempt(actor, actor.user_id, result)
            # Update mastery record from latest 3 attempts on this lesson
            lesson_attempts = self._attempts_repo.list_attempts(
                actor, actor.user_id, lesson_id=lesson.id
            )
            mastery = compute_mastery_record(lesson, lesson_attempts)
            self._attempts_repo.save_mastery(actor, actor.user_id, mastery)

        return result

    def evaluate_diagnostic(
        self,
        actor: UserContext,
        responses: list[QuestionResponseInput],
        *,
        subject_slug: str | None = None,
    ) -> DiagnosticResult:
        require_permission(actor.role, Permission.PRACTICE_TRANSIENT)
        diag_questions = self._lesson_repo.get_diagnostic_private_questions_internal(
            subject_slug=subject_slug
        )
        response_map = {r.question_id: r.answer for r in responses}

        earned_total = 0
        eligible_total = 0
        subject_earned: dict[str, int] = {}
        subject_eligible: dict[str, int] = {}

        for q in diag_questions:
            eligible_total += q.points
            subject_eligible[q.subject_slug] = (
                subject_eligible.get(q.subject_slug, 0) + q.points
            )
            is_correct, _ = grade_single_question(q, response_map.get(q.id))
            earned = q.points if is_correct else 0
            earned_total += earned
            subject_earned[q.subject_slug] = (
                subject_earned.get(q.subject_slug, 0) + earned
            )

        score_pct = compute_score_percent(earned_total, eligible_total)
        subject_scores = {
            subj: compute_score_percent(subject_earned.get(subj, 0), tot)
            for subj, tot in subject_eligible.items()
        }
        placement = determine_placement_level(score_pct, subject_scores)
        recommended_id = self._learning_path.pick_starting_lesson_id(
            placement, subject_scores, preferred_subject=subject_slug
        )

        result = DiagnosticResult(
            score_percent=score_pct,
            earned_points=earned_total,
            total_points=eligible_total,
            suggested_placement=placement,
            subject_scores=subject_scores,
            recommended_lesson_id=recommended_id,
        )
        if actor.is_authenticated and actor.user_id:
            self._attempts_repo.save_diagnostic(actor, actor.user_id, result)
        return result
