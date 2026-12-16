"""Streamlit AppTest smoke tests verifying real page rendering without runtime errors."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

from models.permissions import Role
from models.schemas import Locale, UserContext

ROOT = Path(__file__).resolve().parent.parent.parent


def _signed_in_student(locale: Locale = Locale.EN) -> UserContext:
    return UserContext(
        user_id="test-student-ui-1",
        email="student@example.com",
        display_name="Test Student",
        role=Role.STUDENT,
        locale=locale,
        is_authenticated=True,
    )


def test_app_entrypoint_renders_welcome_cleanly() -> None:
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=15)
    at.run()
    assert not at.exception
    assert len(at.title) >= 1
    assert "Ustaad AI" in at.title[0].value


def test_unauthenticated_direct_page_access_is_blocked() -> None:
    protected_pages = [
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
    for rel in protected_pages:
        at = AppTest.from_file(str(ROOT / rel), default_timeout=15)
        at.run()
        assert not at.exception, f"{rel} raised exception: {at.exception}"
        assert any("Sign in required" in w.value for w in at.warning), (
            f"{rel} did not enforce login gate for guest"
        )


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
        at.session_state["user"] = _signed_in_student()
        at.run()
        assert not at.exception, f"{rel} raised exception: {at.exception}"

    # Verify admin.py explicitly denies authenticated student access with an error banner
    at_admin = AppTest.from_file(str(ROOT / "pages/admin.py"), default_timeout=15)
    at_admin.session_state["user"] = _signed_in_student()
    at_admin.run()
    assert not at_admin.exception
    assert any("Access Denied" in e.value for e in at_admin.error)


def test_urdu_locale_preserves_lesson_and_renders_rtl() -> None:
    at = AppTest.from_file(str(ROOT / "pages/lesson.py"), default_timeout=15)
    at.session_state["user"] = _signed_in_student(Locale.UR)
    at.session_state["active_lesson_id"] = "urdu-l1-huruf-alfaz"
    at.session_state["locale"] = "ur"
    at.run()
    assert not at.exception
    assert any("اردو حروف" in t.value for t in at.title)
    assert at.session_state["active_lesson_id"] == "urdu-l1-huruf-alfaz"


def test_clicking_urdu_radio_switches_welcome_to_urdu() -> None:
    at = AppTest.from_file(str(ROOT / "pages/welcome.py"), default_timeout=15)
    at.run()
    assert not at.exception
    assert "Ustaad AI" in at.title[0].value
    # Exactly one language switch button in the top bar, zero radio toggles in sidebar
    assert len(at.sidebar.radio) == 0

    # Click the top-bar language switch button (A <-> ا) -> switches to Urdu
    at.button(key="topbar_lang_toggle_btn").click().run()
    assert not at.exception
    assert at.session_state["locale"] == "ur"
    assert "استاد AI" in at.title[0].value

    # Switch sober theme in the top bar
    at.selectbox(key="topbar_theme_select").set_value("warm_sand").run()
    assert not at.exception
    assert at.session_state["ui_theme"] == "warm_sand"

    # Guest clicking a sidebar feature button prompts login dialog instead of navigating away
    at.sidebar.button(key="nav_btn_dashboard").click().run()
    assert not at.exception
    assert at.session_state.get("current_page") != "dashboard"


def test_math_solver_renders_only_in_mathematics_section() -> None:
    # Math lesson -> solver IS rendered
    at_math = AppTest.from_file(str(ROOT / "pages/lesson.py"), default_timeout=15)
    at_math.session_state["user"] = _signed_in_student()
    at_math.session_state["active_lesson_id"] = "math-l1-place-value"
    at_math.run()
    assert not at_math.exception
    assert any("Mathematics Question Solver" in m.value for m in at_math.markdown)

    # English lesson -> solver is NOT rendered, Simulation Studio IS rendered
    at_en = AppTest.from_file(str(ROOT / "pages/lesson.py"), default_timeout=15)
    at_en.session_state["user"] = _signed_in_student()
    at_en.session_state["active_lesson_id"] = "english-l1-daily-sentences"
    at_en.run()
    assert not at_en.exception
    assert not any("Mathematics Question Solver" in m.value for m in at_en.markdown)
    assert any("Educational Simulation Studio" in m.value for m in at_en.markdown)

    # Urdu lesson -> auto-switches to Urdu and Simulation Studio IS rendered
    at_ur = AppTest.from_file(str(ROOT / "pages/lesson.py"), default_timeout=15)
    at_ur.session_state["user"] = _signed_in_student()
    at_ur.session_state["active_lesson_id"] = "urdu-l1-huruf-alfaz"
    at_ur.run()
    assert not at_ur.exception
    assert at_ur.session_state["locale"] == "ur"
    assert any(
        "تعلیمی سیمولیشن اسٹوڈیو" in m.value or "Educational Simulation Studio" in m.value
        for m in at_ur.markdown
    )


def test_urdu_and_islamiat_force_urdu_then_other_subject_restores_preference() -> None:
    at = AppTest.from_file(str(ROOT / "pages/welcome.py"), default_timeout=15)
    at.run()
    assert not at.exception
    assert at.session_state.get("locale", "en") == "en"

    # Selecting Islamiat forces Urdu
    at.selectbox(key="welcome_subject_selector").set_value("islamiat").run()
    assert not at.exception
    assert at.session_state["locale"] == "ur"
    assert "استاد AI" in at.title[0].value

    # Selecting Science restores user's preferred English
    at.selectbox(key="welcome_subject_selector").set_value("science").run()
    assert not at.exception
    assert at.session_state["locale"] == "en"
    assert "Ustaad AI" in at.title[0].value
