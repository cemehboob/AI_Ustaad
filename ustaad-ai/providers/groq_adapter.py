"""Groq REST adapter implementing BaseAIProvider with timeouts and bounded retries."""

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

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"


class GroqAIProvider(BaseAIProvider):
    provider_name = "groq"

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "openai/gpt-oss-20b",
        failover_model: str = "",
        timeout_seconds: float = 15.0,
        max_retries: int = 1,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._api_key = api_key
        self.model_name = model
        self.failover_model_name = failover_model.strip()
        self._timeout = timeout_seconds
        self._max_retries = max_retries
        self._http_client = http_client

    def _call_single_model(
        self, model_id: str, prompt_text: str, *, locale: Locale | None = None
    ) -> str:
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        sys_content = (
            "You are Ustaad AI. Follow all safety rules and respond ONLY with a valid JSON object."
        )
        if locale is not None and getattr(locale, "value", str(locale)) == "ur":
            sys_content += (
                " CRITICAL LANGUAGE RULE: The learner selected Urdu (ur). "
                "You MUST write ALL human-readable text values ('answer', 'hints', "
                "'strengths', 'improvements', 'comment') in natural Urdu script (اردو). "
                "NEVER write explanations or hints in English."
            )
        base_messages = [
            {"role": "system", "content": sys_content},
            {"role": "user", "content": prompt_text},
        ]
        use_json_mode = True
        last_error_detail = "unknown error"

        for _ in range(self._max_retries + 2):
            payload: dict[str, object] = {
                "model": model_id,
                "messages": base_messages,
                "temperature": 0.3,
            }
            if use_json_mode:
                payload["response_format"] = {"type": "json_object"}
            try:
                if self._http_client is not None:
                    resp = self._http_client.post(
                        GROQ_API_URL, headers=headers, json=payload, timeout=self._timeout
                    )
                else:
                    with httpx.Client(timeout=self._timeout) as client:
                        resp = client.post(GROQ_API_URL, headers=headers, json=payload)

                if resp.status_code == 400 and use_json_mode:
                    use_json_mode = False
                    try:
                        err_body = resp.json().get("error", {}).get("message", resp.text[:160])
                    except Exception:
                        err_body = resp.text[:160]
                    last_error_detail = f"HTTP 400: {err_body}"
                    continue

                resp.raise_for_status()
                body = resp.json()
                return str(body["choices"][0]["message"]["content"])
            except httpx.HTTPStatusError as exc:
                status_code = exc.response.status_code
                try:
                    err_msg = exc.response.json().get("error", {}).get("message", "")
                except Exception:
                    err_msg = exc.response.text[:160]
                last_error_detail = f"HTTP {status_code}: {err_msg or exc.response.reason_phrase}"
                if status_code in {401, 403, 404}:
                    break
            except Exception as exc:
                last_error_detail = f"{type(exc).__name__}"

        raise ProviderError(f"Groq model '{model_id}' failed ({last_error_detail})")

    def _call_chat(self, prompt_text: str, *, locale: Locale | None = None) -> str:
        try:
            return self._call_single_model(self.model_name, prompt_text, locale=locale)
        except ProviderError as primary_exc:
            if self.failover_model_name and self.failover_model_name != self.model_name:
                try:
                    return self._call_single_model(
                        self.failover_model_name, prompt_text, locale=locale
                    )
                except ProviderError as failover_exc:
                    raise ProviderError(
                        f"{primary_exc}; failover also failed: {failover_exc}"
                    ) from failover_exc
            raise

    def test_model(self, model_id: str) -> tuple[bool, str]:
        """Run a lightweight connectivity check against a specific Groq model ID."""
        cleaned = model_id.strip()
        if not cleaned:
            return False, "Please enter a Model ID to test."
        try:
            self._call_single_model(
                cleaned, 'Reply with JSON: {"status": "ok"}'
            )
            return True, f"Connected! Model '{cleaned}' responded successfully."
        except ProviderError as exc:
            return False, str(exc)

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
        raw = self._call_chat(rendered, locale=locale)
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
        raw = self._call_chat(rendered, locale=locale)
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
        raw = self._call_chat(rendered, locale=locale)
        return parse_practice_draft(raw, provider=self.provider_name)
