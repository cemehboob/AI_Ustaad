"""Bilingual English/Urdu UI strings, locale state helper, and RTL/accessibility CSS."""

from __future__ import annotations

import base64
from pathlib import Path

import streamlit as st

from models.schemas import AccessibilityPrefs, Locale

LANG_ICON_PATH = Path(__file__).resolve().parent.parent / "assets" / "lang_switch.png"


@st.cache_data
def get_lang_icon_data_uri() -> str | None:
    if not LANG_ICON_PATH.exists():
        return None
    b64 = base64.b64encode(LANG_ICON_PATH.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{b64}"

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


URDU_FORCED_SUBJECTS: frozenset[str] = frozenset({"urdu", "islamiat"})


def get_locale() -> Locale:
    raw = st.session_state.get("locale", Locale.EN.value)
    return Locale.UR if raw == Locale.UR.value else Locale.EN


def get_preferred_locale() -> Locale:
    raw = st.session_state.get("preferred_locale", st.session_state.get("locale", Locale.EN.value))
    return Locale.UR if raw == Locale.UR.value else Locale.EN


def set_locale(locale: Locale, *, update_preferred: bool = True) -> None:
    """Switch language while preserving active lesson ID, subject, and learner progress."""
    st.session_state["locale"] = locale.value
    if update_preferred:
        st.session_state["preferred_locale"] = locale.value
    if "user" in st.session_state and st.session_state["user"] is not None:
        st.session_state["user"].locale = locale


def apply_subject_locale(subject_slug: str | None) -> bool:
    """Force Urdu when Urdu/Islamiat is selected; restore user's preferred language otherwise.

    Returns True if the active locale changed (caller may trigger st.rerun()).
    """
    if not subject_slug:
        return False
    if "preferred_locale" not in st.session_state:
        st.session_state["preferred_locale"] = get_locale().value
    prev_subject = st.session_state.get("_last_subject_for_locale")
    st.session_state["_last_subject_for_locale"] = subject_slug

    current = get_locale()
    if subject_slug in URDU_FORCED_SUBJECTS:
        if current != Locale.UR:
            set_locale(Locale.UR, update_preferred=False)
            return True
        return False

    # Non-Urdu-forced subject: if switching away from a forced subject or subject changed,
    # restore the user's preferred language.
    if prev_subject != subject_slug:
        preferred = get_preferred_locale()
        if current != preferred:
            set_locale(preferred, update_preferred=False)
            return True
    return False


def t(key: str, locale: Locale | None = None) -> str:
    loc = locale or get_locale()
    entry = TRANSLATIONS.get(key)
    if not entry:
        return key
    return entry.get(loc.value, entry["en"])


def _toggle_language_callback() -> None:
    current = get_locale()
    set_locale(Locale.UR if current == Locale.EN else Locale.EN)


def render_language_toggle(key_prefix: str = "topbar_lang") -> Locale:
    """Render a compact single-click language switch button with the custom A <-> ا icon."""
    current = get_locale()
    btn_key = f"{key_prefix}_toggle_btn"
    label = "اردو" if current == Locale.EN else "English"
    tooltip = (
        "Switch to Urdu (اردو)"
        if current == Locale.EN
        else "Switch to English (انگریزی)"
    )
    st.button(
        label,
        key=btn_key,
        on_click=_toggle_language_callback,
        help=tooltip,
        use_container_width=True,
    )
    return get_locale()


THEMES: dict[str, dict[str, str]] = {
    "emerald_slate": {
        "label_en": "Emerald Slate",
        "label_ur": "زمردی سلیٹ",
        "bg": "#F8FAFC",
        "sidebar_bg": "#F1F5F9",
        "card_bg": "#FFFFFF",
        "fg": "#0F172A",
        "border": "#E2E8F0",
        "accent": "#0F766E",
        "badge_bg": "#CCFBF1",
        "badge_fg": "#115E59",
        "notice_bg": "#FEF3C7",
        "notice_fg": "#78350F",
        "notice_border": "#D97706",
    },
    "warm_sand": {
        "label_en": "Warm Sand",
        "label_ur": "نرم ریتلا",
        "bg": "#FAF7F2",
        "sidebar_bg": "#F3EDE2",
        "card_bg": "#FFFFFF",
        "fg": "#1C1917",
        "border": "#E7DEC8",
        "accent": "#9A3412",
        "badge_bg": "#FFEDD5",
        "badge_fg": "#9A3412",
        "notice_bg": "#FEF3C7",
        "notice_fg": "#78350F",
        "notice_border": "#B45309",
    },
    "classic_navy": {
        "label_en": "Classic Navy",
        "label_ur": "کلاسک نیوی",
        "bg": "#F4F6FA",
        "sidebar_bg": "#EAEFF7",
        "card_bg": "#FFFFFF",
        "fg": "#0F172A",
        "border": "#CBD5E1",
        "accent": "#1E3A8A",
        "badge_bg": "#DBEAFE",
        "badge_fg": "#1E3A8A",
        "notice_bg": "#FEF3C7",
        "notice_fg": "#78350F",
        "notice_border": "#D97706",
    },
    "midnight_slate": {
        "label_en": "Midnight Slate",
        "label_ur": "شبِ سلیٹ (ڈارک)",
        "bg": "#0F172A",
        "sidebar_bg": "#111C33",
        "card_bg": "#1E293B",
        "fg": "#F1F5F9",
        "border": "#334155",
        "accent": "#14B8A6",
        "badge_bg": "#134E4A",
        "badge_fg": "#CCFBF1",
        "notice_bg": "#3B2F13",
        "notice_fg": "#FDE68A",
        "notice_border": "#F59E0B",
    },
}


def get_theme() -> str:
    raw = st.session_state.get("ui_theme", "emerald_slate")
    return raw if raw in THEMES else "emerald_slate"


def set_theme(theme_key: str) -> None:
    if theme_key in THEMES:
        st.session_state["ui_theme"] = theme_key


def _on_theme_change(widget_key: str) -> None:
    chosen = st.session_state.get(widget_key, "emerald_slate")
    set_theme(str(chosen))


def render_theme_selector(locale: Locale, key_prefix: str = "topbar_theme") -> str:
    current = get_theme()
    widget_key = f"{key_prefix}_select"
    st.session_state[widget_key] = current
    label_field = "label_ur" if locale == Locale.UR else "label_en"
    st.selectbox(
        "Theme",
        options=list(THEMES.keys()),
        format_func=lambda k: THEMES[k][label_field],
        key=widget_key,
        on_change=_on_theme_change,
        args=(widget_key,),
        label_visibility="collapsed",
    )
    return get_theme()


def inject_accessible_css(
    locale: Locale,
    prefs: AccessibilityPrefs | None = None,
    theme_key: str | None = None,
) -> None:
    """Inject mobile-first (320px+), RTL-aware, themed, high-contrast, reduced-motion CSS."""
    prefs = prefs or AccessibilityPrefs()
    theme = THEMES.get(theme_key or get_theme(), THEMES["emerald_slate"])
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

    bg_color = "#000000" if prefs.high_contrast else theme["bg"]
    sidebar_bg = "#0A0A0A" if prefs.high_contrast else theme["sidebar_bg"]
    card_bg = "#111827" if prefs.high_contrast else theme["card_bg"]
    fg_color = "#FFFFFF" if prefs.high_contrast else theme["fg"]
    border_color = "#FACC15" if prefs.high_contrast else theme["border"]
    accent_color = "#FACC15" if prefs.high_contrast else theme["accent"]
    badge_bg = "#374151" if prefs.high_contrast else theme["badge_bg"]
    badge_fg = "#FACC15" if prefs.high_contrast else theme["badge_fg"]
    notice_bg = "#1F2937" if prefs.high_contrast else theme["notice_bg"]
    notice_fg = "#FEF08A" if prefs.high_contrast else theme["notice_fg"]
    notice_border = "#FACC15" if prefs.high_contrast else theme["notice_border"]
    motion_css = (
        "*, *::before, *::after { transition: none !important; animation: none !important; }"
        if prefs.reduced_motion
        else "@media (prefers-reduced-motion: reduce) { *, *::before, *::after { transition: none !important; animation: none !important; } }"
    )

    lang_icon_uri = get_lang_icon_data_uri()
    lang_icon_css = (
        f"""
        .st-key-topbar_lang_toggle_btn button {{
            background-image: url("{lang_icon_uri}") !important;
            background-repeat: no-repeat !important;
            background-size: 22px 21px !important;
            background-position: {'calc(100% - 8px) center' if is_rtl else '8px center'} !important;
            {'padding-right: 34px !important; padding-left: 10px !important;' if is_rtl else 'padding-left: 34px !important; padding-right: 10px !important;'}
        }}
        """
        if lang_icon_uri
        else ""
    )

    is_dark = prefs.high_contrast or (theme_key or get_theme()) == "midnight_slate"
    btn_hover_bg = "#273549" if is_dark else "#F1F5F9"
    dark_overrides_css = (
        f"""
        [data-testid="stHeader"] {{
            background-color: {bg_color} !important;
        }}
        [data-testid="stAlert"] {{
            background-color: {card_bg} !important;
            border: 1px solid {border_color} !important;
            color: {fg_color} !important;
        }}
        [data-testid="stAlert"] p, [data-testid="stAlert"] span {{
            color: {fg_color} !important;
        }}
        [data-baseweb="select"] > div,
        [data-baseweb="input"] > div,
        [data-baseweb="textarea"] > div {{
            background-color: {card_bg} !important;
            color: {fg_color} !important;
            border-color: {border_color} !important;
        }}
        [data-baseweb="select"] span,
        [data-baseweb="select"] svg {{
            color: {fg_color} !important;
            fill: {fg_color} !important;
        }}
        """
        if is_dark
        else f"""
        [data-testid="stHeader"] {{
            background-color: {bg_color} !important;
        }}
        """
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
        [data-testid="stSidebar"] {{
            background-color: {sidebar_bg};
            color: {fg_color};
        }}
        [data-testid="stAppViewContainer"] h1,
        [data-testid="stAppViewContainer"] h2,
        [data-testid="stAppViewContainer"] h3,
        [data-testid="stAppViewContainer"] h4,
        [data-testid="stAppViewContainer"] p,
        [data-testid="stAppViewContainer"] label,
        [data-testid="stSidebar"] p,
        [data-testid="stSidebar"] span {{
            color: {fg_color};
        }}
        .block-container {{
            max-width: 980px;
            padding: 3.2rem 0.9rem 2rem 0.9rem;
        }}
        input, textarea, select {{
            unicode-bidi: plaintext;
            min-height: 36px;
        }}
        [data-baseweb="select"] > div {{
            min-height: 36px !important;
            height: 36px !important;
            border-radius: 8px !important;
            font-size: 0.86rem !important;
            padding-top: 0 !important;
            padding-bottom: 0 !important;
        }}
        .stButton > button,
        .stFormSubmitButton > button,
        .stDownloadButton > button {{
            min-height: 36px;
            height: 36px;
            padding: 0.2rem 0.7rem;
            border-radius: 8px;
            font-size: 0.86rem;
            font-weight: 600;
            line-height: 1.2;
            white-space: nowrap;
            background-color: {card_bg} !important;
            color: {fg_color} !important;
            border: 1.5px solid {accent_color} !important;
        }}
        .stButton > button p,
        .stButton > button span,
        .stFormSubmitButton > button p,
        .stFormSubmitButton > button span,
        .stDownloadButton > button p,
        .stDownloadButton > button span {{
            color: {fg_color} !important;
        }}
        .stButton > button:hover,
        .stFormSubmitButton > button:hover,
        .stDownloadButton > button:hover {{
            background-color: {btn_hover_bg} !important;
        }}
        .stButton > button[kind="tertiary"] {{
            background-color: transparent !important;
            border: none !important;
            padding: 0.1rem 0.25rem !important;
            min-height: 28px !important;
            height: auto !important;
            color: {accent_color} !important;
            text-decoration: underline;
            font-weight: 600;
        }}
        .stButton > button[kind="tertiary"] p,
        .stButton > button[kind="tertiary"] span {{
            color: {accent_color} !important;
        }}
        .stButton > button[kind="tertiary"]:hover {{
            background-color: transparent !important;
            opacity: 0.8;
        }}
        [data-testid="stSidebar"] .stButton > button {{
            min-height: 34px;
            padding: 0.22rem 0.68rem;
            font-size: 0.85rem;
            border-radius: 8px;
            justify-content: flex-start;
        }}
        [data-testid="stSidebar"] [data-testid="stVerticalBlock"] {{
            gap: 0.38rem;
        }}
        .stButton > button[kind="primary"],
        .stFormSubmitButton > button[kind="primary"] {{
            background-color: {accent_color} !important;
            color: #FFFFFF !important;
        }}
        .stButton > button[kind="primary"] p,
        .stButton > button[kind="primary"] span,
        .stFormSubmitButton > button[kind="primary"] p,
        .stFormSubmitButton > button[kind="primary"] span {{
            color: #FFFFFF !important;
        }}
        {dark_overrides_css}
        {lang_icon_css}
        .stButton > button:focus-visible, input:focus-visible, textarea:focus-visible {{
            outline: 3px solid #D97706 !important;
            outline-offset: 2px !important;
        }}
        .ustaad-card {{
            background: {card_bg};
            border: 1px solid {border_color};
            border-radius: 10px;
            padding: 0.8rem 0.95rem;
            margin-bottom: 0.65rem;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.05);
        }}
        .ustaad-subject-card {{
            min-height: 185px;
            display: flex;
            flex-direction: column;
            justify-content: flex-start;
        }}
        .ustaad-subject-card h4 {{
            margin: 0 0 0.4rem 0;
            min-height: 2.7rem;
            font-size: 1.02rem;
            line-height: 1.3;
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
            background: {badge_bg};
            color: {badge_fg};
            margin-inline-end: 0.4rem;
        }}
        .ustaad-notice {{
            background: {notice_bg};
            color: {notice_fg};
            border-inline-start: 4px solid {notice_border};
            padding: 0.75rem 1rem;
            border-radius: 8px;
            margin: 0.75rem 0;
            font-size: 0.92rem;
        }}
        @media (max-width: 480px) {{
            .block-container {{
                padding: 3.0rem 0.55rem 2rem 0.55rem;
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
