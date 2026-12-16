"""Disabled AI provider adapter.

Never fabricates AI grades or pretends AI is active. Always clearly reports
unavailability so learners continue smoothly with original lessons and objective scoring.
"""

from __future__ import annotations

from models.schemas import (
    EvaluationResult,
    GeneratedPracticeDraft,
    Locale,
    TutorReply,
)
from providers.base import BaseAIProvider


class DisabledAIProvider(BaseAIProvider):
    provider_name = "disabled"
    model_name = "none"

    def generate_tutor_reply(
        self, context: str, question: str, locale: Locale, level: str
    ) -> TutorReply:
        if locale == Locale.UR:
            return TutorReply(
                answer="AI استاد فی الحال غیر فعال ہے۔ آپ بغیر AI کے مکمل اسباق، حل شدہ مثالیں اور مشقی سوالات استعمال کر سکتے ہیں۔",
                hints=[
                    "سبق کی حل شدہ مثال (Worked Example) مرحلہ وار پڑھیں۔",
                    "مشق کے دوران ہر سوال کا اشارہ (Hint) دیکھیں اور فوری وضاحت سے سیکھیں۔",
                ],
                safety_flags=[],
                is_fallback=True,
                provider=self.provider_name,
                disclaimer="AI معاونت بند ہے — تمام بنیادی اسباق اور درست اسکورنگ مکمل طور پر کام کر رہے ہیں۔",
            )
        return TutorReply(
            answer="AI Tutor is currently unavailable. You can continue learning with full original lessons, step-by-step worked examples, and deterministic practice scoring.",
            hints=[
                "Review the lesson's Worked Example step by step.",
                "Use the built-in hints and detailed explanations after submitting practice.",
            ],
            safety_flags=[],
            is_fallback=True,
            provider=self.provider_name,
            disclaimer="AI is disabled — all core lessons and objective scoring work without AI.",
        )

    def evaluate_response(
        self, rubric: str, prompt: str, answer: str, locale: Locale
    ) -> EvaluationResult:
        disclaimer = (
            "AI کھلے جواب کا جائزہ فی الحال غیر فعال ہے۔ کوئی جعلی اسکور نہیں دکھایا گیا۔"
            if locale == Locale.UR
            else "AI open-response evaluation is currently disabled. No fake estimate is generated."
        )
        return EvaluationResult(
            rubric_criteria=[],
            strengths=[],
            improvements=[],
            estimated_level="unavailable",
            safety_flags=[],
            is_available=False,
            provider=self.provider_name,
            disclaimer=disclaimer,
        )

    def generate_practice(
        self, objectives: str, level: str, locale: Locale
    ) -> GeneratedPracticeDraft:
        return GeneratedPracticeDraft(
            questions=[],
            provider=self.provider_name,
            is_available=False,
            notice="AI draft practice generation is disabled. Configure an AI provider in secrets to draft questions.",
        )
