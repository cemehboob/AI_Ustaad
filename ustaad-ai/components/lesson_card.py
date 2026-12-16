"""Accessible bilingual lesson card component."""

from __future__ import annotations

import html

import streamlit as st

from components.language import t
from models.schemas import Lesson, Locale, MasteryRecord


def render_lesson_card(
    lesson: Lesson,
    locale: Locale,
    *,
    mastery: MasteryRecord | None = None,
    key_prefix: str = "card",
) -> bool:
    """Render a lesson summary card and return True if the learner clicks Open Lesson."""
    level_label = t(f"level_{lesson.level_slug}", locale)
    title_safe = html.escape(lesson.title.get(locale))
    summary_safe = html.escape(lesson.summary.get(locale))
    minutes_text = (
        f"{lesson.estimated_minutes} منٹ"
        if locale == Locale.UR
        else f"{lesson.estimated_minutes} min"
    )
    mastery_html = ""
    if mastery is not None:
        mastery_html = f'<span class="ustaad-badge">{mastery.average_recent_score:.0f}% • {mastery.action.value}</span>'

    badges_html = (
        f'<span class="ustaad-badge">{html.escape(level_label)}</span>'
        f'<span class="ustaad-badge">{html.escape(minutes_text)}</span>'
        f"{mastery_html}"
    )
    card_html = (
        f'<div class="ustaad-card">'
        f"<div>{badges_html}</div>"
        f'<h4 style="margin: 0.45rem 0 0.3rem 0;">{title_safe}</h4>'
        f'<p style="margin: 0; opacity: 0.9;">{summary_safe}</p>'
        f"</div>"
    )
    st.markdown(card_html, unsafe_allow_html=True)
    return st.button(
        t("open_lesson", locale),
        key=f"{key_prefix}_open_{lesson.id}",
        icon=":material/menu_book:",
        use_container_width=True,
    )
