"""Bilingual English/Urdu UI strings, locale state helper, and RTL/accessibility CSS."""

from __future__ import annotations

import streamlit as st

from models.schemas import AccessibilityPrefs, Locale

TRANSLATIONS: dict[str, dict[str, str]] = {
    "app_name": {"en": "Ustaad AI", "ur": "استاد AI"},
    "tagline": {
        "en": "Free bilingual self-learning for foundational Math, English, and Urdu",
        "ur": "بنیادی ریاضی، انگریزی اور اردو کے لیے مفت دو لسانی خود تعلیمی پلیٹ فارم",
    },
    "nav_welcome": {"en": "Welcome", "ur": "خوش آمدید"},
    "nav_onboarding": {"en": "Start & Diagnostic", "ur": "آغاز اور تشخیصی جائزہ"},
    "nav_dashboard": {"en": "Dashboard", "ur": "ڈیش بورڈ"},
    "nav_subjects": {"en": "Subjects & Lessons", "ur": "مضامین اور اسباق"},
    "nav_lesson": {"en": "Lesson", "ur": "سبق"},
    "nav_practice": {"en": "Practice", "ur": "مشق"},
    "nav_tutor": {"en": "Ask Ustaad (AI)", "ur": "استاد سے پوچھیں (AI)"},
    "nav_progress": {"en": "My Progress", "ur": "میری پیش رفت"},
    "nav_profile": {"en": "Profile & Safety", "ur": "پروفائل اور تحفظ"},
    "nav_admin": {"en": "Admin Studio", "ur": "ایڈمن اسٹوڈیو"},
    "start_learning": {"en": "Start Learning", "ur": "سیکھنا شروع کریں"},
    "sign_in": {"en": "Sign In", "ur": "لاگ ان کریں"},
    "sign_up": {"en": "Create Free Account", "ur": "مفت اکاؤنٹ بنائیں"},
    "sign_out": {"en": "Sign Out", "ur": "لاگ آؤٹ"},
    "continue_guest": {"en": "Continue as Guest", "ur": "بطور مہمان جاری رکھیں"},
    "guest_badge": {"en": "Guest Mode (unsaved)", "ur": "مہمان موڈ (محفوظ نہیں)"},
    "student_badge": {"en": "Student Account", "ur": "طالب علم اکاؤنٹ"},
    "admin_badge": {"en": "Administrator", "ur": "ایڈمنسٹریٹر"},
    "level_beginner": {"en": "Beginner", "ur": "ابتدائی"},
    "level_developing": {"en": "Developing", "ur": "درمیانی"},
    "level_advancing": {"en": "Advancing", "ur": "اعلیٰ بنیادی"},
    "open_lesson": {"en": "Open Lesson", "ur": "سبق کھولیں"},
    "start_practice": {"en": "Start Practice", "ur": "مشق شروع کریں"},
    "ask_ustaad": {"en": "Ask Ustaad about this lesson", "ur": "اس سبق کے بارے میں استاد سے پوچھیں"},
    "submit_answers": {"en": "Submit Answers", "ur": "جوابات جمع کروائیں"},
    "retry_practice": {"en": "Try Again", "ur": "دوبارہ مشق کریں"},
    "empty_lessons": {
        "en": "No published lessons match this filter yet.",
        "ur": "اس فلٹر کے مطابق ابھی کوئی شائع شدہ سبق موجود نہیں ہے۔",
    },
    "ai_available": {"en": "AI Helper: Available", "ur": "AI مددگار: دستیاب"},
    "ai_unavailable": {"en": "AI Helper: Unavailable (Core Learning Active)", "ur": "AI مددگار: غیر دستیاب (بنیادی اسباق فعال)"},
}


def get_locale() -> Locale:
    raw = st.session_state.get("locale", Locale.EN.value)
    return Locale.UR if raw == Locale.UR.value else Locale.EN


def set_locale(locale: Locale) -> None:
    """Switch language while preserving active lesson ID, subject, and learner progress."""
    st.session_state["locale"] = locale.value
    if "user" in st.session_state and st.session_state["user"] is not None:
        st.session_state["user"].locale = locale


def t(key: str, locale: Locale | None = None) -> str:
    loc = locale or get_locale()
    entry = TRANSLATIONS.get(key)
    if not entry:
        return key
    return entry.get(loc.value, entry["en"])


def _on_language_change(widget_key: str) -> None:
    chosen = st.session_state.get(widget_key, Locale.EN.value)
    new_locale = Locale.UR if chosen == Locale.UR.value else Locale.EN
    set_locale(new_locale)


