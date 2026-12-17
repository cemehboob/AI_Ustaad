"""Service container wiring, session state helpers, and bilingual navigation sidebar."""

from __future__ import annotations

import base64
from dataclasses import dataclass
from pathlib import Path

import streamlit as st

from components.feedback import render_error_state, render_success_state
from components.language import (
    get_locale,
    get_theme,
    inject_accessible_css,
    render_language_toggle,
    render_theme_selector,
    t,
)
from models.permissions import Role
from models.schemas import Locale, UserContext
from repositories.attempts import AttemptsRepository
from repositories.lessons import LessonRepository
from repositories.profiles import ProfileRepository
from repositories.supabase_client import AppConfig, load_config
from services.ai_service import AIService
from services.analytics import AnalyticsService
from services.assessment import AssessmentService
from services.auth import AuthService
from services.content import ContentService
from services.learning_path import LearningPathService
from services.progress import ProgressService
from services.safety import SafetyService
from services.topic_generator import TopicGeneratorService


@dataclass
class ServiceContainer:
    config: AppConfig
    lesson_repo: LessonRepository
    attempts_repo: AttemptsRepository
    profile_repo: ProfileRepository
    auth: AuthService
    content: ContentService
    learning_path: LearningPathService
    assessment: AssessmentService
    progress: ProgressService
    ai: AIService
    safety: SafetyService
    analytics: AnalyticsService
    topic_generator: TopicGeneratorService


@st.cache_resource
def get_services(_cache_version: int = 3) -> ServiceContainer:
    """Create shared stateless/repository services.

    NOTE: This NEVER caches any authenticated Supabase client or user JWT.
    Every user-scoped DB call instantiates a fresh per-user client from the
    caller's UserContext access token.
    """
    config = load_config()
    lesson_repo = LessonRepository()
    attempts_repo = AttemptsRepository()
    profile_repo = ProfileRepository()
    auth = AuthService(profile_repo=profile_repo, config=config)
    content = ContentService(lesson_repo=lesson_repo)
    learning_path = LearningPathService(
        lesson_repo=lesson_repo, attempts_repo=attempts_repo
    )
    assessment = AssessmentService(
        lesson_repo=lesson_repo,
        attempts_repo=attempts_repo,
        learning_path_service=learning_path,
    )
    progress = ProgressService(
        lesson_repo=lesson_repo,
        attempts_repo=attempts_repo,
        learning_path_service=learning_path,
    )
    ai = AIService(attempts_repo=attempts_repo, config=config)
    safety = SafetyService(attempts_repo=attempts_repo)
    analytics = AnalyticsService(lesson_repo=lesson_repo, attempts_repo=attempts_repo)
    topic_generator = TopicGeneratorService(lesson_repo=lesson_repo)
    return ServiceContainer(
        config=config,
        lesson_repo=lesson_repo,
        attempts_repo=attempts_repo,
        profile_repo=profile_repo,
        auth=auth,
        content=content,
        learning_path=learning_path,
        assessment=assessment,
        progress=progress,
        ai=ai,
        safety=safety,
        analytics=analytics,
        topic_generator=topic_generator,
    )


def get_current_user() -> UserContext:
    services = get_services()
    locale = get_locale()
    if "user" not in st.session_state or st.session_state["user"] is None:
        st.session_state["user"] = services.auth.guest_context(locale=locale)
    user: UserContext = st.session_state["user"]
    user.locale = locale
    return user


def set_current_user(user: UserContext) -> None:
    st.session_state["user"] = user
    st.session_state["locale"] = user.locale.value


def navigate_to(page_key: str, *, lesson_id: str | None = None, subject_slug: str | None = None) -> None:
    if lesson_id is not None:
        st.session_state["active_lesson_id"] = lesson_id
    if subject_slug is not None:
        st.session_state["active_subject_slug"] = subject_slug
    st.session_state["current_page"] = page_key
    page_map = st.session_state.get("_page_objects", {})
    if page_key in page_map:
        st.switch_page(page_map[page_key])
    else:
        st.rerun()


LOGO_PATH = Path(__file__).resolve().parent.parent / "assets" / "ustaad_logo.png"


