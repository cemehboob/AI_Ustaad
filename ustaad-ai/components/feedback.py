"""Standardized accessible feedback banners, empty/error states, and safety notices."""

from __future__ import annotations

import streamlit as st

from models.schemas import Locale
from services.safety import get_privacy_notice


def render_privacy_banner(locale: Locale) -> None:
    notice = get_privacy_notice(locale)
    st.markdown(
        f'<div class="ustaad-notice" role="note">{notice}</div>',
        unsafe_allow_html=True,
    )


def render_empty_state(title: str, subtitle: str) -> None:
    st.info(f"**{title}**\n\n{subtitle}")


def render_error_state(message: str) -> None:
    st.error(message)


def render_success_state(message: str) -> None:
    st.success(message)
