"""Bilingual Speech-to-Text service for voice questions (English & Urdu).

Uses Groq Whisper (`whisper-large-v3-turbo`) when `GROQ_API_KEY` is configured,
with Gemini audio transcription fallback when `GEMINI_API_KEY` is configured.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass

import httpx

from models.schemas import Locale
from repositories.supabase_client import AppConfig

GROQ_AUDIO_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
GROQ_WHISPER_MODEL = "whisper-large-v3-turbo"
GEMINI_AUDIO_MODEL = "gemini-2.0-flash"
GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"


@dataclass(frozen=True)
class TranscriptionResult:
    text: str | None
    provider: str
    error: str | None = None


def transcribe_audio_question(
    audio_bytes: bytes,
    *,
    filename: str = "question.wav",
    locale: Locale = Locale.EN,
    config: AppConfig,
    http_client: httpx.Client | None = None,
) -> TranscriptionResult:
    """Transcribe a learner's spoken question into English or Urdu text."""
    if not audio_bytes:
        return TranscriptionResult(
            text=None, provider="none", error="No audio recorded."
        )

    lang_code = "ur" if getattr(locale, "value", str(locale)) == "ur" else "en"

    # Primary: Groq Whisper (fast, accurate for both Urdu and English)
    if config.groq_api_key:
        try:
            headers = {"Authorization": f"Bearer {config.groq_api_key}"}
            files = {"file": (filename, audio_bytes, "audio/wav")}
            data = {
                "model": GROQ_WHISPER_MODEL,
                "language": lang_code,
                "response_format": "json",
                "prompt": (
                    "اردو میں صاف تحریر کریں۔"
                    if lang_code == "ur"
                    else "Transcribe the student's question clearly in English."
                ),
            }
            if http_client is not None:
                resp = http_client.post(
                    GROQ_AUDIO_URL, headers=headers, files=files, data=data, timeout=25.0
                )
            else:
                with httpx.Client(timeout=25.0) as client:
                    resp = client.post(
                        GROQ_AUDIO_URL, headers=headers, files=files, data=data
                    )
            resp.raise_for_status()
            transcript = str(resp.json().get("text", "")).strip()
            if transcript:
                return TranscriptionResult(text=transcript, provider="groq-whisper")
            return TranscriptionResult(
                text=None,
                provider="groq-whisper",
                error="Could not hear clear speech. Please speak closer to the microphone and try again.",
            )
        except Exception as exc:
            # Fall through to Gemini if available; otherwise return honest error
            if not config.gemini_api_key:
                return TranscriptionResult(
                    text=None,
                    provider="groq-whisper",
                    error=f"Voice transcription failed ({type(exc).__name__}). Please type your question below.",
                )

    # Fallback: Gemini native audio transcription
    if config.gemini_api_key:
        try:
            b64_audio = base64.b64encode(audio_bytes).decode("ascii")
            url = f"{GEMINI_API_BASE}/{GEMINI_AUDIO_MODEL}:generateContent"
            headers = {
                "Content-Type": "application/json",
                "x-goog-api-key": config.gemini_api_key,
            }
            prompt = (
                "Transcribe this spoken student question verbatim in Urdu script (اردو). Return ONLY the transcribed Urdu text."
                if lang_code == "ur"
                else "Transcribe this spoken student question verbatim in English. Return ONLY the transcribed text."
            )
            payload = {
                "contents": [
                    {
                        "parts": [
                            {"text": prompt},
                            {
                                "inline_data": {
                                    "mime_type": "audio/wav",
                                    "data": b64_audio,
                                }
                            },
                        ]
                    }
                ],
                "generationConfig": {"temperature": 0.0},
            }
            if http_client is not None:
                resp = http_client.post(url, headers=headers, json=payload, timeout=25.0)
            else:
                with httpx.Client(timeout=25.0) as client:
                    resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            transcript = str(
                resp.json()["candidates"][0]["content"]["parts"][0]["text"]
            ).strip()
            if transcript:
                return TranscriptionResult(text=transcript, provider="gemini-audio")
        except Exception as exc:
            return TranscriptionResult(
                text=None,
                provider="gemini-audio",
                error=f"Voice transcription failed ({type(exc).__name__}). Please type your question below.",
            )

    return TranscriptionResult(
        text=None,
        provider="disabled",
        error="Voice transcription requires an active Groq or Gemini API key. Please type your question below.",
    )
