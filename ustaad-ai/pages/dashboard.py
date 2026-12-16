"""Learner Dashboard: continue learning, subject tiles, recommendation, last result, AI status."""

from __future__ import annotations

import streamlit as st

from components.language import t
from components.navigation import navigate_to, render_shell
from models.schemas import Locale


def render() -> None:
    services, user, locale = render_shell("dashboard")

    greeting = (
        f"خوش آمدید، {user.display_name}!"
        if locale == Locale.UR
        else f"Welcome back, {user.display_name}!"
    )
    st.title(greeting)

    progress = services.progress.get_own_progress(user)
    ai_status = services.ai.get_status(user)

    m1, m2, m3 = st.columns(3)
    m1.metric(
        "مکمل مہارت" if locale == Locale.UR else "Mastered Lessons",
        f"{progress.mastered_lessons}/{progress.total_published_lessons}",
    )
    m2.metric(
        "مشق شدہ اسباق" if locale == Locale.UR else "Attempted Lessons",
        str(progress.attempted_lessons),
    )
    m3.metric(
        "AI حیثیت" if locale == Locale.UR else "AI Helper",
        "Active" if ai_status.enabled else "Offline / Optional",
    )

    if not ai_status.enabled:
        st.caption(ai_status.reason)

    # Recommended next activity
    rec = progress.next_recommendation
    if rec is not None:
        st.markdown(
            f"""
            <div class="ustaad-card">
                <span class="ustaad-badge">{t(f'level_{rec.level_slug}', locale)}</span>
                <span class="ustaad-badge">{rec.action.value.upper()}</span>
                <h3 style="margin-top:0.4rem;">{'اگلا تجویز کردہ سبق' if locale == Locale.UR else 'Recommended Next Lesson'}: {rec.lesson_title.get(locale)}</h3>
                <p>{rec.reason.get(locale)}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button(
            t("open_lesson", locale),
            type="primary",
            key="dash_open_rec",
            icon=":material/play_arrow:",
            use_container_width=True,
        ):
            navigate_to("lesson", lesson_id=rec.lesson_id, subject_slug=rec.subject_slug)

    # Last practice result (authenticated or guest session)
    last_attempt = (
        progress.recent_attempts[0]
        if progress.recent_attempts
        else st.session_state.get("last_attempt_result")
    )
    if last_attempt is not None:
        st.subheader("آخری مشق کا نتیجہ" if locale == Locale.UR else "Last Practice Result")
        st.info(
            f"Lesson `{last_attempt.lesson_id}` — **{last_attempt.score_percent:.0f}%** "
            f"({last_attempt.earned_points}/{last_attempt.total_points})"
        )

    st.divider()
    st.subheader("مضامین" if locale == Locale.UR else "Explore Subjects")
    subjects = services.content.list_subjects(user)
    cols = st.columns(max(1, len(subjects)))
    for idx, subj in enumerate(subjects):
        with cols[idx]:
            st.markdown(
                f"""
                <div class="ustaad-card ustaad-subject-card">
                    <h4>{subj['title'].get(locale)}</h4>
                    <p>{subj['description'].get(locale)}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button(
                t("nav_subjects", locale),
                key=f"dash_subj_{subj['slug']}",
                icon=":material/library_books:",
                use_container_width=True,
            ):
                navigate_to("subjects", subject_slug=subj["slug"])


if __name__ == "__main__":
    render()