def render_language_toggle(key_prefix: str = "lang") -> Locale:
    current = get_locale()
    widget_key = f"{key_prefix}_toggle"
    # Keep every language toggle synchronized with the canonical session locale
    st.session_state[widget_key] = current.value

    options = [Locale.EN.value, Locale.UR.value]
    labels = {"en": "English", "ur": "اردو (Urdu)"}
    st.radio(
        "Language / زبان",
        options=options,
        format_func=lambda code: labels[code],
        horizontal=True,
        key=widget_key,
        on_change=_on_language_change,
        args=(widget_key,),
        label_visibility="collapsed",
    )
    return get_locale()


def inject_accessible_css(
    locale: Locale, prefs: AccessibilityPrefs | None = None
) -> None:
    """Inject mobile-first (320px+), RTL-aware, high-contrast, reduced-motion CSS."""
    prefs = prefs or AccessibilityPrefs()
    is_rtl = locale == Locale.UR
    direction = "rtl" if is_rtl else "ltr"
    text_align = "right" if is_rtl else "left"
    base_font_size = "1.125rem" if prefs.large_text else "1rem"
    line_height = "2.0" if is_rtl else "1.6"
    font_family = (
        "'Noto Naskh Arabic', 'Jameel Noori Nastaleeq', 'Segoe UI', Tahoma, sans-serif"
        if is_rtl
        else "'Inter', 'Segoe UI', system-ui, -apple-system, sans-serif"
    )

    bg_color = "#000000" if prefs.high_contrast else "#F8FAFC"
    card_bg = "#111827" if prefs.high_contrast else "#FFFFFF"
    fg_color = "#FFFFFF" if prefs.high_contrast else "#0F172A"
    border_color = "#FACC15" if prefs.high_contrast else "#E2E8F0"
    accent_color = "#FACC15" if prefs.high_contrast else "#0F766E"
    motion_css = (
        "*, *::before, *::after { transition: none !important; animation: none !important; }"
        if prefs.reduced_motion
        else "@media (prefers-reduced-motion: reduce) { *, *::before, *::after { transition: none !important; animation: none !important; } }"
    )

    st.markdown(
        f"""
        <style>
        html, body, [data-testid="stAppViewContainer"] {{
            direction: {direction};
            text-align: {text_align};
            font-family: {font_family};
            font-size: {base_font_size};
            line-height: {line_height};
            background-color: {bg_color};
            color: {fg_color};
        }}
        .block-container {{
            max-width: 960px;
            padding: 1rem 0.9rem 2.5rem 0.9rem;
        }}
        input, textarea, select {{
            unicode-bidi: plaintext;
            min-height: 44px;
        }}
        .stButton > button {{
            min-height: 44px;
            padding: 0.55rem 1rem;
            border-radius: 10px;
            font-weight: 600;
            border: 2px solid {accent_color};
        }}
        .stButton > button:focus-visible, input:focus-visible, textarea:focus-visible {{
            outline: 3px solid #D97706 !important;
            outline-offset: 2px !important;
        }}
        .ustaad-card {{
            background: {card_bg};
            border: 1px solid {border_color};
            border-radius: 12px;
            padding: 1rem 1.1rem;
            margin-bottom: 0.9rem;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.05);
        }}
        .ustaad-subject-card {{
            min-height: 225px;
            display: flex;
            flex-direction: column;
            justify-content: flex-start;
        }}
        .ustaad-subject-card h4 {{
            margin: 0 0 0.5rem 0;
            min-height: 3.1rem;
            line-height: 1.35;
        }}
        .ustaad-subject-card p {{
            margin: 0;
            flex: 1;
        }}
        @media (max-width: 640px) {{
            .ustaad-subject-card {{
                min-height: auto;
            }}
            .ustaad-subject-card h4 {{
                min-height: auto;
            }}
        }}
        .ustaad-badge {{
            display: inline-block;
            padding: 0.15rem 0.6rem;
            border-radius: 999px;
            font-size: 0.8rem;
            font-weight: 600;
            background: #CCFBF1;
            color: #115E59;
            margin-inline-end: 0.4rem;
        }}
        .ustaad-notice {{
            background: #FEF3C7;
            color: #78350F;
            border-inline-start: 4px solid #D97706;
            padding: 0.75rem 1rem;
            border-radius: 8px;
            margin: 0.75rem 0;
            font-size: 0.92rem;
        }}
        @media (max-width: 480px) {{
            .block-container {{
                padding: 0.6rem 0.55rem 2rem 0.55rem;
            }}
            .stButton > button {{
                width: 100%;
            }}
        }}
        {motion_css}
        </style>
        """,
        unsafe_allow_html=True,
    )
