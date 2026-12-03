"""Streamlit composition for the game-only Chrono Groove app."""

import streamlit as st

from .game_ui import render_game_view


APP_STYLES = """
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;700&family=Playfair+Display:wght@600;700&display=swap');
:root { --ink: #17221f; --paper: #f6f1e8; --orange: #c95f3d; --sage: #9cae91; }
.stApp { background: var(--paper); color: var(--ink); }
h1, h2, h3 { font-family: 'Playfair Display', serif !important; color: var(--ink); }
p, label, .stMarkdown, .stCaption { font-family: 'DM Sans', sans-serif; }
"""


def render_app() -> None:
    st.set_page_config(page_title="Chrono Groove", page_icon="|", layout="wide")
    st.markdown(f"<style>{APP_STYLES}</style>", unsafe_allow_html=True)
    render_game_view()
