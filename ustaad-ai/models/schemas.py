"""Pydantic v2 domain schemas for Ustaad AI."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from models.permissions import Role


class Locale(str, Enum):
    EN = "en"
    UR = "ur"


class ContentStatus(str, Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class PlacementLevel(str, Enum):
    BEGINNER = "beginner"
    DEVELOPING = "developing"
    ADVANCING = "advancing"


class MasteryAction(str, Enum):
    REMEDIATE = "remediate"
    REINFORCE = "reinforce"
    ADVANCE = "advance"


class QuestionType(str, Enum):
    MCQ = "mcq"
    TRUE_FALSE = "true_false"
    NUMERIC = "numeric"
    SHORT_TEXT = "short_text"


class AccessibilityPrefs(BaseModel):
    large_text: bool = False
    high_contrast: bool = False
    reduced_motion: bool = False


class UserContext(BaseModel):
    """Per-session verified actor context. Never shared globally across users."""

    user_id: str | None = None
    email: str | None = None
    display_name: str = "Guest Learner"
    role: Role = Role.GUEST
    locale: Locale = Locale.EN
    is_authenticated: bool = False
    access_token: str | None = Field(default=None, repr=False)
    refresh_token: str | None = Field(default=None, repr=False)
    accessibility: AccessibilityPrefs = Field(default_factory=AccessibilityPrefs)

    @property
    def is_guest(self) -> bool:
        return not self.is_authenticated or self.role == Role.GUEST

    @property
    def is_admin(self) -> bool:
        return self.is_authenticated and self.role == Role.ADMIN


class BilingualText(BaseModel):
    en: str
    ur: str

    def get(self, locale: Locale | str) -> str:
        loc = getattr(locale, "value", str(locale))
        return self.ur if str(loc).lower() in {"ur", "locale.ur"} else self.en


class WorkedExample(BaseModel):
    problem: BilingualText
    steps: list[BilingualText]
    solution: BilingualText


class Lesson(BaseModel):
    id: str
    subject_slug: str
    level_slug: str
    level_order: int = 1
    topic_slug: str
    slug: str
    version: int = 1
    status: ContentStatus = ContentStatus.PUBLISHED
    prerequisites: list[str] = Field(default_factory=list)
    title: BilingualText
    objective: BilingualText
    summary: BilingualText
    explanation: list[BilingualText]
    worked_example: WorkedExample
    key_takeaways: list[BilingualText] = Field(default_factory=list)
    audio_note: BilingualText | None = None
    estimated_minutes: int = 10
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class QuestionOption(BaseModel):
    id: str
    text: BilingualText


class AnswerSpec(BaseModel):
    """Server-only objective answer key. NEVER expose to students."""

    correct_option_id: str | None = None
    correct_bool: bool | None = None
    correct_number: Decimal | None = None
    tolerance: Decimal = Decimal("0")
    accepted_texts: list[str] = Field(default_factory=list)


class QuestionPublic(BaseModel):
    """Safe question presentation model excluding answer_spec."""

    model_config = ConfigDict(extra="ignore")

    id: str
    lesson_id: str
    question_set_version: int = 1
    order_index: int = 1
    question_type: QuestionType
    points: int = 1
    prompt: BilingualText
    options: list[QuestionOption] = Field(default_factory=list)
    hint: BilingualText | None = None


class QuestionPrivate(QuestionPublic):
    """Internal/admin question model including objective answer_spec and explanation."""

    answer_spec: AnswerSpec
    explanation: BilingualText
    is_diagnostic: bool = False
    subject_slug: str = ""
    level_slug: str = ""

    def to_public(self) -> QuestionPublic:
        return QuestionPublic(
            id=self.id,
            lesson_id=self.lesson_id,
            question_set_version=self.question_set_version,
            order_index=self.order_index,
            question_type=self.question_type,
            points=self.points,
            prompt=self.prompt,
            options=self.options,
            hint=self.hint,
        )


class QuestionResponseInput(BaseModel):
    question_id: str
    answer: Any


class AttemptSubmission(BaseModel):
    idempotency_key: str = Field(min_length=8, max_length=128)
    lesson_id: str
    question_set_version: int = 1
    responses: list[QuestionResponseInput]


class QuestionFeedback(BaseModel):
    question_id: str
    is_correct: bool
    earned_points: int
    max_points: int
    explanation: BilingualText
    submitted_display: str


class AttemptResult(BaseModel):
    attempt_id: str
    idempotency_key: str
    lesson_id: str
    question_set_version: int
    earned_points: int
    total_points: int
    score_percent: float
    feedback: list[QuestionFeedback]
    persisted: bool = False
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class DiagnosticResult(BaseModel):
    score_percent: float
    earned_points: int
    total_points: int
    suggested_placement: PlacementLevel
    subject_scores: dict[str, float]
    recommended_lesson_id: str | None = None
    disclaimer: BilingualText = Field(
        default_factory=lambda: BilingualText(
            en="Suggested starting level based on configurable placement heuristics — not a formal school grade.",
            ur="یہ تجویز کردہ ابتدائی سطح ہے جو عام تعلیمی اصولوں پر مبنی ہے — یہ کوئی رسمی اسکول گریڈ نہیں ہے۔",
        )
    )


class MasteryRecord(BaseModel):
    lesson_id: str
    subject_slug: str
    level_slug: str
    attempts_count: int
    recent_scores: list[float]
    average_recent_score: float
    action: MasteryAction


class LearningRecommendation(BaseModel):
    lesson_id: str
    lesson_title: BilingualText
    subject_slug: str
    level_slug: str
    reason: BilingualText
    action: MasteryAction


class TutorReply(BaseModel):
    answer: str
    hints: list[str] = Field(default_factory=list)
    safety_flags: list[str] = Field(default_factory=list)
    is_fallback: bool = False
    provider: str = "disabled"
    disclaimer: str = ""


class EvaluationCriterion(BaseModel):
    criterion: str
    comment: str
    met: bool = True


class EvaluationResult(BaseModel):
    rubric_criteria: list[EvaluationCriterion] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    improvements: list[str] = Field(default_factory=list)
    estimated_level: Literal["beginner", "developing", "advancing", "unavailable"] = (
        "unavailable"
    )
    safety_flags: list[str] = Field(default_factory=list)
    is_available: bool = False
    provider: str = "disabled"
    disclaimer: str = (
        "Advisory AI estimate only — not an official grade or exam score."
    )


class GeneratedPracticeDraft(BaseModel):
    status: ContentStatus = ContentStatus.DRAFT
    requires_admin_review: bool = True
    questions: list[dict[str, Any]] = Field(default_factory=list)
    provider: str = "disabled"
    is_available: bool = False
    notice: str = ""


class AIStatus(BaseModel):
    enabled: bool
    provider: str
    model: str
    reason: str
    user_remaining_today: int
    global_remaining_today: int


class SafetyReportInput(BaseModel):
    category: Literal[
        "unsafe_ai_reply",
        "content_error",
        "privacy_concern",
        "harassment_or_abuse",
        "other",
    ]
    description: str = Field(min_length=5, max_length=1000)
    lesson_id: str | None = None

    @field_validator("description")
    @classmethod
    def strip_description(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 5:
            raise ValueError("Please provide at least 5 characters.")
        return cleaned


class ContentAuditEntry(BaseModel):
    id: str
    lesson_id: str
    actor_user_id: str
    action: Literal["create", "update", "publish", "unpublish", "archive"]
    version: int
    summary: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ProfileUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=80)
    locale: Locale | None = None
    accessibility: AccessibilityPrefs | None = None
