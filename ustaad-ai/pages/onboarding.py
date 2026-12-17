"""Onboarding & 9-Question Original Diagnostic Placement page."""

from __future__ import annotations

import streamlit as st

from components.feedback import render_privacy_banner, render_success_state
from components.language import apply_subject_locale, t
from components.navigation import navigate_to, render_shell
from models.schemas import Locale, QuestionResponseInput, QuestionType


def render() -> None:
    services, user, locale = render_shell("onboarding")

    st.title(t("nav_onboarding", locale))

    mode_info = (
        "آپ بطور مہمان تمام شائع شدہ اسباق اور مشقیں کر سکتے ہیں، لیکن پیش رفت صرف لاگ ان کرنے پر محفوظ ہوتی ہے۔ "
        "ہم آپ کی عمر، گھر کا پتہ یا اسکول کا نام نہیں پوچھتے۔"
        if locale == Locale.UR
        else "You can study and practice all published lessons right away as a guest, though progress is "
        "only saved permanently when signed in. We never require your age, home address, or school."
    )
    st.info(mode_info)

    subjects = services.content.list_subjects(user)
    subject_options = [s["slug"] for s in subjects]
    subject_labels = {s["slug"]: s["title"].get(locale) for s in subjects}

    chosen_subject = st.selectbox(
        "آپ کون سا مضمون پہلے سیکھنا چاہتے ہیں؟"
        if locale == Locale.UR
        else "Which subject would you like to start with?",
        options=subject_options,
        format_func=lambda s: subject_labels.get(s, s),
        key="onboarding_preferred_subject",
    )
    st.session_state["active_subject_slug"] = chosen_subject
    if apply_subject_locale(chosen_subject):
        st.rerun()

    diag_questions = services.content.get_diagnostic_questions(
        user, subject_slug=chosen_subject
    )
    subj_title = subject_labels.get(chosen_subject, chosen_subject)
    st.divider()
    st.subheader(
        f"مختصر تشخیصی جائزہ: {subj_title} ({len(diag_questions)} سوالات)"
        if locale == Locale.UR
        else f"Quick Starting-Level Check: {subj_title} ({len(diag_questions)} Original Questions)"
    )
    st.caption(
        "یہ جائزہ صرف منتخب مضمون کے لیے مناسب ابتدائی سطح (ابتدائی / درمیانی / اعلیٰ بنیادی) تجویز کرتا ہے — یہ کوئی رسمی اسکول گریڈ نہیں ہے۔"
        if locale == Locale.UR
        else "This short check suggests a comfortable starting level for the selected subject (Beginner / Developing / Advancing) — not a formal school grade."
    )

    if not diag_questions:
        st.warning("No diagnostic questions available yet.")
        return

    with st.form(f"diagnostic_form_{chosen_subject}"):
        responses: list[QuestionResponseInput] = []
        for idx, q in enumerate(diag_questions, start=1):
            st.markdown(f"**{idx}. {q.prompt.get(locale)}**")
            if q.question_type == QuestionType.MCQ:
                opt_ids = [o.id for o in q.options]
                opt_map = {o.id: o.text.get(locale) for o in q.options}
                ans = st.radio(
                    f"Question {idx}",
                    options=opt_ids,
                    index=None,
                    format_func=lambda oid, m=opt_map: m[oid],
                    key=f"diag_{q.id}",
                    label_visibility="collapsed",
                )
            elif q.question_type == QuestionType.TRUE_FALSE:
                ans = st.radio(
                    f"Question {idx}",
                    options=[True, False],
                    index=None,
                    format_func=lambda v: (
                        ("درست" if v else "غلط")
                        if locale == Locale.UR
                        else ("True" if v else "False")
                    ),
                    key=f"diag_{q.id}",
                    label_visibility="collapsed",
                )
            else:
                ans = st.text_input(
                    f"Question {idx}",
                    key=f"diag_{q.id}",
                    label_visibility="collapsed",
                    placeholder="اپنا جواب لکھیں" if locale == Locale.UR else "Type your answer",
                )
            responses.append(QuestionResponseInput(question_id=q.id, answer=ans))
            st.markdown("---")

        submitted = st.form_submit_button(
            "تشخیصی نتیجہ دیکھیں" if locale == Locale.UR else "See Suggested Starting Level",
            type="primary",
            icon=":material/fact_check:",
            use_container_width=True,
        )
        if submitted:
            result = services.assessment.evaluate_diagnostic(
                user, responses, subject_slug=chosen_subject
            )
            st.session_state["last_diagnostic"] = result
            render_success_state(
                f"Score: {result.score_percent:.0f}% ({result.earned_points}/{result.total_points})"
            )

    last_diag = st.session_state.get("last_diagnostic")
    if last_diag is not None:
        level_text = t(f"level_{last_diag.suggested_placement.value}", locale)
        st.markdown(
            f"""
            <div class="ustaad-card">
                <h3>{'تجویز کردہ ابتدائی سطح' if locale == Locale.UR else 'Suggested Starting Level'}: {level_text}</h3>
                <p><strong>{'اسکور' if locale == Locale.UR else 'Score'}:</strong> {last_diag.score_percent:.0f}% ({last_diag.earned_points}/{last_diag.total_points})</p>
                <p><em>{last_diag.disclaimer.get(locale)}</em></p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        rec_id = last_diag.recommended_lesson_id
        if rec_id and st.button(
            "تجویز کردہ سبق شروع کریں"
            if locale == Locale.UR
            else "Start Recommended Lesson",
            type="primary",
            key="diag_start_rec",
            icon=":material/play_arrow:",
            use_container_width=True,
        ):
            navigate_to("lesson", lesson_id=rec_id)

    if st.button(
        "تشخیصی جائزہ چھوڑ کر ڈیش بورڈ پر جائیں"
        if locale == Locale.UR
        else "Skip Diagnostic & Go to Dashboard",
        key="onboarding_skip_btn",
        icon=":material/skip_next:",
        use_container_width=True,
    ):
        navigate_to("dashboard")

    render_privacy_banner(locale)


if __name__ == "__main__":
    render()
