"""Streamlit AppTest smoke tests verifying real page rendering without runtime errors."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent.parent


def test_app_entrypoint_renders_welcome_cleanly() -> None:
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=15)
    at.run()
    assert not at.exception
    assert len(at.title) >= 1
    assert "Ustaad AI" in at.title[0].value


def test_all_core_pages_render_without_exceptions() -> None:
    page_files = [
        "pages/welcome.py",
        "pages/onboarding.py",
        "pages/dashboard.py",
        "pages/subjects.py",
        "pages/lesson.py",
        "pages/practice.py",
        "pages/tutor.py",
        "pages/progress.py",
        "pages/profile.py",
        "pages/admin.py",
    ]
    for rel in page_files:
        at = AppTest.from_file(str(ROOT / rel), default_timeout=15)
        at.run()
        assert not at.exception, f"{rel} raised exception: {at.exception}"

    # Verify admin.py explicitly denies guest access with an error banner
    at_admin = AppTest.from_file(str(ROOT / "pages/admin.py"), default_timeout=15)
    at_admin.run()
    assert not at_admin.exception
    assert any("Access Denied" in e.value for e in at_admin.error)


def test_urdu_locale_preserves_lesson_and_renders_rtl() -> None:
    at = AppTest.from_file(str(ROOT / "pages/lesson.py"), default_timeout=15)
    at.session_state["active_lesson_id"] = "urdu-l1-huruf-alfaz"
    at.session_state["locale"] = "ur"
    at.run()
    assert not at.exception
    assert any("اردو حروف" in t.value for t in at.title)
    assert at.session_state["active_lesson_id"] == "urdu-l1-huruf-alfaz"
