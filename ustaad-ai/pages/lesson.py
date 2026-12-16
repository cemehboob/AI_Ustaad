"""Bilingual Lesson Viewer: objective, explanation, worked example, audio cue, Ask Ustaad, Practice CTA."""

from __future__ import annotations

import streamlit as st

from components.feedback import render_empty_state, render_success_state
from components.language import apply_subject_locale, t
from components.math_solver_ui import render_math_solver_section
from components.navigation import navigate_to, render_shell
from components.simulation_studio import render_simulation_studio
from components.visual_demonstrations import render_lesson_visual_demo
from models.schemas import Locale


def render() -> None:
    services, user, locale = render_shell("lesson")

    published = services.content.list_lessons(user, include_unpublished=False)
    if not published:
        render_empty_state(t("empty_lessons", locale), "Ask an administrator to publish lessons.")
        return

    active_id = st.session_state.get("active_lesson_id") or published[0].id
    lesson = services.content.get_lesson(user, active_id, include_unpublished=False)
    if lesson is None:
        lesson = published[0]
        st.session_state["active_lesson_id"] = lesson.id

    if apply_subject_locale(lesson.subject_slug):
        st.rerun()

    # Clickable breadcrumb hyperlink to return directly to this Subject & Level
    level_text = t(f"level_{lesson.level_slug}", locale)
    breadcrumb_label = f"{lesson.subject_slug.replace('_', ' ').upper()} • {level_text} • v{lesson.version}"
    if st.button(
        breadcrumb_label,
        key=f"lesson_breadcrumb_{lesson.id}",
        type="tertiary",
        icon=":material/arrow_back:",
        help="Return to Subjects & Lessons filtered to this subject and level",
    ):
        st.session_state["active_level_slug"] = lesson.level_slug
        navigate_to("subjects", subject_slug=lesson.subject_slug)
    st.title(lesson.title.get(locale))

    # Bookmark button for signed-in students
    if user.is_authenticated:
        progress = services.progress.get_own_progress(user)
        is_bm = lesson.id in progress.bookmarks
        bm_label = (
            ("بک مارک ہٹائیں" if is_bm else "بک مارک محفوظ کریں")
            if locale == Locale.UR
            else ("Remove Bookmark" if is_bm else "Bookmark Lesson")
        )
        bm_icon = ":material/bookmark_remove:" if is_bm else ":material/bookmark_add:"
        if st.button(bm_label, key=f"bm_toggle_{lesson.id}", icon=bm_icon):
            added = services.progress.toggle_bookmark(user, lesson.id)
            render_success_state("Bookmark saved." if added else "Bookmark removed.")
            st.rerun()

    st.markdown(
        f"""
        <div class="ustaad-card">
            <h4>{'سیکھنے کا مقصد' if locale == Locale.UR else 'Learning Objective'}</h4>
            <p>{lesson.objective.get(locale)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.subheader("وضاحت" if locale == Locale.UR else "Explanation")
    for paragraph in lesson.explanation:
        st.markdown(paragraph.get(locale))

    st.subheader("حل شدہ مثال" if locale == Locale.UR else "Worked Example")
    we = lesson.worked_example
    steps_html = "".join(f"<li>{step.get(locale)}</li>" for step in we.steps)
    st.markdown(
        f"""
        <div class="ustaad-card">
            <p><strong>{'مسئلہ' if locale == Locale.UR else 'Problem'}:</strong> {we.problem.get(locale)}</p>
            <ol>{steps_html}</ol>
            <p><strong>{'حل' if locale == Locale.UR else 'Solution'}:</strong> {we.solution.get(locale)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if lesson.key_takeaways:
        st.subheader("اہم نکات" if locale == Locale.UR else "Key Takeaways")
        for item in lesson.key_takeaways:
            st.markdown(f"- {item.get(locale)}")

    if lesson.audio_note and lesson.audio_note.get(locale):
        st.info(
            f"**{'پڑھنے کی مشق (آواز کے ساتھ)' if locale == Locale.UR else 'Read-Aloud Practice Cue'}:** "
            f"{lesson.audio_note.get(locale)}"
        )

    st.divider()
    c1, c2 = st.columns(2)
    with c1:
        if st.button(
            t("start_practice", locale),
            type="primary",
            key="lesson_start_practice",
            icon=":material/quiz:",
            use_container_width=True,
        ):
            navigate_to("practice", lesson_id=lesson.id)
    with c2:
        if st.button(
            t("ask_ustaad", locale),
            key="lesson_ask_ustaad",
            icon=":material/smart_toy:",
            use_container_width=True,
        ):
            navigate_to("tutor", lesson_id=lesson.id)

    st.divider()
    render_lesson_visual_demo(lesson, locale)
    render_simulation_studio(lesson, locale)

    if lesson.subject_slug == "math":
        st.divider()
        render_math_solver_section(locale, key_prefix=f"lesson_math_solver_{lesson.id}")


if __name__ == "__main__":
    render()
