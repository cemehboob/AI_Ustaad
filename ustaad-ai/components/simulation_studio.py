"""Educational Simulation Studio UI component for all Ustaad AI subjects."""

from __future__ import annotations

import streamlit as st
import streamlit.components.v1 as components

from models.schemas import Lesson, Locale
from services.simulation_builder import build_lesson_scenes, build_simulation_html
from services.tts_service import synthesize_mp3_data_uri


@st.cache_data(ttl=3600, show_spinner=False)
def _cached_scene_audio(lesson_id: str, locale_code: str, style: str, narrations: tuple[str, ...]) -> list[str | None]:
    loc = Locale.UR if locale_code == "ur" else Locale.EN
    return [synthesize_mp3_data_uri(text, loc) for text in narrations]


def render_simulation_studio(lesson: Lesson, locale: Locale) -> None:
    """Render the interactive animated Educational Simulation Studio for any lesson."""
    show_key = f"sim_studio_visible_{lesson.id}"
    mode_key = f"sim_mode_{lesson.id}"
    generated_key = f"sim_generated_{lesson.id}"

    admin_default_mode = st.session_state.get("admin_sim_default_mode", "2.5D")
    if show_key not in st.session_state:
        st.session_state[show_key] = True
    if mode_key not in st.session_state:
        st.session_state[mode_key] = admin_default_mode
    if generated_key not in st.session_state:
        st.session_state[generated_key] = True

    h1, h2 = st.columns([4, 1])
    with h1:
        st.markdown(
            f"### 🎞️ {'تعلیمی سیمولیشن اسٹوڈیو' if locale == Locale.UR else 'Educational Simulation Studio'}"
        )
        st.caption(
            f"{'آپ کے محفوظ سبق سے تیار کردہ انٹرایکٹو اینیمیٹڈ مظاہرہ' if locale == Locale.UR else 'Interactive animated demonstration generated from your saved lesson'} "
            f"({lesson.subject_slug.title()} · {lesson.title.get(locale)})"
        )
    with h2:
        toggle_label = "Hide Studio" if st.session_state[show_key] else "Show Studio"
        toggle_icon = (
            ":material/visibility_off:"
            if st.session_state[show_key]
            else ":material/visibility:"
        )
        if st.button(
            toggle_label,
            key=f"sim_toggle_{lesson.id}",
            icon=toggle_icon,
            use_container_width=True,
        ):
            st.session_state[show_key] = not st.session_state[show_key]
            st.rerun()

    if not st.session_state[show_key]:
        return

    with st.container(border=True):
        c_mode, c_style, c_lang = st.columns([1.4, 1.5, 1.3])

        with c_mode:
            st.caption("Visual Mode (Admin Controlled)")
            b1, b2, b3 = st.columns(3)
            for col_btn, m in [(b1, "2D"), (b2, "2.5D"), (b3, "3D")]:
                if col_btn.button(
                    m,
                    key=f"sim_mode_btn_{lesson.id}_{m}",
                    type="primary" if st.session_state[mode_key] == m else "secondary",
                    use_container_width=True,
                ):
                    st.session_state[mode_key] = m
                    st.rerun()

        with c_style:
            style_map = {
                "process_flow": "Process and Flow Sim",
                "worked_walkthrough": "Worked Example Walkthrough",
                "concept_cards": "Concept Cards",
            }
            sim_style = st.selectbox(
                "Simulation Style",
                options=list(style_map.keys()),
                format_func=lambda k: style_map[k],
                key=f"sim_style_{lesson.id}",
            )

        with c_lang:
            sim_lang_code = st.selectbox(
                "Simulation Language",
                options=[Locale.EN.value, Locale.UR.value],
                index=0 if locale == Locale.EN else 1,
                format_func=lambda c: "English (English)" if c == "en" else "اردو (Urdu)",
                key=f"sim_lang_{lesson.id}",
            )
            sim_locale = Locale.UR if sim_lang_code == "ur" else Locale.EN

        c_opt1, c_opt2, c_gen = st.columns([1.4, 1.4, 1.4], vertical_alignment="center")
        with c_opt1:
            enable_narration = st.checkbox(
                "Voice Narration (Browser TTS)",
                value=True,
                key=f"sim_narr_{lesson.id}",
            )
        with c_opt2:
            enable_subtitles = st.checkbox(
                "Synchronized Subtitles",
                value=True,
                key=f"sim_subs_{lesson.id}",
            )
        with c_gen:
            if st.button(
                "Generate Simulation",
                key=f"sim_gen_btn_{lesson.id}",
                type="primary",
                icon=":material/auto_awesome:",
                use_container_width=True,
            ):
                st.session_state[generated_key] = True

    active_mode = st.session_state[mode_key]
    badge_text = f"#1 · {active_mode} · {sim_locale.value.upper()} · {sim_style.replace('_', ' ')}"
    st.markdown(
        f'<div style="margin:0.4rem 0 0.7rem 0;font-size:0.88rem;"><strong>Saved Simulations:</strong> '
        f'<span class="ustaad-badge" style="background:#0F766E;color:#FFFFFF;">{badge_text}</span></div>',
        unsafe_allow_html=True,
    )

    scene_audio_uris: list[str | None] | None = None
    if enable_narration:
        scenes = build_lesson_scenes(lesson, sim_locale, style=sim_style)
        scene_audio_uris = _cached_scene_audio(
            lesson.id,
            sim_locale.value,
            sim_style,
            tuple(s.narration for s in scenes),
        )

    sim_html = build_simulation_html(
        lesson,
        sim_locale,
        visual_mode=active_mode,
        style=sim_style,
        enable_narration=enable_narration,
        enable_subtitles=enable_subtitles,
        scene_audio_uris=scene_audio_uris,
    )
    iframe_height = 760 if sim_style == "worked_walkthrough" else 690
    components.html(sim_html, height=iframe_height, scrolling=False)

    st.download_button(
        label="Download Offline Simulation (HTML)",
        data=sim_html.encode("utf-8"),
        file_name=f"ustaad_ai_{lesson.id}_{sim_locale.value}.html",
        mime="text/html",
        icon=":material/download:",
        key=f"sim_dl_{lesson.id}",
    )
