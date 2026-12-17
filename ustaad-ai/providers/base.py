"""AI provider Protocol/ABC, prompt loading, strict JSON parsing, and config factory.

Provider names, keys, and model IDs are centralized here and never scattered across UI pages.
"""

from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from models.schemas import (
    EvaluationCriterion,
    EvaluationResult,
    GeneratedPracticeDraft,
    Locale,
    TutorReply,
)
from repositories.supabase_client import AppConfig

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"


class ProviderError(RuntimeError):
    """Raised when an external AI provider fails, times out, or returns invalid output."""


@runtime_checkable
class AIProviderProtocol(Protocol):
    provider_name: str
    model_name: str

    def generate_tutor_reply(
        self, context: str, question: str, locale: Locale, level: str
    ) -> TutorReply: ...

    def evaluate_response(
        self, rubric: str, prompt: str, answer: str, locale: Locale
    ) -> EvaluationResult: ...

    def generate_practice(
        self, objectives: str, level: str, locale: Locale
    ) -> GeneratedPracticeDraft: ...


class BaseAIProvider(ABC):
    provider_name: str = "base"
    model_name: str = "none"

    @abstractmethod
    def generate_tutor_reply(
        self, context: str, question: str, locale: Locale, level: str
    ) -> TutorReply:
        raise NotImplementedError

    @abstractmethod
    def evaluate_response(
        self, rubric: str, prompt: str, answer: str, locale: Locale
    ) -> EvaluationResult:
        raise NotImplementedError

    @abstractmethod
    def generate_practice(
        self, objectives: str, level: str, locale: Locale
    ) -> GeneratedPracticeDraft:
        raise NotImplementedError


def load_prompt_template(filename: str) -> str:
    path = PROMPTS_DIR / filename
    return path.read_text(encoding="utf-8")


def render_prompt_template(filename: str, variables: dict[str, str]) -> str:
    """Safely substitute explicit {key} placeholders without breaking JSON braces or learner input."""
    rendered = load_prompt_template(filename)
    for key, value in variables.items():
        rendered = rendered.replace("{" + key + "}", value)
    return rendered


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """Extract and validate a JSON object from LLM text output."""
    text = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
    if fence_match:
        text = fence_match.group(1)
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            text = text[start : end + 1]
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ProviderError(f"Provider returned non-JSON output: {exc}") from exc
    if not isinstance(parsed, dict):
        raise ProviderError("Provider output must be a JSON object.")
    return parsed


def parse_tutor_reply(
    raw_text: str, *, provider: str, locale: Locale
) -> TutorReply:
    data = extract_json_object(raw_text)
    answer = str(data.get("answer", "")).strip()
    if not answer:
        raise ProviderError("Provider tutor reply missing non-empty 'answer'.")
    hints = [str(h).strip() for h in data.get("hints", []) if str(h).strip()][:5]
    safety_flags = [
        str(f).strip() for f in data.get("safety_flags", []) if str(f).strip()
    ]
    disclaimer = (
        "یہ AI استاد کی معاونت ہے — براہِ کرم اہم معلومات کی تصدیق کریں۔"
        if locale == Locale.UR
        else "AI tutor guidance — please verify important facts and check worked examples."
    )
    return TutorReply(
        answer=answer,
        hints=hints,
        safety_flags=safety_flags,
        is_fallback=False,
        provider=provider,
        disclaimer=disclaimer,
    )


def parse_evaluation_result(
    raw_text: str, *, provider: str, locale: Locale
) -> EvaluationResult:
    data = extract_json_object(raw_text)
    criteria_raw = data.get("rubric_criteria", [])
    criteria = [
        EvaluationCriterion(
            criterion=str(c.get("criterion", "Criterion")),
            comment=str(c.get("comment", "")),
            met=bool(c.get("met", True)),
        )
        for c in criteria_raw
        if isinstance(c, dict)
    ]
    est = str(data.get("estimated_level", "developing")).lower()
    if est not in {"beginner", "developing", "advancing"}:
        est = "developing"
    disclaimer = (
        "یہ صرف AI کا مشاورتی اندازہ ہے — یہ کوئی رسمی گریڈ یا امتحانی نمبر نہیں ہے۔"
        if locale == Locale.UR
        else "Advisory AI estimate only — not an official grade or exam score."
    )
    return EvaluationResult(
        rubric_criteria=criteria,
        strengths=[str(s).strip() for s in data.get("strengths", []) if str(s).strip()],
        improvements=[
            str(s).strip() for s in data.get("improvements", []) if str(s).strip()
        ],
        estimated_level=est,  # type: ignore[arg-type]
        safety_flags=[
            str(f).strip() for f in data.get("safety_flags", []) if str(f).strip()
        ],
        is_available=True,
        provider=provider,
        disclaimer=disclaimer,
    )


def parse_practice_draft(raw_text: str, *, provider: str) -> GeneratedPracticeDraft:
    data = extract_json_object(raw_text)
    questions = data.get("questions", [])
    if not isinstance(questions, list):
        raise ProviderError("Provider practice output must contain a 'questions' list.")
    return GeneratedPracticeDraft(
        questions=[q for q in questions if isinstance(q, dict)],
        provider=provider,
        is_available=True,
        notice="AI-generated DRAFT exercises — human administrator validation is required before publication.",
    )


def build_provider(config: AppConfig) -> BaseAIProvider:
    """Select the AI provider strictly from configuration. Defaults to Disabled."""
    from providers.disabled_adapter import DisabledAIProvider
    from providers.gemini_adapter import GeminiAIProvider
    from providers.groq_adapter import GroqAIProvider

    if not config.ai_enabled or config.ai_provider == "disabled":
        return DisabledAIProvider()
    if config.ai_provider == "groq" and config.groq_api_key:
        return GroqAIProvider(
            api_key=config.groq_api_key,
            model=config.groq_model,
            failover_model=config.groq_failover_model,
            timeout_seconds=config.ai_timeout_seconds,
            max_retries=config.ai_max_retries,
        )
    if config.ai_provider == "gemini" and config.gemini_api_key:
        return GeminiAIProvider(
            api_key=config.gemini_api_key,
            model=config.gemini_model,
            timeout_seconds=config.ai_timeout_seconds,
            max_retries=config.ai_max_retries,
        )
    return DisabledAIProvider()
