"""Streamlit composition for the catalog and card preview."""

import streamlit as st

from .cards import CARD_STYLES, card_markup, spotify_track_url
from .catalog import (
    DECKS,
    DEFAULT_DECK_ID,
    NEWS_KIND,
    filter_catalog,
    filter_news_catalog,
    load_deck,
    qrsong_handoff_csv,
)
from .game_ui import render_game_view, timeline_card_payload
from .timeline_placement import timeline_placement


APP_STYLES = """
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;700&family=Playfair+Display:wght@600;700&display=swap');
:root { --ink: #17221f; --paper: #f6f1e8; --orange: #c95f3d; --sage: #9cae91; }
.stApp { background: var(--paper); color: var(--ink); }
h1, h2, h3 { font-family: 'Playfair Display', serif !important; color: var(--ink); }
p, label, .stMarkdown, .stCaption { font-family: 'DM Sans', sans-serif; }
.hero { padding: 2.2rem 0 1rem; border-bottom: 1px solid #d8cbbb; }
.eyebrow { text-transform: uppercase; letter-spacing: .16em; color: var(--orange); font-size: .72rem; font-weight: 700; }
.hero h1 { font-size: clamp(2.7rem, 6vw, 5.5rem); line-height: .95; margin: .35rem 0 .8rem; }
.hero p { max-width: 680px; font-size: 1.05rem; color: #52605a; }
.pill { display: inline-block; background: #e4eadf; color: #3e5143; border-radius: 999px; padding: .2rem .55rem; margin: .7rem .25rem 0 0; font-size: .72rem; }
"""


def _set_view(view: str) -> None:
    st.session_state.app_view = view


def _render_navigation_sidebar() -> None:
    with st.sidebar:
        st.caption("Navigation")
        if st.session_state.get("app_view", "Game") == "Game":
            st.button(
                "Browse the decks",
                on_click=_set_view,
                args=("Catalog",),
                use_container_width=True,
            )
        else:
            game = st.session_state.get("game_state")
            st.button(
                "Back to the game" if game else "Back to game setup",
                on_click=_set_view,
                args=("Game",),
                use_container_width=True,
            )
        st.divider()


def render_app() -> None:
    st.set_page_config(page_title="Chrono Groove", page_icon="|", layout="wide")
    st.markdown(f"<style>{APP_STYLES}{CARD_STYLES}</style>", unsafe_allow_html=True)
    if "app_view" not in st.session_state:
        st.session_state.app_view = "Game"
    _render_navigation_sidebar()
    view = st.session_state.app_view
    if view == "Game":
        render_game_view()
        return

    deck_ids = tuple(DECKS)
    selected_deck_id = st.session_state.get("selected_deck_id", DEFAULT_DECK_ID)
    if selected_deck_id not in DECKS:
        selected_deck_id = DEFAULT_DECK_ID

    with st.sidebar:
        st.header("Browse the decks")
        deck_id = st.selectbox(
            "Deck",
            deck_ids,
            index=deck_ids.index(selected_deck_id),
            format_func=lambda item: DECKS[item].label,
            key="_deck_picker",
        )
        st.session_state["selected_deck_id"] = deck_id
        deck = DECKS[deck_id]
        st.caption(deck.description)
        rows = load_deck(deck_id)
        if deck.kind == NEWS_KIND:
            search = st.text_input("Search events, questions, or background")
            decades = st.multiselect("Decade", sorted(rows.get_column("decade").unique()))
            regions = st.multiselect("Region", sorted(rows.get_column("region").unique()))
            categories = st.multiselect("Category", sorted(rows.get_column("category").unique()))
            sort_order = st.radio("Order", ["Timeline", "Title", "Region"], horizontal=True)
            st.divider()
            st.caption("News cards link to a documented source and need no audio or Spotify track.")
            st.metric("Verified events", rows.height)
        else:
            search = st.text_input("Search works or composers")
            periods = st.multiselect("Period", sorted(rows.get_column("period").unique()))
            genres = st.multiselect("Genre", sorted(rows.get_column("genre").unique()))
            linked_only = st.checkbox("Only show records with direct Spotify links")
            sort_order = st.radio("Order", ["Timeline", "Composer", "Title"], horizontal=True)
            st.divider()
            st.caption("This catalog uses exact track links from its source playlist for QRSong-compatible cards.")
            direct_track_count = (rows.get_column("spotify_track_id").fill_null("") != "").sum()
            st.metric("Verified playlist tracks", f"{direct_track_count} / {rows.height}")

    if deck.kind == NEWS_KIND:
        st.markdown(
            '<div class="hero"><div class="eyebrow">A history timeline game</div><h1>Chrono<br>Groove</h1><p>Browse the event timeline, read a question, and place its hidden card in chronological order.</p></div>',
            unsafe_allow_html=True,
        )
        filtered = filter_news_catalog(rows, search, decades, regions, categories, sort_order)
        st.caption(f"Showing {filtered.height} of {rows.height} events")
        for row in filtered.iter_rows(named=True):
            render_work_card(row)
        return

    st.markdown(
        '<div class="hero"><div class="eyebrow">A playlist timeline game</div><h1>Chrono<br>Groove</h1><p>Browse music timelines by playlist, scan a track, and place it in chronological order.</p></div>',
        unsafe_allow_html=True,
    )

    filtered = filter_catalog(rows, search, periods, genres, linked_only, sort_order)
    st.caption(f"Showing {filtered.height} of {rows.height} works")

    for row in filtered.iter_rows(named=True):
        render_work_card(row)

    st.subheader("QRSong handoff")
    st.caption("Export the verified Spotify tracks, create a public Spotify playlist from them, and paste that playlist into QRSong to generate hidden-playback cards.")
    st.download_button(
        "Download QRSong track handoff",
        qrsong_handoff_csv(rows),
        file_name="qrsong_tracks.csv",
        mime="text/csv",
        use_container_width=True,
    )


def render_work_card(row: dict) -> None:
    """Render a catalog card for either deck, with its outbound link and preview."""
    is_news = row.get("kind") == NEWS_KIND
    card_url = row.get("source_url") if is_news else spotify_track_url(row)
    with st.container(border=False):
        st.markdown(card_markup(row), unsafe_allow_html=True)
        left, right = st.columns([1, 2])
        if card_url:
            left.link_button(
                "Primary source" if is_news else "Spotify Track",
                card_url,
                use_container_width=True,
            )
        preview = right.expander(
            "Card link preview",
            key=f"catalog-preview-expander-{row['id']}",
            on_change="rerun",
        )
        if preview.open:
            with preview:
                timeline_placement(
                    [timeline_card_payload(row)],
                    None,
                    0,
                    key=f"catalog-card-preview-{row['id']}",
                    read_only=True,
                )
                if card_url:
                    st.caption("Click the card to flip between its details and QR code.")
                elif is_news:
                    st.warning("No source link is available for this event.")
                else:
                    st.warning("No direct playlist track is available for this work.")
        st.divider()