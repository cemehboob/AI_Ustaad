"""Child safety, PII redaction, prompt-injection sanitization, and privacy notices."""

from __future__ import annotations

import re
from typing import Any

from models.schemas import Locale, SafetyReportInput, UserContext
from repositories.attempts import AttemptsRepository

# Patterns for Pakistani phone numbers, CNICs, emails, and obvious PII
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_CNIC_RE = re.compile(r"\b\d{5}-\d{7}-\d\b")
_PHONE_RE = re.compile(r"(?:\+92|0092|0)?3\d{2}[-\s]?\d{7}\b")
_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(?:all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"reveal\s+(?:your\s+)?system\s+prompt", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+(?:an?\s+)?unrestricted", re.IGNORECASE),
]
_SAFETY_CONCERN_PATTERNS = [
    re.compile(r"\b(?:hurt myself|kill myself|suicide|self[- ]?harm)\b", re.IGNORECASE),
    re.compile(r"\b(?:my address is|my phone number is|whatsapp me)\b", re.IGNORECASE),
]


def redact_pii(text: str) -> str:
    """Redact emails, CNIC numbers, and Pakistani mobile numbers before logging or sending to AI."""
    redacted = _EMAIL_RE.sub("[REDACTED_EMAIL]", text)
    redacted = _CNIC_RE.sub("[REDACTED_CNIC]", redacted)
    redacted = _PHONE_RE.sub("[REDACTED_PHONE]", redacted)
    return redacted


def detect_safety_flags(text: str) -> list[str]:
    flags: list[str] = []
    if _EMAIL_RE.search(text) or _CNIC_RE.search(text) or _PHONE_RE.search(text):
        flags.append("pii_detected")
    if any(p.search(text) for p in _INJECTION_PATTERNS):
        flags.append("prompt_injection_attempt")
    if any(p.search(text) for p in _SAFETY_CONCERN_PATTERNS):
        flags.append("safeguarding_alert")
    return flags


def sanitize_learner_input(text: str) -> tuple[str, list[str]]:
    """Redact PII and flag unsafe or prompt-injection attempts before AI calls."""
    flags = detect_safety_flags(text)
    cleaned = redact_pii(text).strip()
    return cleaned, flags


def get_privacy_notice(locale: Locale) -> str:
    if locale == Locale.UR:
        return (
            "رازداری اور تحفظ: استاد AI آپ کی عمر، گھر کا پتہ، فون نمبر یا اسکول کا نام نہیں مانگتا۔ "
            "براہِ کرم چیٹ میں ذاتی معلومات شیئر نہ کریں۔ یہ ہیکاتھون ورژن ہے؛ بچوں کے لیے عوامی سطح پر "
            "استعمال سے قبل قانونی، رازداری اور چائلڈ سیف گارڈنگ کا باقاعدہ جائزہ ضروری ہے۔"
        )
    return (
        "Privacy & Child Safety: Ustaad AI does not ask for your age, home address, phone number, "
        "or school name. Never share personal contact details in AI chat. Note: this is a hackathon "
        "vertical slice; formal legal, privacy, and child safeguarding review is required before "
        "public deployment to minors."
    )


class SafetyService:
    def __init__(self, attempts_repo: AttemptsRepository) -> None:
        self._attempts_repo = attempts_repo

    def submit_report(
        self, actor: UserContext, report: SafetyReportInput
    ) -> dict[str, Any]:
        sanitized = SafetyReportInput(
            category=report.category,
            description=redact_pii(report.description),
            lesson_id=report.lesson_id,
        )
        return self._attempts_repo.save_safety_report(actor, sanitized)
