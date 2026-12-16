"""Bilingual AI Tutor & Advisory Open-Response Evaluation with honest fallbacks."""

from __future__ import annotations

import streamlit as st

from components.feedback import render_privacy_banner
from components.language import t
from components.navigation import render_shell
from models.schemas import Locale


def render() -> None:
    services, user, locale = render_shell("tutor")

    st.title(t("nav_tutor", locale))
    ai_status = services.ai.get_status(user)

    if ai_status.enabled:
        st.success(
            f"{t('ai_available', locale)} — {ai_status.provider} "
            f"(Remaining today: {ai_status.user_remaining_today})"
        )
    else:
        st.warning(f"{t('ai_unavailable', locale)}\n\n{ai_status.reason}")

    published = services.content.list_lessons(user, include_unpublished=False)
    lesson_options = [l.id for l in published]
    lesson_labels = {l.id: l.title.get(locale) for l in published}
    default_id = st.session_state.get("active_lesson_id")
    default_idx = (
        lesson_options.index(default_id) if default_id in lesson_options else 0
    )

    selected_lesson_id = (
        st.selectbox(
            "سبق کا سیاق و سباق" if locale == Locale.UR else "Lesson Context",
            options=lesson_options,
            index=default_idx,
            format_func=lambda lid: lesson_labels[lid],
            key="tutor_lesson_select",
        )
        if lesson_options
        else None
    )
    lesson = (
        services.content.get_lesson(user, selected_lesson_id)
        if selected_lesson_id
        else None
    )

    tab_tutor, tab_eval = st.tabs(
        [
            "استاد سے سوال پوچھیں" if locale == Locale.UR else "Ask Ustaad (Hints First)",
            "کھلے جواب کا مشاورتی جائزہ"
            if locale == Locale.UR
            else "Advisory Open-Response Check",
        ]
    )

    with tab_tutor:
        st.caption(
            "استاد AI پہلے اشارے اور مرحلہ وار رہنمائی دیتا ہے۔ ذاتی معلومات شیئر نہ کریں۔"
            if locale == Locale.UR
            else "Ustaad AI gives hints and step-by-step guidance before full answers. Never share personal contact details."
        )
        with st.form("tutor_ask_form"):
            question = st.text_area(
                "اپنا سوال لکھیں" if locale == Locale.UR else "What would you like help understanding?",
                max_chars=600,
                key="tutor_question_input",
            )
            ask_btn = st.form_submit_button(
                "مدد حاصل کریں" if locale == Locale.UR else "Ask Ustaad",
                type="primary",
                icon=":material/send:",
                use_container_width=True,
            )
            if ask_btn:
                if not question.strip():
                    st.warning("Please enter a question first.")
                else:
                    with st.spinner("Thinking..."):
                        reply = services.ai.ask_tutor(
                            user, question=question, locale=locale, lesson=lesson
                        )
                    st.session_state["last_tutor_reply"] = reply

        reply = st.session_state.get("last_tutor_reply")
        if reply is not None:
            if reply.safety_flags:
                st.warning(f"Safety notice: {', '.join(reply.safety_flags)}")
            if reply.hints:
                st.markdown(
                    "**پہلے یہ اشارے دیکھیں:**"
                    if locale == Locale.UR
                    else "**Helpful Hints First:**"
                )
                for h in reply.hints:
                    st.markdown(f"- {h}")
            answer_html = reply.answer.replace("\n", "<br>")
            st.markdown(
                f'<div class="ustaad-card">{answer_html}</div>',
                unsafe_allow_html=True,
            )
            st.caption(f"Source: `{reply.provider}` • {reply.disclaimer}")

    with tab_eval:
        st.info(
            "شفافیت کا پیغام: کھلے جواب کا جائزہ صرف AI کا مشاورتی اندازہ ہے، رسمی گریڈ یا امتحانی نمبر نہیں۔"
            if locale == Locale.UR
            else "Transparency notice: Open-response evaluation is an advisory AI estimate, NOT an official grade."
        )
        default_prompt = (
            f"Explain in your own words what you learned from '{lesson.title.get(locale)}' with one everyday example."
            if lesson
            else "Write 2–3 sentences explaining a concept you learned today."
        )
        rubric_text = (
            "1. Accuracy of core idea. 2. Clarity of explanation. 3. Relevant everyday example."
        )
        with st.form("eval_open_form"):
            st.markdown(f"**{'سوال' if locale == Locale.UR else 'Prompt'}:** {default_prompt}")
            learner_answer = st.text_area(
                "اپنا جواب لکھیں" if locale == Locale.UR else "Write your short response",
                max_chars=1200,
                key="eval_answer_input",
            )
            eval_btn = st.form_submit_button(
                "مشاورتی جائزہ حاصل کریں"
                if locale == Locale.UR
                else "Get Advisory AI Feedback",
                type="primary",
                icon=":material/rate_review:",
                use_container_width=True,
            )
            if eval_btn:
                if not learner_answer.strip():
                    st.warning("Please write a response first.")
                else:
                    with st.spinner("Evaluating..."):
                        ev = services.ai.evaluate_open_response(
                            user,
                            rubric=rubric_text,
                            prompt=default_prompt,
                            answer=learner_answer,
                            locale=locale,
                        )
                    st.session_state["last_eval_result"] = ev

        ev = st.session_state.get("last_eval_result")
        if ev is not None:
            if not ev.is_available:
                st.warning(ev.disclaimer)
            else:
                st.markdown(
                    f"**Estimated Level (Advisory):** `{ev.estimated_level}`"
                )
                if ev.strengths:
                    st.markdown("**Strengths:** " + "; ".join(ev.strengths))
                if ev.improvements:
                    st.markdown("**Next Steps:** " + "; ".join(ev.improvements))
                for c in ev.rubric_criteria:
                    st.markdown(f"- **{'✅' if c.met else '📝'} {c.criterion}:** {c.comment}")
                st.caption(ev.disclaimer)

    render_privacy_banner(locale)


if __name__ == "__main__":
    render()
