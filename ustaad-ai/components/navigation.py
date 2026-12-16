"""Service container wiring, session state helpers, and bilingual navigation sidebar."""

from __future__ import annotations

import base64
from dataclasses import dataclass
from pathlib import Path

import streamlit as st

from components.language import get_locale, inject_accessible_css, render_language_toggle, t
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


@st.cache_resource
def get_services() -> ServiceContainer:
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


def render_shell(active_page: str) -> tuple[ServiceContainer, UserContext, Locale]:
    """Render shared bilingual RTL CSS, sidebar navigation, role status, and language toggle."""
    services = get_services()
    user = get_current_user()
    locale = get_locale()
    inject_accessible_css(locale, user.accessibility)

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
        render_language_toggle(key_prefix="sidebar_lang")

        if user.is_admin:
            st.success(f"{t('admin_badge', locale)}: {user.display_name}")
        elif user.is_authenticated:
            st.info(f"{t('student_badge', locale)}: {user.display_name}")
        else:
            st.warning(t("guest_badge", locale))

        st.divider()

        nav_items: list[tuple[str, str]] = [
            ("welcome", t("nav_welcome", locale)),
            ("onboarding", t("nav_onboarding", locale)),
            ("dashboard", t("nav_dashboard", locale)),
            ("subjects", t("nav_subjects", locale)),
            ("lesson", t("nav_lesson", locale)),
            ("practice", t("nav_practice", locale)),
            ("tutor", t("nav_tutor", locale)),
            ("progress", t("nav_progress", locale)),
            ("profile", t("nav_profile", locale)),
        ]
        if user.role == Role.ADMIN:
            nav_items.append(("admin", t("nav_admin", locale)))

        for page_key, label in nav_items:
            btn_type = "primary" if page_key == active_page else "secondary"
            if st.button(
                label,
                key=f"nav_btn_{page_key}",
                type=btn_type,
                use_container_width=True,
            ):
                navigate_to(page_key)

        st.divider()
        if user.is_authenticated:
            if st.button(t("sign_out", locale), key="sidebar_signout", use_container_width=True):
                guest = services.auth.sign_out(user)
                set_current_user(guest)
                navigate_to("welcome")
        else:
            if st.button(t("sign_in", locale), key="sidebar_signin", use_container_width=True):
                navigate_to("welcome")

        ai_status = services.ai.get_status(user)
        status_label = t("ai_available", locale) if ai_status.enabled else t("ai_unavailable", locale)
        st.caption(status_label)

    return services, user, locale
