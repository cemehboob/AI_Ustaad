"""Unit tests for Vision OCR math expression extraction (Groq mock, Gemini mock, and disabled fallback)."""

from __future__ import annotations

import httpx

from repositories.supabase_client import AppConfig
from services.math_ocr import extract_math_from_image
from services.math_solver import solve_math_question


def _cfg(**overrides: object) -> AppConfig:
    base = dict(
        supabase_url="",
        supabase_anon_key="",
        ai_provider="groq",
        ai_enabled=True,
        groq_api_key="test-groq",
        groq_model="openai/gpt-oss-20b",
        groq_failover_model="",
        gemini_api_key="",
        gemini_model="gemini-2.0-flash",
        ai_daily_user_quota=20,
        ai_daily_global_quota=500,
        ai_timeout_seconds=10.0,
        ai_max_retries=1,
    )
    base.update(overrides)
    return AppConfig(**base)  # type: ignore[arg-type]


def test_groq_vision_extracts_fraction_and_solves_deterministically() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer test-groq"
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "3/5 + 2/3"}}]},
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    res = extract_math_from_image(
        b"\xff\xd8\xff\xe0fake-jpeg", "image/jpeg", config=_cfg(), http_client=client
    )
    assert res.ok is True
    assert res.extracted_text == "3/5 + 2/3"

    # Deterministic solver verifies 3/5 + 2/3 = 19/15
    sol = solve_math_question(res.extracted_text)
    assert sol.ok and sol.validated
    assert "19/15" in sol.answer_display


def test_gemini_vision_extracts_expression() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["x-goog-api-key"] == "test-gemini"
        return httpx.Response(
            200,
            json={"candidates": [{"content": {"parts": [{"text": "Solve 2x + 4 = 12"}]}}]},
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    cfg = _cfg(ai_provider="gemini", groq_api_key="", gemini_api_key="test-gemini")
    res = extract_math_from_image(
        b"\x89PNGfake", "image/png", config=cfg, http_client=client
    )
    assert res.ok is True
    assert res.extracted_text == "Solve 2x + 4 = 12"


def test_no_api_key_returns_honest_fallback() -> None:
    cfg = _cfg(ai_provider="disabled", ai_enabled=False, groq_api_key="", gemini_api_key="")
    res = extract_math_from_image(b"\xff\xd8fake", "image/jpeg", config=cfg)
    assert res.ok is False
    assert "GROQ_API_KEY" in res.message


def test_groq_vision_404_falls_back_to_next_vision_model_and_strips_think() -> None:
    import json

    tried_models: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        model = body["model"]
        tried_models.append(model)
        if len(tried_models) == 1:
            return httpx.Response(404, json={"error": {"message": "model not found"}})
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "<think>reading fraction</think>\n3/5 + 2/3"}}]},
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    res = extract_math_from_image(
        b"\xff\xd8fake",
        "image/jpeg",
        config=_cfg(),
        http_client=client,
        preferred_vision_model="deprecated/model-id",
    )
    assert res.ok is True
    assert res.extracted_text == "3/5 + 2/3"
    assert tried_models[0] == "deprecated/model-id"
    assert tried_models[1] == "qwen/qwen3.8-27b"
