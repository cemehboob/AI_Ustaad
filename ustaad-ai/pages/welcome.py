"""Public Welcome page: mission, language toggle, Start Learning, Sign In/Up/Reset, subject previews."""

from __future__ import annotations

import streamlit as st

from components.feedback import render_privacy_banner
from components.language import apply_subject_locale, t
from components.navigation import (
    get_logo_data_uri,
    navigate_to,
    open_auth_dialog,
    render_shell,
)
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

    login_prompt = (
        "سیکھنا شروع کرنے اور تمام فیچرز تک رسائی کے لیے براہِ کرم لاگ ان کریں یا مفت اکاؤنٹ بنائیں۔"
        if locale == Locale.UR
        else "Please sign in or create a free student account to start learning and unlock all features."
    )

    col1, col2 = st.columns(2)
    with col1:
        if st.button(
            t("start_learning", locale),
            type="primary",
            key="welcome_start_btn",
            icon=":material/rocket_launch:",
            use_container_width=True,
        ):
            if user.is_guest:
                open_auth_dialog(locale, notice=login_prompt)
            else:
                navigate_to("onboarding")
    with col2:
        if user.is_authenticated:
            if st.button(
                t("nav_dashboard", locale),
                key="welcome_go_dashboard",
                icon=":material/dashboard:",
                use_container_width=True,
            ):
                navigate_to("dashboard")
        else:
            if st.button(
                t("nav_subjects", locale),
                key="welcome_browse_btn",
                icon=":material/library_books:",
                use_container_width=True,
            ):
                open_auth_dialog(locale, notice=login_prompt)

    st.divider()
    st.markdown(
        "### مضامین کی فہرست (تفصیل دیکھنے کے لیے مضمون منتخب کریں)"
        if locale == Locale.UR
        else "### Explore Subjects (Select from List for Complete Details)"
    )
    subjects = services.content.list_subjects(user)
    if subjects:
        subj_by_slug = {s["slug"]: s for s in subjects}
        selected_slug = st.selectbox(
            "مضمون منتخب کریں" if locale == Locale.UR else "Choose a Subject",
            options=[s["slug"] for s in subjects],
            format_func=lambda slug: subj_by_slug[slug]["title"].get(locale),
            key="welcome_subject_selector",
        )
        if apply_subject_locale(selected_slug):
            st.rerun()
        sel_subj = subj_by_slug[selected_slug]
        subj_lessons = services.content.list_lessons(
            user, subject_slug=selected_slug, include_unpublished=False
        )
        topics_html = "".join(
            f"<li><strong>{t(f'level_{l.level_slug}', locale)}:</strong> {l.title.get(locale)} — {l.summary.get(locale)}</li>"
            for l in subj_lessons
        )
        topics_heading = (
            "اس مضمون کے شامل موضوعات:"
            if locale == Locale.UR
            else "Included Topics & Levels:"
        )
        st.markdown(
            f'<div class="ustaad-card">'
            f'<h4 style="margin:0 0 0.4rem 0;">{sel_subj["title"].get(locale)}</h4>'
            f'<p style="margin:0 0 0.65rem 0;">{sel_subj["description"].get(locale)}</p>'
            f'<p style="margin:0 0 0.35rem 0;"><strong>{topics_heading}</strong></p>'
            f'<ul style="margin:0;padding-inline-start:1.25rem;">{topics_html}</ul>'
            f"</div>",
            unsafe_allow_html=True,
        )
        if st.button(
            f"{t('open_lesson', locale)} — {sel_subj['title'].get(locale)}",
            key="welcome_open_selected_subject",
            icon=":material/menu_book:",
            use_container_width=True,
        ):
            if user.is_guest:
                open_auth_dialog(locale, notice=login_prompt)
            else:
                navigate_to("subjects", subject_slug=selected_slug)

    st.divider()
    st.markdown(
        "### استاد AI میں کیا شامل ہے؟ (مکمل فیچرز)"
        if locale == Locale.UR
        else "### Everything Included in Ustaad AI"
    )
    features = (
        [
            ("دو لسانی تعلیم (اردو اور انگریزی)", "ہر سبق، مشق اور رہنمائی اردو (RTL) اور انگریزی دونوں میں دستیاب ہے، تاکہ آپ اپنی پسندیدہ زبان میں سیکھ سکیں۔"),
            ("تشخیصی جائزہ اور ذاتی رہنمائی", "9 اصل سوالات کے مختصر جائزے سے اپنی مناسب ابتدائی سطح (ابتدائی، درمیانی، اعلیٰ بنیادی) معلوم کریں۔"),
            ("تعلیمی سیمولیشن اسٹوڈیو (2D / 2.5D / 3D)", "ہر سبق کا 6 مراحل پر مشتمل اینیمیٹڈ مظاہرہ، آواز (Browser TTS)، ہم آہنگ سب ٹائٹلز اور آف لائن HTML ڈاؤن لوڈ کے ساتھ۔"),
            ("ریاضی سوال حل کنندہ اور انٹرایکٹو گراف", "مساوات، فیصد، کسور، رقبہ اور گراف کے مرحلہ وار تصدیق شدہ حل اور لائیو انٹرایکٹو سلائیڈرز۔"),
            ("درست مشقی اسکورنگ اور پیش رفت", "فوری وضاحت، دوبارہ مشق، مہارت کے چارٹس (Plotly) اور بک مارکس کے ساتھ مستقل محفوظ ریکارڈ۔"),
            ("محفوظ AI استاد اور بچوں کا تحفظ", "ذاتی معلومات کے بغیر اشاروں پر مبنی رہنمائی، مشاورتی فیڈبیک اور محفوظ تعلیمی ماحول۔"),
        ]
        if locale == Locale.UR
        else [
            ("Bilingual English & Urdu (RTL)", "Switch seamlessly between English and right-to-left Urdu across every lesson, simulation, and quiz while keeping your progress."),
            ("Starting-Level Diagnostic & Adaptive Path", "Take a 9-question original diagnostic to discover your suggested starting level (Beginner, Developing, or Advancing) — independent of age."),
            ("Educational Simulation Studio (2D / 2.5D / 3D)", "Watch 6-scene animated walkthroughs for every Math, English, and Urdu lesson with voice narration, synchronized subtitles, WebM export, and offline HTML download."),
            ("Mathematics Question Solver & Interactive Graphs", "Enter, upload, or scan math questions for independently verified step-by-step solutions and interactive Plotly simulations."),
            ("Deterministic Practice & Progress Tracking", "Practice with MCQ, True/False, Numeric (including Urdu digits), and Short Text questions with instant explanations, mastery charts, and bookmarks."),
            ("Safe Bounded AI Tutor & Child Privacy", "Get hints-first bilingual tutoring and advisory open-response feedback with zero age/address collection and full privacy safeguards."),
        ]
    )
    f_row1 = st.columns(2)
    for idx, (ftitle, fdesc) in enumerate(features):
        with f_row1[idx % 2]:
            st.markdown(
                f'<div class="ustaad-card"><h4 style="margin:0 0 0.35rem 0;">{ftitle}</h4>'
                f'<p style="margin:0;opacity:0.9;">{fdesc}</p></div>',
                unsafe_allow_html=True,
            )

    render_privacy_banner(locale)


if __name__ == "__main__":
    render()
