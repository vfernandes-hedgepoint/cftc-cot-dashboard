"""Chart colors that follow the app theme (light or dark).

The current-year line was hard-coded black ("black" / "#111111") and disappeared on the dark theme's background.
It now uses the theme's text color: dark text on the light theme, light text on the dark theme.
"""

from __future__ import annotations

import streamlit as st

# Streamlit's default text colors for each base theme (used when theme.textColor is not set in config.toml).
DEFAULT_TEXT_COLOR = {"light": "#31333f", "dark": "#fafafa"}


def theme_type() -> str:
    """"light" or "dark" as detected by Streamlit. It can be unknown on a session's very first run; then "light"."""
    detected = getattr(getattr(st.context, "theme", None), "type", None)
    return detected if detected in DEFAULT_TEXT_COLOR else "light"


def current_year_line_color() -> str:
    """Color for the highlighted current-year line: the theme's text color, readable on either background."""
    return st.get_option("theme.textColor") or DEFAULT_TEXT_COLOR[theme_type()]
