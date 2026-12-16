"""Objective Practice page: keyboard-accessible questions, idempotent submit-once, deterministic score, retry."""

from __future__ import annotations

import uuid

import streamlit as st

from components.feedback import render_empty_state, render_error_state
from components.language import apply_subject_locale, t
from components.navigation import navigate_to, render_shell
from models.schemas import (
    AttemptSubmission,
    Locale,
    QuestionResponseInput,
    QuestionType,
)


def _ensure_attempt_key(lesson_id: str) -> str:
    state_key = f"practice_idem_{lesson_id}"
    if state_key not in st.session_state:
        st.session_state[state_key] = f"att-{lesson_id}-{uuid.uuid4().hex[:12]}"
    return str(st.session_state[state_key])


def render() -> None:
    services, user, locale = render_shell("practice")

    published = services.content.list_lessons(user, include_unpublished=False)
    if not published:
        render_empty_state(t("empty_lessons", locale), "No published lessons found.")
        return

    active_id = st.session_state.get("active_lesson_id") or published[0].id
    lesson = services.content.get_lesson(user, active_id, include_unpublished=False)
    if lesson is None:
        lesson = published[0]
        st.session_state["active_lesson_id"] = lesson.id

    if apply_subject_locale(lesson.subject_slug):
        st.rerun()

    st.title(
        f"{'مشق' if locale == Locale.UR else 'Practice'}: {lesson.title.get(locale)}"
    )
    if user.is_guest:
        st.warning(
            "آپ مہمان موڈ میں ہیں۔ اسکور فوری دکھایا جائے گا لیکن مستقل محفوظ نہیں ہوگا۔"
            if locale == Locale.UR
            else "Guest mode: your deterministic score and explanations are shown immediately, but progress is not saved permanently."
        )

    # Safe public questions ONLY — answer_spec is never sent to this page
    questions = services.content.get_public_questions(user, lesson.id)
    if not questions:
        render_empty_state(
            "No questions yet",
            "This lesson does not have published practice questions yet.",
        )
        return

    idem_key = _ensure_attempt_key(lesson.id)
    submitted_result_key = f"practice_result_{idem_key}"
    existing_result = st.session_state.get(submitted_result_key)

    if existing_result is None:
        with st.form(f"practice_form_{lesson.id}_{idem_key}"):
            responses: list[QuestionResponseInput] = []
            for idx, q in enumerate(questions, start=1):
                st.markdown(f"**{idx}. {q.prompt.get(locale)}** `({q.points} pts)`")
                if q.hint and q.hint.get(locale):
                    with st.expander("اشارہ دیکھیں" if locale == Locale.UR else "Show Hint"):
                        st.info(q.hint.get(locale))

                if q.question_type == QuestionType.MCQ:
                    opt_ids = [o.id for o in q.options]
                    opt_map = {o.id: o.text.get(locale) for o in q.options}
                    ans = st.radio(
                        f"Q{idx}",
                        options=opt_ids,
                        index=None,
                        format_func=lambda oid, m=opt_map: m[oid],
                        key=f"ans_{idem_key}_{q.id}",
                        label_visibility="collapsed",
                    )
                elif q.question_type == QuestionType.TRUE_FALSE:
                    ans = st.radio(
                        f"Q{idx}",
                        options=[True, False],
                        index=None,
                        format_func=lambda v: (
                            ("درست" if v else "غلط")
                            if locale == Locale.UR
                            else ("True" if v else "False")
                        ),
                        key=f"ans_{idem_key}_{q.id}",
                        label_visibility="collapsed",
                    )
                else:
                    ans = st.text_input(
                        f"Q{idx}",
                        key=f"ans_{idem_key}_{q.id}",
                        label_visibility="collapsed",
                        placeholder="اپنا جواب لکھیں" if locale == Locale.UR else "Type your answer",
                    )
                responses.append(QuestionResponseInput(question_id=q.id, answer=ans))
                st.markdown("---")

            submitted = st.form_submit_button(
                t("submit_answers", locale),
                type="primary",
                icon=":material/check_circle:",
                use_container_width=True,
            )
            if submitted:
                try:
                    submission = AttemptSubmission(
                        idempotency_key=idem_key,
                        lesson_id=lesson.id,
                        question_set_version=lesson.version,
                        responses=responses,
                    )
                    result = services.assessment.submit_practice(user, submission)
                    st.session_state[submitted_result_key] = result
                    st.session_state["last_attempt_result"] = result
                    st.rerun()
                except Exception as exc:
                    render_error_state(f"Could not score attempt: {exc}")
    else:
        res = existing_result
        st.success(
            f"**{'نتیجہ' if locale == Locale.UR else 'Deterministic Score'}:** "
            f"{res.score_percent:.0f}% ({res.earned_points}/{res.total_points})"
        )
        if user.is_authenticated:
            st.caption(
                "Saved to your progress history."
                if res.persisted
                else "Scored locally; cloud sync was temporarily unavailable."
            )

        q_by_id = {q.id: q for q in questions}
        for idx, fb in enumerate(res.feedback, start=1):
            q_obj = q_by_id.get(fb.question_id)
            prompt_text = q_obj.prompt.get(locale) if q_obj else fb.question_id
            icon = "✅" if fb.is_correct else "❌"
            st.markdown(
                f"""
                <div class="ustaad-card">
                    <p><strong>{icon} {idx}. {prompt_text}</strong></p>
                    <p>{'آپ کا جواب' if locale == Locale.UR else 'Your answer'}: <code>{fb.submitted_display or '(blank)'}</code> ({fb.earned_points}/{fb.max_points})</p>
                    <p><em>{fb.explanation.get(locale)}</em></p>
                </div>
                """,
                unsafe_allow_html=True,
            )

        c1, c2, c3 = st.columns(3)
        with c1:
            if st.button(
                t("retry_practice", locale),
                type="primary",
                key="practice_retry_btn",
                icon=":material/replay:",
                use_container_width=True,
            ):
                # Generate a fresh idempotency key for a new attempt
                st.session_state[f"practice_idem_{lesson.id}"] = (
                    f"att-{lesson.id}-{uuid.uuid4().hex[:12]}"
                )
                st.rerun()
        with c2:
            if st.button(
                t("nav_lesson", locale),
                key="practice_back_lesson",
                icon=":material/menu_book:",
                use_container_width=True,
            ):
                navigate_to("lesson", lesson_id=lesson.id)
        with c3:
            if st.button(
                t("nav_progress", locale),
                key="practice_go_progress",
                icon=":material/monitoring:",
                use_container_width=True,
            ):
                navigate_to("progress")


if __name__ == "__main__":
    render()
