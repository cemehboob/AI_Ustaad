"""Unit tests for voice question STT, Urdu phonetic keyboard, and strict Urdu AI replies."""

from __future__ import annotations

import json

import httpx

from models.schemas import Locale
from providers.groq_adapter import GroqAIProvider
from repositories.supabase_client import AppConfig
from services.speech_to_text import transcribe_audio_question
from services.urdu_phonetic import URDU_PHONETIC_ROWS, phonetic_to_urdu


def _cfg(*, groq_key: str = "", gemini_key: str = "") -> AppConfig:
    return AppConfig(
        supabase_url="",
        supabase_anon_key="",
        ai_provider="groq" if groq_key else ("gemini" if gemini_key else "disabled"),
        groq_api_key=groq_key,
        groq_model="openai/gpt-oss-20b",
        groq_failover_model="",
        gemini_api_key=gemini_key,
        gemini_model="gemini-2.0-flash",
        ai_enabled=bool(groq_key or gemini_key),
        ai_daily_user_quota=20,
        ai_daily_global_quota=500,
        ai_timeout_seconds=15.0,
        ai_max_retries=1,
    )


def test_urdu_phonetic_transliteration_and_layout() -> None:
    assert phonetic_to_urdu("slam") == "سلام"
    assert "ش" in phonetic_to_urdu("shukriya")
    assert "خ" in phonetic_to_urdu("khurak")
    assert "چ" in phonetic_to_urdu("chand")
    assert phonetic_to_urdu("?") == "؟"
    # Existing Urdu text and digits stay untouched
    assert phonetic_to_urdu("پودے 123") == "پودے 123"
    assert len(URDU_PHONETIC_ROWS) == 4


def test_groq_whisper_transcribes_urdu_and_english_voice() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["body_preview"] = request.content.decode("utf-8", errors="ignore")
        return httpx.Response(200, json={"text": "پودے خوراک کیسے بناتے ہیں؟"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    res = transcribe_audio_question(
        b"RIFF....WAVEfmt ",
        locale=Locale.UR,
        config=_cfg(groq_key="test-groq-key"),
        http_client=client,
    )
    assert res.provider == "groq-whisper"
    assert res.text == "پودے خوراک کیسے بناتے ہیں؟"
    assert "audio/transcriptions" in str(captured["url"])
    assert "whisper-large-v3-turbo" in str(captured["body_preview"])


def test_voice_transcription_disabled_honest_fallback() -> None:
    res = transcribe_audio_question(
        b"RIFF....WAVEfmt ",
        locale=Locale.EN,
        config=_cfg(),
    )
    assert res.text is None
    assert res.provider == "disabled"
    assert "API key" in (res.error or "")


def test_groq_adapter_enforces_strict_urdu_system_rule() -> None:
    captured_payload: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured_payload.update(json.loads(request.content.decode("utf-8")))
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "answer": "پودے سورج کی روشنی، پانی اور کاربن ڈائی آکسائیڈ سے خوراک بناتے ہیں۔",
                                    "hints": ["پودے کے پتوں کے کردار پر غور کریں۔"],
                                    "safety_flags": [],
                                }
                            )
                        }
                    }
                ]
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    provider = GroqAIProvider(api_key="test-key", http_client=client)
    reply = provider.generate_tutor_reply(
        context="Photosynthesis",
        question="How do plants make food?",
        locale=Locale.UR,
        level="beginner",
    )
    sys_msg = captured_payload["messages"][0]["content"]  # type: ignore[index]
    assert "CRITICAL LANGUAGE RULE" in sys_msg
    assert "اردو" in sys_msg
    assert "پودے" in reply.answer
