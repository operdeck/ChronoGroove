"""Streamlit composition for the catalog and card preview."""

import streamlit as st

from .cards import CARD_STYLES, card_markup, spotify_track_url
from .catalog import DEFAULT_TRACKLIST_ID, TRACKLISTS, filter_catalog, load_catalog, qrsong_handoff_csv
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
                "Open playlist management",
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

    tracklist_ids = tuple(TRACKLISTS)
    selected_tracklist_id = st.session_state.get("selected_tracklist_id", DEFAULT_TRACKLIST_ID)
    if selected_tracklist_id not in TRACKLISTS:
        selected_tracklist_id = DEFAULT_TRACKLIST_ID

    with st.sidebar:
        st.header("Browse the deck")
        tracklist_id = st.selectbox(
            "Tracklist",
            tracklist_ids,
            index=tracklist_ids.index(selected_tracklist_id),
            format_func=lambda item: TRACKLISTS[item].label,
            key="_tracklist_picker",
        )
        st.session_state["selected_tracklist_id"] = tracklist_id
        works = load_catalog(tracklist_id)
        search = st.text_input("Search works or composers")
        periods = st.multiselect("Period", sorted(works.get_column("period").unique()))
        genres = st.multiselect("Genre", sorted(works.get_column("genre").unique()))
        linked_only = st.checkbox("Only show records with direct Spotify links")
        sort_order = st.radio("Order", ["Timeline", "Composer", "Title"], horizontal=True)
        st.divider()
        st.caption("This catalog uses exact track links from its source playlist for QRSong-compatible cards.")
        direct_track_count = (works.get_column("spotify_track_id").fill_null("") != "").sum()
        st.metric("Verified playlist tracks", f"{direct_track_count} / {works.height}")

    st.markdown(
        '<div class="hero"><div class="eyebrow">A playlist timeline game</div><h1>Chrono<br>Groove</h1><p>Browse music timelines by playlist, scan a track, and place it in chronological order.</p></div>',
        unsafe_allow_html=True,
    )

    filtered = filter_catalog(works, search, periods, genres, linked_only, sort_order)
    st.caption(f"Showing {filtered.height} of {works.height} works")

    for row in filtered.iter_rows(named=True):
        render_work_card(row)

    st.subheader("QRSong handoff")
    st.caption("Export the verified Spotify tracks, create a public Spotify playlist from them, and paste that playlist into QRSong to generate hidden-playback cards.")
    st.download_button(
        "Download QRSong track handoff",
        qrsong_handoff_csv(works),
        file_name="qrsong_tracks.csv",
        mime="text/csv",
        use_container_width=True,
    )


def render_work_card(row: dict) -> None:
    track_url = spotify_track_url(row)
    with st.container(border=False):
        st.markdown(card_markup(row), unsafe_allow_html=True)
        left, right = st.columns([1, 2])
        if track_url:
            left.link_button("Spotify Track", track_url, use_container_width=True)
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
                if track_url:
                    st.caption("Click the card to flip between its details and QRSong QR code.")
                else:
                    st.warning("No direct playlist track is available for this work.")
        st.divider()