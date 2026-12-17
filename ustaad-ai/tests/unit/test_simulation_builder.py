"""Unit tests for the deterministic 6-scene Educational Simulation Studio builder."""

from __future__ import annotations

from models.schemas import Locale
from repositories.lessons import LessonRepository
from services.simulation_builder import (
    build_lesson_scenes,
    build_simulation_html,
    detect_visual_simulation_type,
)


def test_visual_simulation_detection_prefers_diagram_over_text() -> None:
    repo = LessonRepository()
    photo = repo.get_lesson("biology-l2-photosynthesis")
    assert photo is not None
    assert detect_visual_simulation_type(photo) == "photosynthesis"
    html_en = build_simulation_html(photo, Locale.EN)
    assert "VISUAL DIAGRAM" in html_en
    assert "Sunlight" in html_en and "Carbon Dioxide" in html_en and "Oxygen" in html_en and "Sugars" in html_en

    # Purely textual lessons cleanly use textual walkthrough
    eng = repo.get_lesson("english-l1-daily-sentences")
    assert eng is not None
    assert detect_visual_simulation_type(eng) == "text"
    assert "TEXTUAL WALKTHROUGH" in build_simulation_html(eng, Locale.EN)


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


def test_each_simulation_style_renders_distinct_scenes_and_layout() -> None:
    repo = LessonRepository()
    lesson = repo.get_lesson("math-l3-percentages-budget")
    assert lesson is not None
    assert detect_visual_simulation_type(lesson) == "percentages"

    pf_scenes = build_lesson_scenes(lesson, Locale.EN, style="process_flow")
    wt_scenes = build_lesson_scenes(lesson, Locale.EN, style="worked_walkthrough")
    cc_scenes = build_lesson_scenes(lesson, Locale.EN, style="concept_cards")

    # Scenes must differ meaningfully across all three styles
    assert [s.title for s in pf_scenes] != [s.title for s in wt_scenes]
    assert [s.title for s in wt_scenes] != [s.title for s in cc_scenes]
    assert [s.body for s in pf_scenes] != [s.body for s in wt_scenes]

    pf_html = build_simulation_html(lesson, Locale.EN, style="process_flow")
    wt_html = build_simulation_html(lesson, Locale.EN, style="worked_walkthrough")
    cc_html = build_simulation_html(lesson, Locale.EN, style="concept_cards")

    assert 'id="flowPipeline"' in pf_html
    assert 'id="wtStepsList"' in wt_html and 'id="wtAnswerBox"' in wt_html
    assert 'id="flipCard"' in cc_html and 'id="btnFlipCard"' in cc_html
    assert "style-process_flow" in pf_html
    assert "style-worked_walkthrough" in wt_html
    assert "style-concept_cards" in cc_html