@st.cache_data
def get_logo_data_uri() -> str | None:
    if not LOGO_PATH.exists():
        return None
    b64 = base64.b64encode(LOGO_PATH.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{b64}"


@st.dialog("Sign In / Create Free Account")
def open_auth_dialog(locale: Locale, notice: str | None = None) -> None:
    """Native Streamlit modal popup for Sign In, Sign Up, and Password Reset."""
    services = get_services()
    if notice:
        st.info(notice)
    if not services.auth.is_live_supabase:
        st.info(
            "Local demo auth mode active (Supabase secrets not configured). "
            "Add SUPABASE_URL and SUPABASE_ANON_KEY in .streamlit/secrets.toml for cloud persistence."
        )

    tab_in, tab_up, tab_reset = st.tabs(
        [
            t("sign_in", locale),
            t("sign_up", locale),
            "پاس ورڈ ری سیٹ" if locale == Locale.UR else "Reset Password",
        ]
    )

    with tab_in:
        with st.form("modal_signin_form"):
            email = st.text_input("Email / ای میل", key="modal_signin_email")
            password = st.text_input(
                "Password / پاس ورڈ", type="password", key="modal_signin_pw"
            )
            submitted = st.form_submit_button(
                t("sign_in", locale),
                type="primary",
                icon=":material/login:",
                use_container_width=True,
            )
            if submitted:
                res = services.auth.sign_in(email, password)
                if res.ok and res.user:
                    set_current_user(res.user)
                    st.session_state.pop("_auth_gate_redirect", None)
                    st.session_state["_post_login_go_welcome"] = True
                    st.rerun()
                else:
                    render_error_state(res.message)

    with tab_up:
        st.caption(
            "آپ کی عمر، گھر کا پتہ یا اسکول کا نام درکار نہیں ہے۔ تمام نئے اکاؤنٹس بطور طالب علم بنتے ہیں۔"
            if locale == Locale.UR
            else "No age, home address, or school name required. All new accounts start with the student role."
        )
        with st.form("modal_signup_form"):
            display_name = st.text_input(
                "Display Name / نام (عرفی نام بھی کافی ہے)", key="modal_signup_name"
            )
            email = st.text_input("Email / ای میل", key="modal_signup_email")
            password = st.text_input(
                "Password (min 8 chars) / پاس ورڈ (کم از کم 8 حروف)",
                type="password",
                key="modal_signup_pw",
            )
            submitted = st.form_submit_button(
                t("sign_up", locale),
                type="primary",
                icon=":material/person_add:",
                use_container_width=True,
            )
            if submitted:
                res = services.auth.sign_up(email, password, display_name, locale)
                if res.ok:
                    if res.user:
                        set_current_user(res.user)
                        st.session_state.pop("_auth_gate_redirect", None)
                        st.session_state["_post_login_go_welcome"] = True
                        st.rerun()
                    else:
                        render_success_state(res.message)
                else:
                    render_error_state(res.message)

    with tab_reset:
        with st.form("modal_reset_form"):
            reset_email = st.text_input("Email / ای میل", key="modal_reset_email")
            submitted = st.form_submit_button(
                "ری سیٹ لنک بھیجیں" if locale == Locale.UR else "Send Reset Link",
                icon=":material/lock_reset:",
                use_container_width=True,
            )
            if submitted:
                res = services.auth.request_password_reset(reset_email)
                if res.ok:
                    render_success_state(res.message)
                else:
                    render_error_state(res.message)


def render_shell(active_page: str) -> tuple[ServiceContainer, UserContext, Locale]:
    """Render shared bilingual RTL CSS, single top header bar (Language + Theme + Sign In), and sidebar."""
    if st.session_state.pop("_post_login_go_welcome", False) and active_page != "welcome":
        navigate_to("welcome")

    services = get_services()
    user = get_current_user()
    locale = get_locale()
    inject_accessible_css(locale, user.accessibility, theme_key=get_theme())

    # Compact top-right utility bar: tight widths matching text, minimal gap
    top_spacer, top_lang, top_theme, top_auth = st.columns(
        [3.6, 1.0, 1.4, 1.05], gap="small", vertical_alignment="center"
    )
    with top_spacer:
        st.empty()
    with top_lang:
        locale = render_language_toggle(key_prefix="topbar_lang")
    with top_theme:
        render_theme_selector(locale, key_prefix="topbar_theme")
    with top_auth:
        if user.is_authenticated:
            if st.button(
                t("sign_out", locale),
                key="topbar_signout",
                icon=":material/logout:",
                use_container_width=True,
            ):
                guest = services.auth.sign_out(user)
                set_current_user(guest)
                navigate_to("welcome")
        else:
            if st.button(
                t("sign_in", locale),
                key="topbar_signin",
                type="primary",
                icon=":material/login:",
                use_container_width=True,
            ):
                open_auth_dialog(locale)

    with st.sidebar:
        logo_uri = get_logo_data_uri()
        if logo_uri:
            st.markdown(
                f'<div style="display:flex;align-items:center;gap:10px;margin-bottom:0.5rem;">'
                f'<img src="{logo_uri}" alt="Ustaad AI logo" width="44" height="44" '
                f'style="border-radius:50%;object-fit:cover;flex-shrink:0;" />'
                f'<span style="font-size:1.35rem;font-weight:800;line-height:1.1;">{t("app_name", locale)}</span>'
                f"</div>",
                unsafe_allow_html=True,
            )
        else:
            st.markdown(f"### {t('app_name', locale)}")

        if user.is_admin:
            st.success(f"{t('admin_badge', locale)}: {user.display_name}")
        elif user.is_authenticated:
            st.info(f"{t('student_badge', locale)}: {user.display_name}")
        else:
            st.warning(t("guest_badge", locale))

        st.divider()

        nav_items: list[tuple[str, str, str]] = [
            ("welcome", t("nav_welcome", locale), ":material/home:"),
            ("onboarding", t("nav_onboarding", locale), ":material/rocket_launch:"),
            ("dashboard", t("nav_dashboard", locale), ":material/dashboard:"),
            ("subjects", t("nav_subjects", locale), ":material/library_books:"),
            ("lesson", t("nav_lesson", locale), ":material/menu_book:"),
            ("practice", t("nav_practice", locale), ":material/quiz:"),
            ("tutor", t("nav_tutor", locale), ":material/smart_toy:"),
            ("progress", t("nav_progress", locale), ":material/monitoring:"),
            ("profile", t("nav_profile", locale), ":material/shield_person:"),
        ]
        if user.role == Role.ADMIN:
            nav_items.append(
                ("admin", t("nav_admin", locale), ":material/admin_panel_settings:")
            )

        for page_key, label, icon_name in nav_items:
            btn_type = "primary" if page_key == active_page else "secondary"
            if st.button(
                label,
                key=f"nav_btn_{page_key}",
                type=btn_type,
                icon=icon_name,
                use_container_width=True,
            ):
                if user.is_guest and page_key != "welcome":
                    prompt_msg = (
                        "اس فیچر کو استعمال کرنے کے لیے براہِ کرم لاگ ان کریں یا مفت طالب علم اکاؤنٹ بنائیں۔"
                        if locale == Locale.UR
                        else "Please sign in or create a free student account to access this feature."
                    )
                    open_auth_dialog(locale, notice=prompt_msg)
                else:
                    navigate_to(page_key)

        st.divider()
        ai_status = services.ai.get_status(user)
        status_label = t("ai_available", locale) if ai_status.enabled else t("ai_unavailable", locale)
        st.caption(status_label)

    # Hard authentication gate: block direct URL calls or browser-refresh access to any
    # protected page when not signed in (only 'welcome' is publicly viewable).
    if active_page != "welcome" and user.is_guest:
        page_map = st.session_state.get("_page_objects", {})
        if "welcome" in page_map:
            st.session_state["_auth_gate_redirect"] = True
            st.switch_page(page_map["welcome"])
        gate_msg = (
            "اس صفحے تک رسائی کے لیے لاگ ان ضروری ہے۔ براہِ کرم اپنا اکاؤنٹ لاگ ان کریں۔"
            if locale == Locale.UR
            else "Sign in required: direct access or refresh on this page is restricted until you log in."
        )
        st.warning(gate_msg)
        if st.button(
            t("sign_in", locale),
            key=f"auth_gate_signin_{active_page}",
            type="primary",
            icon=":material/login:",
        ):
            open_auth_dialog(locale, notice=gate_msg)
        st.stop()

    if (
        active_page == "welcome"
        and user.is_guest
        and st.session_state.pop("_auth_gate_redirect", False)
    ):
        redirect_msg = (
            "جاری رکھنے کے لیے براہِ کرم لاگ ان کریں یا مفت طالب علم اکاؤنٹ بنائیں۔"
            if locale == Locale.UR
            else "Please sign in to access learning pages."
        )
        open_auth_dialog(locale, notice=redirect_msg)

    return services, user, locale
