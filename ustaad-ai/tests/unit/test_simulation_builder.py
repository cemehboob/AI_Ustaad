"""Unit tests for the deterministic 6-scene Educational Simulation Studio builder."""

from __future__ import annotations

from models.schemas import Locale
from repositories.lessons import LessonRepository
from services.simulation_builder import build_lesson_scenes, build_simulation_html


def test_simulation_builds_six_scenes_for_all_subjects_and_locales() -> None:
    repo = LessonRepository()
    lesson_ids = [
        "math-l1-place-value",
        "english-l1-daily-sentences",
        "urdu-l1-huruf-alfaz",
    ]
    for lid in lesson_ids:
        lesson = repo.get_lesson(lid)
        assert lesson is not None
        for loc in (Locale.EN, Locale.UR):
            scenes = build_lesson_scenes(lesson, loc, style="process_flow")
            assert len(scenes) == 6
            assert scenes[0].step == 1
            assert scenes[-1].step == 6
            assert all(s.title and s.body and s.narration for s in scenes)

            html_doc = build_simulation_html(
                lesson,
                loc,
                visual_mode="2.5D",
                scene_audio_uris=["data:audio/mpeg;base64,SUQz"] * 6,
            )
            assert "USTAAD AI 2.5D SIMULATION" in html_doc
            assert ('dir="rtl"' if loc == Locale.UR else 'dir="ltr"') in html_doc
            assert "speechSynthesis" in html_doc
            assert "Export WebM" in html_doc
            assert 'value="man"' in html_doc
            assert 'value="woman"' in html_doc
            assert 'value="girl"' in html_doc
            assert 'value="boy"' in html_doc
            assert "data:audio/mpeg;base64,SUQz" in html_doc
