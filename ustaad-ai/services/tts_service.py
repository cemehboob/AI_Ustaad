"""Bilingual English & Urdu Text-to-Speech (TTS) audio generator using gTTS.

Generates base64 MP3 data URIs for simulation scenes so Urdu (ur) and English (en)
narration plays reliably across all browsers and devices even when OS-level Urdu
Web Speech voices are not installed. Fails gracefully to None when offline.
"""

from __future__ import annotations

import base64
import io

from models.schemas import Locale


def synthesize_mp3_data_uri(text: str, locale: Locale) -> str | None:
    """Return a data:audio/mpeg;base64 URI for text in Urdu or English, or None if unavailable."""
    cleaned = text.strip()
    if not cleaned:
        return None
    lang_code = "ur" if locale == Locale.UR else "en"
    try:
        from gtts import gTTS

        buf = io.BytesIO()
        tts = gTTS(text=cleaned[:600], lang=lang_code, slow=False)
        tts.write_to_fp(buf)
        encoded = base64.b64encode(buf.getvalue()).decode("ascii")
        return f"data:audio/mpeg;base64,{encoded}"
    except Exception:
        return None
