"""Public Welcome page: mission, language toggle, Start Learning, Sign In/Up/Reset, subject previews."""

from __future__ import annotations

import streamlit as st

from components.feedback import render_error_state, render_privacy_banner, render_success_state
from components.language import render_language_toggle, t
from components.navigation import get_logo_data_uri, navigate_to, render_shell, set_current_user
from models.schemas import Locale


def render() -> None:
    services, user, locale = render_shell("welcome")

    logo_uri = get_logo_data_uri()
    if logo_uri:
        c_logo, c_title = st.columns([1, 6], vertical_alignment="center")
        with c_logo:
            st.markdown(
                f'<img src="{logo_uri}" alt="Ustaad AI logo" width="76" height="76" '
                f'style="border-radius:50%;object-fit:cover;display:block;" />',
                unsafe_allow_html=True,
            )
        with c_title:
            st.title(t("app_name", locale))
    else:
        st.title(t("app_name", locale))
    st.subheader(t("tagline", locale))
    render_language_toggle(key_prefix="welcome_top_lang")

    mission_text = (
        "استاد AI پاکستان میں اسکول سے باہر اور کم وسائل والے سیکھنے والوں کے لیے ایک مفت، محفوظ، "
        "دو لسانی (اردو اور انگریزی) خود تعلیمی پلیٹ فارم ہے۔ آپ بغیر اکاؤنٹ کے بھی سیکھنا شروع کر سکتے ہیں، "
        "یا پیش رفت محفوظ رکھنے کے لیے مفت اکاؤنٹ بنا سکتے ہیں۔"
        if locale == Locale.UR
        else "Ustaad AI is a free, safe, bilingual (English & Urdu) self-learning platform built for "
        "out-of-school and financially underserved learners in Pakistan. Start learning immediately "
        "as a guest, or create a free account to save your progress."
    )
    st.markdown(f'<div class="ustaad-card">{mission_text}</div>', unsafe_allow_html=True)

    col1, col2 = st.columns(2)
    with col1:
        if st.button(
            t("start_learning", locale),
            type="primary",
            key="welcome_start_btn",
            use_container_width=True,
        ):
            navigate_to("onboarding")
    with col2:
        if st.button(
            t("nav_subjects", locale),
            key="welcome_browse_btn",
            use_container_width=True,
        ):
            navigate_to("subjects")

    st.divider()
    st.markdown(
        "### بنیادی مضامین" if locale == Locale.UR else "### Foundational Subjects"
    )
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
                t("open_lesson", locale),
                key=f"welcome_subj_{subj['slug']}",
                use_container_width=True,
            ):
                navigate_to("subjects", subject_slug=subj["slug"])

    st.divider()
    if not user.is_authenticated:
        st.markdown(
            "### اکاؤنٹ میں لاگ ان یا رجسٹریشن"
            if locale == Locale.UR
            else "### Sign In or Create a Free Student Account"
        )
        if not services.auth.is_live_supabase:
            st.info(
                "Local demo auth mode active (Supabase secrets not configured). "
                "Add SUPABASE_URL and SUPABASE_ANON_KEY in .streamlit/secrets.toml for cloud persistence."
            )
        tab_in, tab_up, tab_reset = st.tabs(
            [
                t("sign_in", locale),
                t("sign_up", locale),
                "پاس ورڈ ری سیٹ" if locale == Locale.UR else "Reset Password",
            ]
        )
        with tab_in:
            with st.form("signin_form"):
                email = st.text_input("Email / ای میل", key="signin_email")
                password = st.text_input(
                    "Password / پاس ورڈ", type="password", key="signin_pw"
                )
                submitted = st.form_submit_button(
                    t("sign_in", locale), type="primary", use_container_width=True
                )
                if submitted:
                    res = services.auth.sign_in(email, password)
                    if res.ok and res.user:
                        set_current_user(res.user)
                        render_success_state(res.message)
                        navigate_to("welcome")
                    else:
                        render_error_state(res.message)

        with tab_up:
            st.caption(
                "آپ کی عمر، گھر کا پتہ یا اسکول کا نام درکار نہیں ہے۔ تمام نئے اکاؤنٹس بطور طالب علم بنتے ہیں۔"
                if locale == Locale.UR
                else "No age, home address, or school name required. All new accounts start with the student role."
            )
            with st.form("signup_form"):
                display_name = st.text_input(
                    "Display Name / نام (عرفی نام بھی کافی ہے)", key="signup_name"
                )
                email = st.text_input("Email / ای میل", key="signup_email")
                password = st.text_input(
                    "Password (min 8 chars) / پاس ورڈ (کم از کم 8 حروف)",
                    type="password",
                    key="signup_pw",
                )
                submitted = st.form_submit_button(
                    t("sign_up", locale), type="primary", use_container_width=True
                )
                if submitted:
                    res = services.auth.sign_up(email, password, display_name, locale)
                    if res.ok:
                        if res.user:
                            set_current_user(res.user)
                            render_success_state(res.message)
                            navigate_to("onboarding")
                        else:
                            render_success_state(res.message)
                    else:
                        render_error_state(res.message)

        with tab_reset:
            with st.form("reset_form"):
                reset_email = st.text_input("Email / ای میل", key="reset_email")
                submitted = st.form_submit_button(
                    "ری سیٹ لنک بھیجیں" if locale == Locale.UR else "Send Reset Link",
                    use_container_width=True,
                )
                if submitted:
                    res = services.auth.request_password_reset(reset_email)
                    if res.ok:
                        render_success_state(res.message)
                    else:
                        render_error_state(res.message)
    else:
        if st.button(
            t("nav_dashboard", locale),
            type="primary",
            key="welcome_go_dashboard",
            use_container_width=True,
        ):
            navigate_to("dashboard")

    render_privacy_banner(locale)


if __name__ == "__main__":
    render()
