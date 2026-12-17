"""Bilingual AI Tutor & Advisory Open-Response Evaluation with voice input & Urdu phonetic keyboard."""

from __future__ import annotations

import hashlib

import streamlit as st

from components.feedback import render_privacy_banner
from components.language import t
from components.navigation import render_shell
from models.schemas import Locale
from services.speech_to_text import transcribe_audio_question
from services.urdu_phonetic import URDU_PHONETIC_ROWS, phonetic_to_urdu


def _append_urdu_char(target_key: str, char: str) -> None:
    st.session_state[target_key] = st.session_state.get(target_key, "") + char


def _backspace_urdu_char(target_key: str) -> None:
    current = st.session_state.get(target_key, "")
    st.session_state[target_key] = current[:-1]


def _clear_text(target_key: str) -> None:
    st.session_state[target_key] = ""


def _convert_phonetic_key(target_key: str) -> None:
    current = st.session_state.get(target_key, "")
    st.session_state[target_key] = phonetic_to_urdu(current)


def _render_urdu_phonetic_keyboard(target_key: str, key_prefix: str) -> None:
    """Render an interactive Pakistani Phonetic Urdu keypad + instant phonetic converter."""
    c_conv, c_auto = st.columns([1.4, 2.2], vertical_alignment="center")
    with c_conv:
        st.button(
            "فونیٹک → اردو تبدیل کریں",
            key=f"{key_prefix}_convert_btn",
            icon=":material/translate:",
            on_click=_convert_phonetic_key,
            args=(target_key,),
            use_container_width=True,
        )
    with c_auto:
        st.checkbox(
            "سوال بھیجنے پر رومن/فونیٹک خودکار اردو میں تبدیل کریں",
            value=True,
            key=f"{key_prefix}_auto_phonetic",
        )

    with st.expander("⌨️ آن اسکرین اردو فونیٹک کی بورڈ (Urdu Phonetic Keyboard)", expanded=False):
        st.caption(
            "کلید پر کلک کریں یا اوپر باکس میں فونیٹک انگریزی (مثلاً a=ا، k=ک، sh=ش، ch=چ، kh=خ) لکھ کر 'فونیٹک → اردو' دبائیں۔"
        )
        for r_idx, row in enumerate(URDU_PHONETIC_ROWS):
            cols = st.columns(len(row))
            for c_idx, (ur_char, latin_hint) in enumerate(row):
                cols[c_idx].button(
                    f"{ur_char}",
                    key=f"{key_prefix}_kb_{r_idx}_{c_idx}",
                    help=f"Phonetic key: {latin_hint}",
                    on_click=_append_urdu_char,
                    args=(target_key, ur_char),
                    use_container_width=True,
                )
        ctrl1, ctrl2, ctrl3 = st.columns([2, 1, 1])
        ctrl1.button(
            "اسپیس (Space)",
            key=f"{key_prefix}_kb_space",
            on_click=_append_urdu_char,
            args=(target_key, " "),
            use_container_width=True,
        )
        ctrl2.button(
            "⌫ مٹائیں",
            key=f"{key_prefix}_kb_bs",
            on_click=_backspace_urdu_char,
            args=(target_key,),
            use_container_width=True,
        )
        ctrl3.button(
            "صاف کریں",
            key=f"{key_prefix}_kb_clear",
            on_click=_clear_text,
            args=(target_key,),
            use_container_width=True,
        )


