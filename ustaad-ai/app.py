"""Ustaad AI — Main Streamlit Application Entrypoint.

Uses Streamlit's modern st.navigation(..., position="hidden") so all pages live in
pages/*.py with clean URL paths while components/navigation.py renders the accessible
bilingual (English / Urdu RTL) sidebar and top navigation.
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from pages import (
    admin,
    dashboard,
    lesson,
    onboarding,
    practice,
    profile,
    progress,
    subjects,
    tutor,
    welcome,
)

LOGO_PATH = Path(__file__).resolve().parent / "assets" / "ustaad_logo.png"


def main() -> None:
    st.set_page_config(
        page_title="Ustaad AI | استاد AI",
        page_icon=str(LOGO_PATH) if LOGO_PATH.exists() else "📚",
        layout="centered",
        initial_sidebar_state="auto",
    )

    page_objects = {
        "welcome": st.Page(welcome.render, title="Welcome", url_path="welcome", default=True),
        "onboarding": st.Page(onboarding.render, title="Onboarding & Diagnostic", url_path="onboarding"),
        "dashboard": st.Page(dashboard.render, title="Dashboard", url_path="dashboard"),
        "subjects": st.Page(subjects.render, title="Subjects", url_path="subjects"),
        "lesson": st.Page(lesson.render, title="Lesson", url_path="lesson"),
        "practice": st.Page(practice.render, title="Practice", url_path="practice"),
        "tutor": st.Page(tutor.render, title="Ask Ustaad", url_path="tutor"),
        "progress": st.Page(progress.render, title="Progress", url_path="progress"),
        "profile": st.Page(profile.render, title="Profile & Safety", url_path="profile"),
        "admin": st.Page(admin.render, title="Admin Studio", url_path="admin"),
    }
    st.session_state["_page_objects"] = page_objects

    nav = st.navigation(list(page_objects.values()), position="hidden")
    nav.run()


if __name__ == "__main__":
    main()
