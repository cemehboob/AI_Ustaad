"""Student Progress page: completion, Plotly mastery charts, recent attempts, next lesson."""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from components.feedback import render_empty_state
from components.language import t
from components.navigation import navigate_to, render_shell
from models.schemas import Locale


def render() -> None:
    services, user, locale = render_shell("progress")

    st.title(t("nav_progress", locale))
    progress = services.progress.get_own_progress(user)

    if user.is_guest:
        st.info(
            "بطور مہمان آپ کی پیش رفت مستقل محفوظ نہیں ہوتی۔ تمام نتائج اور چارٹس محفوظ رکھنے کے لیے مفت اکاؤنٹ بنائیں۔"
            if locale == Locale.UR
            else "Guest progress is transient. Sign in or create a free student account to persist attempts and track mastery over time."
        )

    c1, c2, c3 = st.columns(3)
    c1.metric(
        "مکمل مہارت (%)" if locale == Locale.UR else "Completion",
        f"{progress.completion_percent:.1f}%",
    )
    c2.metric(
        "مہارت حاصل شدہ اسباق" if locale == Locale.UR else "Mastered Lessons",
        f"{progress.mastered_lessons}/{progress.total_published_lessons}",
    )
    c3.metric(
        "حالیہ مشقیں" if locale == Locale.UR else "Recorded Attempts",
        str(len(progress.recent_attempts)),
    )

    if progress.mastery_records:
        st.subheader("موضوع وار مہارت" if locale == Locale.UR else "Topic Mastery (Latest 3 Attempts)")
        labels = [m.lesson_id for m in progress.mastery_records]
        scores = [m.average_recent_score for m in progress.mastery_records]
        colors = [
            "#0F766E" if s >= 80 else ("#D97706" if s >= 60 else "#DC2626")
            for s in scores
        ]
        fig = go.Figure(
            data=[
                go.Bar(
                    x=labels,
                    y=scores,
                    marker_color=colors,
                    text=[f"{s:.0f}%" for s in scores],
                    textposition="auto",
                )
            ]
        )
        fig.update_layout(
            yaxis=dict(range=[0, 105], title="Average Score (%)"),
            xaxis=dict(title="Lesson"),
            margin=dict(l=20, r=20, t=20, b=40),
            height=300,
        )
        st.plotly_chart(fig, use_container_width=True)
        st.caption(
            "Heuristic guide: <60% Remediate • 60–79% Reinforce • ≥80% Advance (not a validated grade prediction)."
        )
    else:
        render_empty_state(
            "ابھی تک کوئی مشق محفوظ نہیں" if locale == Locale.UR else "No Saved Attempts Yet",
            "Complete a lesson practice while signed in to see your mastery chart here.",
        )

    if progress.recent_attempts:
        st.subheader("حالیہ مشقیں" if locale == Locale.UR else "Recent Attempts")
        for att in progress.recent_attempts[:10]:
            st.markdown(
                f"- `{att.lesson_id}` (v{att.question_set_version}) — **{att.score_percent:.0f}%** "
                f"({att.earned_points}/{att.total_points}) • {att.created_at.strftime('%Y-%m-%d %H:%M UTC')}"
            )

    if progress.bookmarks:
        st.subheader("بک مارک شدہ اسباق" if locale == Locale.UR else "Bookmarked Lessons")
        for lid in progress.bookmarks:
            if st.button(f"Open {lid}", key=f"prog_bm_{lid}", icon=":material/bookmark:"):
                navigate_to("lesson", lesson_id=lid)

    if progress.next_recommendation:
        rec = progress.next_recommendation
        st.divider()
        st.subheader("اگلا تجویز کردہ سبق" if locale == Locale.UR else "Next Suggested Lesson")
        st.markdown(
            f"**{rec.lesson_title.get(locale)}** — {rec.reason.get(locale)}"
        )
        if st.button(
            t("open_lesson", locale),
            type="primary",
            key="prog_open_next",
            icon=":material/play_arrow:",
            use_container_width=True,
        ):
            navigate_to("lesson", lesson_id=rec.lesson_id)


if __name__ == "__main__":
    render()
