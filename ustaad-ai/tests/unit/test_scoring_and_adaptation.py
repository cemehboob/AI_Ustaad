"""Unit tests for deterministic scoring, Unicode Urdu handling, and adaptation heuristics."""

from __future__ import annotations

from decimal import Decimal

from models.schemas import (
    AnswerSpec,
    AttemptResult,
    BilingualText,
    Lesson,
    MasteryAction,
    PlacementLevel,
    QuestionPrivate,
    QuestionType,
    WorkedExample,
)
from services.assessment import (
    compute_score_percent,
    grade_single_question,
    normalize_short_text,
)
from services.learning_path import (
    compute_mastery_record,
    determine_placement_level,
)


def _make_q(qtype: QuestionType, spec: AnswerSpec) -> QuestionPrivate:
    return QuestionPrivate(
        id="q-test",
        lesson_id="l-test",
        question_type=qtype,
        points=2,
        prompt=BilingualText(en="Test", ur="ٹیسٹ"),
        answer_spec=spec,
        explanation=BilingualText(en="Expl", ur="وضاحت"),
    )


def test_mcq_stable_option_id_scoring() -> None:
    q = _make_q(QuestionType.MCQ, AnswerSpec(correct_option_id="b"))
    assert grade_single_question(q, "b")[0] is True
    assert grade_single_question(q, "a")[0] is False
    assert grade_single_question(q, None)[0] is False


def test_true_false_boolean_scoring() -> None:
    q = _make_q(QuestionType.TRUE_FALSE, AnswerSpec(correct_bool=True))
    assert grade_single_question(q, True)[0] is True
    assert grade_single_question(q, False)[0] is False
    assert grade_single_question(q, "درست")[0] is True
    assert grade_single_question(q, "غلط")[0] is False


def test_numeric_decimal_tolerance_and_urdu_digits() -> None:
    q = _make_q(
        QuestionType.NUMERIC,
        AnswerSpec(correct_number=Decimal("1.50"), tolerance=Decimal("0.05")),
    )
    assert grade_single_question(q, "1.50")[0] is True
    assert grade_single_question(q, "1.54")[0] is True
    assert grade_single_question(q, "1.60")[0] is False
    # Urdu digits support
    q_int = _make_q(
        QuestionType.NUMERIC,
        AnswerSpec(correct_number=Decimal("450"), tolerance=Decimal("0")),
    )
    assert grade_single_question(q_int, "۴۵۰")[0] is True


def test_short_text_unicode_urdu_and_alternatives() -> None:
    q = _make_q(
        QuestionType.SHORT_TEXT,
        AnswerSpec(accepted_texts=["پانی", "paani", "please"]),
    )
    assert grade_single_question(q, "  پانی۔ ")[0] is True
    assert grade_single_question(q, "PAANI!")[0] is True
    assert grade_single_question(q, "Please.")[0] is True
    assert grade_single_question(q, "wrong")[0] is False
    assert normalize_short_text("  شکریہ۔  ") == "شکریہ"


def test_zero_denominator_score_is_safe() -> None:
    assert compute_score_percent(0, 0) == 0.0
    assert compute_score_percent(5, 0) == 0.0
    assert compute_score_percent(7, 10) == 70.0


def test_placement_thresholds_and_prerequisite_gap_guard() -> None:
    assert determine_placement_level(25.0) == PlacementLevel.BEGINNER
    assert determine_placement_level(39.0) == PlacementLevel.BEGINNER
    assert determine_placement_level(40.0) == PlacementLevel.DEVELOPING
    assert determine_placement_level(74.0) == PlacementLevel.DEVELOPING
    assert determine_placement_level(85.0, {"math": 80.0, "english": 90.0}) == PlacementLevel.ADVANCING
    # Prerequisite gap in one subject caps placement at DEVELOPING
    assert determine_placement_level(80.0, {"math": 100.0, "urdu": 20.0}) == PlacementLevel.DEVELOPING


def test_mastery_latest_three_attempts_heuristics() -> None:
    dummy_lesson = Lesson(
        id="math-l1-place-value",
        subject_slug="math",
        level_slug="beginner",
        topic_slug="t",
        slug="s",
        title=BilingualText(en="T", ur="T"),
        objective=BilingualText(en="O", ur="O"),
        summary=BilingualText(en="S", ur="S"),
        explanation=[BilingualText(en="E", ur="E")],
        worked_example=WorkedExample(
            problem=BilingualText(en="P", ur="P"),
            steps=[BilingualText(en="St", ur="St")],
            solution=BilingualText(en="So", ur="So"),
        ),
    )

    def _att(score: float, idx: int) -> AttemptResult:
        return AttemptResult(
            attempt_id=f"a-{idx}",
            idempotency_key=f"idem-{idx}-12345",
            lesson_id=dummy_lesson.id,
            question_set_version=1,
            earned_points=int(score),
            total_points=100,
            score_percent=score,
            feedback=[],
        )

    # Latest 3 attempts average < 60 -> REMEDIATE
    m_rem = compute_mastery_record(dummy_lesson, [_att(40, 1), _att(50, 2), _att(55, 3)])
    assert m_rem.action == MasteryAction.REMEDIATE

    # Latest 3 attempts average 60-79 -> REINFORCE
    m_reinf = compute_mastery_record(dummy_lesson, [_att(70, 1), _att(65, 2), _att(75, 3)])
    assert m_reinf.action == MasteryAction.REINFORCE

    # Latest 3 attempts average >= 80 -> ADVANCE (even if an older 4th attempt was 10%)
    m_adv = compute_mastery_record(
        dummy_lesson, [_att(90, 1), _att(85, 2), _att(80, 3), _att(10, 4)]
    )
    assert m_adv.action == MasteryAction.ADVANCE
    assert m_adv.recent_scores == [90.0, 85.0, 80.0]
