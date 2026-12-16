"""Subject / Topic / Level Library: browse published units independent of age."""

from __future__ import annotations

import streamlit as st

from components.feedback import render_empty_state
from components.language import apply_subject_locale, t
from components.lesson_card import render_lesson_card
from components.math_solver_ui import render_math_solver_section
from components.navigation import navigate_to, render_shell
from models.schemas import Locale


def render() -> None:
    services, user, locale = render_shell("subjects")

    st.title(t("nav_subjects", locale))
    st.caption(
        "عمر کے بجائے سیکھنے کی سطح (ابتدائی، درمیانی، اعلیٰ بنیادی) کے مطابق اسباق منتخب کریں۔"
        if locale == Locale.UR
        else "Browse published lessons by knowledge level (Beginner, Developing, Advancing) — independent of age."
    )

    subjects = services.content.list_subjects(user)
    subject_slugs = ["all"] + [s["slug"] for s in subjects]
    subject_labels = {"all": "تمام مضامین" if locale == Locale.UR else "All Subjects"}
    for s in subjects:
        subject_labels[s["slug"]] = s["title"].get(locale)

    default_subj = st.session_state.get("active_subject_slug", "all")
    if default_subj not in subject_slugs:
        default_subj = "all"

    c1, c2 = st.columns(2)
    with c1:
        selected_subject = st.selectbox(
            "مضمون" if locale == Locale.UR else "Subject",
            options=subject_slugs,
            index=subject_slugs.index(default_subj),
            format_func=lambda s: subject_labels[s],
            key="subjects_filter_subject",
        )
    if apply_subject_locale(selected_subject):
        st.rerun()
    with c2:
        levels = ["all", "beginner", "developing", "advancing"]
        level_labels = {
            "all": "تمام سطحیں" if locale == Locale.UR else "All Levels",
            "beginner": t("level_beginner", locale),
            "developing": t("level_developing", locale),
            "advancing": t("level_advancing", locale),
        }
        default_lvl = st.session_state.get("active_level_slug", "all")
        if default_lvl not in levels:
            default_lvl = "all"
        selected_level = st.selectbox(
            "سطح" if locale == Locale.UR else "Level",
            options=levels,
            index=levels.index(default_lvl),
            format_func=lambda lv: level_labels[lv],
            key="subjects_filter_level",
        )
        st.session_state["active_level_slug"] = selected_level

    lessons = services.content.list_lessons(
        user,
        subject_slug=None if selected_subject == "all" else selected_subject,
        level_slug=None if selected_level == "all" else selected_level,
        include_unpublished=False,
    )

    if selected_subject != "all":
        sel_obj = next((s for s in subjects if s["slug"] == selected_subject), None)
        if sel_obj is not None:
            st.markdown(
                f'<div class="ustaad-card">'
                f'<h4 style="margin:0 0 0.35rem 0;">{sel_obj["title"].get(locale)}</h4>'
                f'<p style="margin:0;">{sel_obj["description"].get(locale)}</p>'
                f"</div>",
                unsafe_allow_html=True,
            )

    if not lessons:
        render_empty_state(
            t("empty_lessons", locale),
            "Try selecting 'All Subjects' or 'All Levels'.",
        )
        return

    progress = services.progress.get_own_progress(user)
    mastery_by_lesson = {m.lesson_id: m for m in progress.mastery_records}

    for lesson in lessons:
        if render_lesson_card(
            lesson,
            locale,
            mastery=mastery_by_lesson.get(lesson.id),
            key_prefix="lib",
        ):
            navigate_to("lesson", lesson_id=lesson.id, subject_slug=lesson.subject_slug)

    if selected_subject == "math":
        st.divider()
        render_math_solver_section(locale, key_prefix="subj_math_solver")


if __name__ == "__main__":
    render()
