"""Gemini REST adapter implementing BaseAIProvider with timeouts and bounded retries."""

from __future__ import annotations

import httpx

from models.schemas import (
    EvaluationResult,
    GeneratedPracticeDraft,
    Locale,
    TutorReply,
)
from providers.base import (
    BaseAIProvider,
    ProviderError,
    parse_evaluation_result,
    parse_practice_draft,
    parse_tutor_reply,
    render_prompt_template,
)

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"


class GeminiAIProvider(BaseAIProvider):
    provider_name = "gemini"

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "gemini-2.0-flash",
        timeout_seconds: float = 15.0,
        max_retries: int = 1,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._api_key = api_key
        self.model_name = model
        self._timeout = timeout_seconds
        self._max_retries = max_retries
        self._http_client = http_client

    def _call_generate(
        self, prompt_text: str, *, locale: Locale | None = None
    ) -> str:
        url = f"{GEMINI_API_BASE}/{self.model_name}:generateContent"
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self._api_key,
        }
        effective_prompt = prompt_text
        if locale is not None and getattr(locale, "value", str(locale)) == "ur":
            effective_prompt = (
                "CRITICAL LANGUAGE RULE: The learner selected Urdu (ur). "
                "Write ALL human-readable JSON values ('answer', 'hints', 'strengths', "
                "'improvements', 'comment') strictly in natural Urdu script (اردو), NEVER English.\n\n"
                + prompt_text
            )
        payload = {
            "contents": [{"parts": [{"text": effective_prompt}]}],
            "generationConfig": {
                "temperature": 0.3,
                "responseMimeType": "application/json",
            },
        }
        last_error: Exception | None = None
        for _ in range(self._max_retries + 1):
            try:
                if self._http_client is not None:
                    resp = self._http_client.post(
                        url, headers=headers, json=payload, timeout=self._timeout
                    )
                else:
                    with httpx.Client(timeout=self._timeout) as client:
                        resp = client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                body = resp.json()
                return str(body["candidates"][0]["content"]["parts"][0]["text"])
            except Exception as exc:
                last_error = exc
        raise ProviderError(
            f"Gemini request failed after retries: {type(last_error).__name__}"
        )

    def generate_tutor_reply(
        self, context: str, question: str, locale: Locale, level: str
    ) -> TutorReply:
        rendered = render_prompt_template(
            "tutor.txt",
            {
                "lesson_context": context[:1500],
                "level": level,
                "locale": locale.value,
                "learner_question": question[:800],
            },
        )
        raw = self._call_generate(rendered, locale=locale)
        return parse_tutor_reply(raw, provider=self.provider_name, locale=locale)

    def evaluate_response(
        self, rubric: str, prompt: str, answer: str, locale: Locale
    ) -> EvaluationResult:
        rendered = render_prompt_template(
            "evaluation.txt",
            {
                "rubric": rubric[:1000],
                "prompt": prompt[:800],
                "locale": locale.value,
                "learner_answer": answer[:1500],
            },
        )
        raw = self._call_generate(rendered, locale=locale)
        return parse_evaluation_result(raw, provider=self.provider_name, locale=locale)

    def generate_practice(
        self, objectives: str, level: str, locale: Locale
    ) -> GeneratedPracticeDraft:
        rendered = render_prompt_template(
            "practice_generation.txt",
            {
                "objectives": objectives[:1000],
                "level": level,
                "locale": locale.value,
            },
        )
        raw = self._call_generate(rendered, locale=locale)
        return parse_practice_draft(raw, provider=self.provider_name)
