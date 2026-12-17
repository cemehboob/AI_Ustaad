"""Vision-based mathematical expression extractor for uploaded images and camera scans.

Design invariant:
- Vision AI is used ONLY to transcribe the visible math expression (e.g. '3/5 + 2/3').
- Solving and accuracy validation remain 100% deterministic in services/math_solver.py.
- Supports Groq Vision (Llama 4 Scout) and Gemini Vision using existing app secrets,
  with honest fallback when no vision API key is configured.
"""

from __future__ import annotations

import base64
import re
from dataclasses import dataclass

import httpx

import os

from repositories.supabase_client import AppConfig, load_config

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_VISION_MODEL = "qwen/qwen3.8-27b"
GROQ_VISION_FALLBACK_MODELS: tuple[str, ...] = (
    "qwen/qwen3.8-27b",
    "meta-models/muse-spark-open",
)
GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"

_OCR_INSTRUCTION = (
    "Transcribe ONLY the mathematical expression or math word problem shown in this image "
    "into a single clean line of plain text suitable for a calculator or math solver. "
    "Convert stacked fractions into slash notation (for example, write 3/5 + 2/3). "
    "Do NOT solve it, do NOT explain it, and do NOT wrap it in LaTeX or markdown."
)


@dataclass(frozen=True)
class MathOCRResult:
    ok: bool
    extracted_text: str
    provider: str
    message: str


def _clean_extracted_math(raw: str) -> str:
    text = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL).strip()
    text = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", text).strip()
    text = text.replace("$", "").replace("\\frac", "")
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    return lines[0] if lines else ""


def _resolve_groq_vision_candidates(preferred_model: str | None = None) -> list[str]:
    candidates: list[str] = []
    for m in (
        preferred_model,
        os.environ.get("GROQ_VISION_MODEL", "").strip(),
        *GROQ_VISION_FALLBACK_MODELS,
    ):
        if m and m.strip() and m.strip() not in candidates:
            candidates.append(m.strip())
    return candidates


def _extract_via_groq(
    image_bytes: bytes,
    mime_type: str,
    api_key: str,
    timeout: float,
    http_client: httpx.Client | None = None,
    preferred_model: str | None = None,
) -> MathOCRResult:
    b64 = base64.b64encode(image_bytes).decode("ascii")
    data_uri = f"data:{mime_type};base64,{b64}"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    candidates = _resolve_groq_vision_candidates(preferred_model)
    last_error = "Groq Vision failed"

    for model_id in candidates:
        payload = {
            "model": model_id,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": _OCR_INSTRUCTION},
                        {"type": "image_url", "image_url": {"url": data_uri}},
                    ],
                }
            ],
            "temperature": 0.0,
            "max_tokens": 200,
        }
        try:
            if http_client is not None:
                resp = http_client.post(
                    GROQ_API_URL, headers=headers, json=payload, timeout=timeout
                )
            else:
                with httpx.Client(timeout=timeout) as client:
                    resp = client.post(GROQ_API_URL, headers=headers, json=payload)
            resp.raise_for_status()
            raw = str(resp.json()["choices"][0]["message"]["content"])
            cleaned = _clean_extracted_math(raw)
            if not cleaned:
                return MathOCRResult(False, "", "groq", "No readable math text was detected in this image.")
            return MathOCRResult(True, cleaned, "groq", f"Extracted via Groq Vision ({model_id}): {cleaned}")
        except httpx.HTTPStatusError as exc:
            code = exc.response.status_code
            try:
                detail = exc.response.json().get("error", {}).get("message", "")
            except Exception:
                detail = exc.response.text[:140]
            last_error = f"Groq Vision error (HTTP {code}: {detail})"
            if code in {404, 400}:
                continue
            return MathOCRResult(False, "", "groq", last_error)
        except Exception as exc:
            last_error = f"Groq Vision error ({type(exc).__name__})"
            return MathOCRResult(False, "", "groq", last_error)

    return MathOCRResult(False, "", "groq", last_error)


def _extract_via_gemini(
    image_bytes: bytes,
    mime_type: str,
    api_key: str,
    model: str,
    timeout: float,
    http_client: httpx.Client | None = None,
) -> MathOCRResult:
    b64 = base64.b64encode(image_bytes).decode("ascii")
    url = f"{GEMINI_API_BASE}/{model}:generateContent"
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": api_key,
    }
    payload = {
        "contents": [
            {
                "parts": [
                    {"text": _OCR_INSTRUCTION},
                    {"inline_data": {"mime_type": mime_type, "data": b64}},
                ]
            }
        ],
        "generationConfig": {"temperature": 0.0},
    }
    try:
        if http_client is not None:
            resp = http_client.post(url, headers=headers, json=payload, timeout=timeout)
        else:
            with httpx.Client(timeout=timeout) as client:
                resp = client.post(url, headers=headers, json=payload)
        resp.raise_for_status()
        raw = str(resp.json()["candidates"][0]["content"]["parts"][0]["text"])
        cleaned = _clean_extracted_math(raw)
        if not cleaned:
            return MathOCRResult(False, "", "gemini", "No readable math text was detected in this image.")
        return MathOCRResult(True, cleaned, "gemini", f"Extracted via Gemini Vision: {cleaned}")
    except httpx.HTTPStatusError as exc:
        return MathOCRResult(
            False, "", "gemini", f"Gemini Vision error (HTTP {exc.response.status_code})"
        )
    except Exception as exc:
        return MathOCRResult(False, "", "gemini", f"Gemini Vision error ({type(exc).__name__})")


def extract_math_from_image(
    image_bytes: bytes,
    mime_type: str = "image/jpeg",
    *,
    config: AppConfig | None = None,
    http_client: httpx.Client | None = None,
    preferred_vision_model: str | None = None,
) -> MathOCRResult:
    """Extract a math expression from image bytes using configured Groq or Gemini Vision."""
    cfg = config or load_config()
    if not image_bytes:
        return MathOCRResult(False, "", "none", "Empty image uploaded.")

    # Prefer configured active provider, with fallback to whichever key is available
    if cfg.ai_provider == "gemini" and cfg.gemini_api_key:
        res = _extract_via_gemini(
            image_bytes, mime_type, cfg.gemini_api_key, cfg.gemini_model, cfg.ai_timeout_seconds, http_client
        )
        if res.ok or not cfg.groq_api_key:
            return res

    if cfg.groq_api_key:
        res = _extract_via_groq(
            image_bytes,
            mime_type,
            cfg.groq_api_key,
            cfg.ai_timeout_seconds,
            http_client,
            preferred_model=preferred_vision_model,
        )
        if res.ok or not cfg.gemini_api_key:
            return res

    if cfg.gemini_api_key:
        return _extract_via_gemini(
            image_bytes, mime_type, cfg.gemini_api_key, cfg.gemini_model, cfg.ai_timeout_seconds, http_client
        )

    return MathOCRResult(
        False,
        "",
        "disabled",
        "Image math reading requires GROQ_API_KEY or GEMINI_API_KEY in Secrets. You can still type the expression below to solve it.",
    )