def render() -> None:
    services, user, locale = render_shell("tutor")
    is_ur = locale == Locale.UR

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
            "سبق کا سیاق و سباق" if is_ur else "Lesson Context",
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
            "استاد سے سوال پوچھیں" if is_ur else "Ask Ustaad (Hints First)",
            "کھلے جواب کا مشاورتی جائزہ"
            if is_ur
            else "Advisory Open-Response Check",
        ]
    )

    with tab_tutor:
        st.caption(
            "استاد AI پہلے اشارے اور مرحلہ وار رہنمائی دیتا ہے۔ بول کر یا اردو فونیٹک کی بورڈ سے سوال پوچھیں — ذاتی معلومات شیئر نہ کریں۔"
            if is_ur
            else "Ustaad AI gives hints and step-by-step guidance before full answers. Speak or type your question — never share personal contact details."
        )

        # --- Voice Question Input (Microphone) ---
        audio_input_fn = getattr(st, "audio_input", None)
        if callable(audio_input_fn):
            spoken_audio = audio_input_fn(
                "🎙️ بول کر سوال پوچھیں (مائیکروفون)"
                if is_ur
                else "🎙️ Ask by Speaking (Microphone)",
                key="tutor_voice_recorder",
            )
            if spoken_audio is not None:
                audio_bytes = spoken_audio.getvalue()
                audio_hash = hashlib.sha256(audio_bytes).hexdigest()
                if st.session_state.get("_last_tutor_audio_hash") != audio_hash:
                    st.session_state["_last_tutor_audio_hash"] = audio_hash
                    with st.spinner(
                        "آواز کو تحریر میں تبدیل کیا جا رہا ہے..."
                        if is_ur
                        else "Transcribing your voice question..."
                    ):
                        tr = transcribe_audio_question(
                            audio_bytes,
                            filename=getattr(spoken_audio, "name", "question.wav"),
                            locale=locale,
                            config=services.config,
                        )
                    if tr.text:
                        st.session_state["tutor_question_input"] = tr.text
                        st.success(
                            f"{'آواز سے سوال درج ہو گیا' if is_ur else 'Voice transcribed'} ({tr.provider}): {tr.text}"
                        )
                    elif tr.error:
                        st.warning(tr.error)

        with st.container(border=True):
            if "tutor_question_input" not in st.session_state:
                st.session_state["tutor_question_input"] = ""

            question = st.text_area(
                "اپنا سوال لکھیں (اردو یا فونیٹک میں)"
                if is_ur
                else "What would you like help understanding?",
                max_chars=600,
                key="tutor_question_input",
                placeholder=(
                    "یہاں اردو یا فونیٹک میں لکھیں (مثلاً: pauday khurak kaise banatay hain؟)"
                    if is_ur
                    else "Type or speak your question here..."
                ),
            )

            if is_ur:
                _render_urdu_phonetic_keyboard("tutor_question_input", "tutor_ur")

            ask_btn = st.button(
                "مدد حاصل کریں" if is_ur else "Ask Ustaad",
                key="tutor_ask_submit_btn",
                type="primary",
                icon=":material/send:",
                use_container_width=True,
            )
            if ask_btn:
                final_question = question.strip()
                if is_ur and st.session_state.get("tutor_ur_auto_phonetic", True):
                    final_question = phonetic_to_urdu(final_question)
                if not final_question:
                    st.warning(
                        "براہ کرم پہلے اپنا سوال لکھیں یا بول کر درج کریں۔"
                        if is_ur
                        else "Please enter or speak a question first."
                    )
                else:
                    with st.spinner("سوچ رہا ہے..." if is_ur else "Thinking..."):
                        reply = services.ai.ask_tutor(
                            user, question=final_question, locale=locale, lesson=lesson
                        )
                    st.session_state["last_tutor_reply"] = reply

        reply = st.session_state.get("last_tutor_reply")
        if reply is not None:
            if reply.safety_flags:
                st.warning(f"Safety notice: {', '.join(reply.safety_flags)}")
            if reply.hints:
                st.markdown(
                    "**پہلے یہ اشارے دیکھیں:**"
                    if is_ur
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
            if is_ur
            else "Transparency notice: Open-response evaluation is an advisory AI estimate, NOT an official grade."
        )
        default_prompt = (
            (
                f"اپنے الفاظ میں بیان کریں کہ آپ نے '{lesson.title.get(locale)}' سے کیا سیکھا اور روزمرہ زندگی کی ایک مثال دیں۔"
                if is_ur
                else f"Explain in your own words what you learned from '{lesson.title.get(locale)}' with one everyday example."
            )
            if lesson
            else (
                "آج سیکھے گئے کسی تصور کے بارے میں 2 سے 3 جملے لکھیں۔"
                if is_ur
                else "Write 2–3 sentences explaining a concept you learned today."
            )
        )
        rubric_text = (
            "1. Accuracy of core idea. 2. Clarity of explanation. 3. Relevant everyday example."
        )
        with st.container(border=True):
            st.markdown(f"**{'سوال' if is_ur else 'Prompt'}:** {default_prompt}")
            if "eval_answer_input" not in st.session_state:
                st.session_state["eval_answer_input"] = ""
            learner_answer = st.text_area(
                "اپنا جواب لکھیں" if is_ur else "Write your short response",
                max_chars=1200,
                key="eval_answer_input",
            )
            if is_ur:
                _render_urdu_phonetic_keyboard("eval_answer_input", "eval_ur")

            eval_btn = st.button(
                "مشاورتی جائزہ حاصل کریں"
                if is_ur
                else "Get Advisory AI Feedback",
                key="eval_open_submit_btn",
                type="primary",
                icon=":material/rate_review:",
                use_container_width=True,
            )
            if eval_btn:
                final_answer = learner_answer.strip()
                if is_ur and st.session_state.get("eval_ur_auto_phonetic", True):
                    final_answer = phonetic_to_urdu(final_answer)
                if not final_answer:
                    st.warning(
                        "براہ کرم پہلے اپنا جواب لکھیں۔"
                        if is_ur
                        else "Please write a response first."
                    )
                else:
                    with st.spinner("جائزہ لیا جا رہا ہے..." if is_ur else "Evaluating..."):
                        ev = services.ai.evaluate_open_response(
                            user,
                            rubric=rubric_text,
                            prompt=default_prompt,
                            answer=final_answer,
                            locale=locale,
                        )
                    st.session_state["last_eval_result"] = ev

        ev = st.session_state.get("last_eval_result")
        if ev is not None:
            if not ev.is_available:
                st.warning(ev.disclaimer)
            else:
                st.markdown(
                    f"**{'اندازاً سطح (مشاورتی)' if is_ur else 'Estimated Level (Advisory)'}:** `{ev.estimated_level}`"
                )
                if ev.strengths:
                    st.markdown(
                        f"**{'خوبیاں' if is_ur else 'Strengths'}:** "
                        + "; ".join(ev.strengths)
                    )
                if ev.improvements:
                    st.markdown(
                        f"**{'بہتری کے اگلے قدم' if is_ur else 'Next Steps'}:** "
                        + "; ".join(ev.improvements)
                    )
                for c in ev.rubric_criteria:
                    st.markdown(f"- **{'✅' if c.met else '📝'} {c.criterion}:** {c.comment}")
                st.caption(ev.disclaimer)

    render_privacy_banner(locale)


if __name__ == "__main__":
    render()
