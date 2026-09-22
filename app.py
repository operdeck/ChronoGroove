from io import BytesIO
from pathlib import Path

import polars as pl
import qrcode
import streamlit as st

DATA_PATH = Path(__file__).parent / "data" / "works.csv"

st.set_page_config(page_title="Chrono Groove", page_icon="|", layout="wide")

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;700&family=Playfair+Display:wght@600;700&display=swap');
    :root { --ink: #17221f; --paper: #f6f1e8; --orange: #c95f3d; --sage: #9cae91; }
    .stApp { background: var(--paper); color: var(--ink); }
    h1, h2, h3 { font-family: 'Playfair Display', serif !important; color: var(--ink); }
    p, label, .stMarkdown, .stCaption { font-family: 'DM Sans', sans-serif; }
    .hero { padding: 2.2rem 0 1rem; border-bottom: 1px solid #d8cbbb; }
    .eyebrow { text-transform: uppercase; letter-spacing: .16em; color: var(--orange); font-size: .72rem; font-weight: 700; }
    .hero h1 { font-size: clamp(2.7rem, 6vw, 5.5rem); line-height: .95; margin: .35rem 0 .8rem; }
    .hero p { max-width: 680px; font-size: 1.05rem; color: #52605a; }
    .work-card { background: #fffdf8; border: 1px solid #ded4c7; border-radius: 8px; padding: 1.35rem; min-height: 360px; box-shadow: 0 8px 24px rgba(66, 48, 32, .06); display: flex; flex-direction: column; }
    .work-meta { color: #52605a; font-size: .72rem; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; }
    .work-year { color: var(--orange); font-family: 'Playfair Display', serif; font-size: 4.8rem; line-height: .9; text-align: center; margin: 1.35rem 0 1.1rem; }
    .work-card h3 { font-size: 1.45rem; line-height: 1.15; margin: 0 0 .25rem; }
    .work-composer { color: #52605a; font-weight: 700; }
    .work-fact { color: #66716b; font-size: .88rem; line-height: 1.45; margin-top: 1rem; }
    .work-recording { color: #52605a; font-size: .82rem; line-height: 1.4; margin-top: auto; padding-top: 1rem; border-top: 1px solid #e7ded3; }
    .spotify-code { margin-top: .65rem; }
    .spotify-code img { display: block; height: 2.25rem; max-width: 100%; width: 12rem; object-fit: contain; object-position: left center; }
    .pill { display: inline-block; background: #e4eadf; color: #3e5143; border-radius: 999px; padding: .2rem .55rem; margin: .7rem .25rem 0 0; font-size: .72rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

works = pl.read_csv(DATA_PATH)
works = works.filter(pl.col("year_status") == "verified")

st.markdown(
    '<div class="hero"><div class="eyebrow">A classical timeline deck</div><h1>Chrono<br>Groove</h1><p>Browse a playlist-derived classical timeline and preview the QR links used on the cards.</p></div>',
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header("Browse the deck")
    search = st.text_input("Search works or composers")
    periods = st.multiselect("Period", sorted(works.get_column("period").unique()))
    genres = st.multiselect("Genre", sorted(works.get_column("genre").unique()))
    linked_only = st.checkbox("Only show records with direct Spotify links")
    sort_order = st.radio("Order", ["Timeline", "Composer", "Title"], horizontal=True)
    st.divider()
    st.caption("This catalog uses exact track links from its source playlist for QRSong-compatible cards.")
    direct_track_count = works.filter(pl.col("spotify_track_id").fill_null("") != "").height
    st.metric("Verified playlist tracks", f"{direct_track_count} / {works.height}")

filtered = works
if search:
    needle = search.lower()
    filtered = filtered.filter(
        pl.any_horizontal(
            pl.col("composer").str.to_lowercase().str.contains(needle),
            pl.col("title").str.to_lowercase().str.contains(needle),
            pl.col("year_note").str.to_lowercase().str.contains(needle),
        )
    )
if periods:
    filtered = filtered.filter(pl.col("period").is_in(periods))
if genres:
    filtered = filtered.filter(pl.col("genre").is_in(genres))
if linked_only:
    filtered = filtered.filter(pl.col("spotify_track_id").fill_null("") != "")
if sort_order == "Composer":
    filtered = filtered.sort(["composer", "year", "title"])
elif sort_order == "Title":
    filtered = filtered.sort("title")
else:
    filtered = filtered.sort(["year", "composer", "title"])

st.caption(f"Showing {filtered.height} of {works.height} works")

for row in filtered.iter_rows(named=True):
    default_recording = row.get("spotify_recording") or "Playlist recording"
    track_id = row.get("spotify_track_id")
    spotify_track_url = f"https://open.spotify.com/track/{track_id}" if track_id else None
    year_label = f"ca. {row['year']}" if row.get("year_status") == "estimated" else str(row["year"])
    with st.container(border=False):
        st.markdown(
            f'''<div class="work-card"><div class="work-meta">{row['period']} · {row['genre']}</div><div class="work-year">{year_label}</div><h3>{row['title']}</h3><div class="work-composer">{row['composer']}</div><div class="work-fact"><strong>Did you know?</strong> {row['year_note']}</div><div class="work-recording"><strong>Listen to:</strong> {default_recording}<div class="spotify-code"><img src="https://scannables.scdn.co/uri/plain/png/FFFFFF/black/640/spotify:track:{track_id}" alt="Spotify Code"></div></div></div>''',
            unsafe_allow_html=True,
        )
        left, right = st.columns([1, 2])
        if spotify_track_url:
            left.link_button("Direct Spotify track", spotify_track_url, use_container_width=True)
        with right.expander("Card link preview"):
            st.markdown(f"**{default_recording}**")
            if spotify_track_url:
                st.code(f"Direct track: {spotify_track_url}", language="text")
                normal_qr = BytesIO()
                qrcode.make(spotify_track_url).save(normal_qr, format="PNG")
                st.image(normal_qr.getvalue(), caption="QRSong QR", width=180)
            else:
                st.warning("No direct playlist track is available for this work.")
            st.caption("Scan this QR with QRSong to play the track while keeping the answer hidden.")
        st.divider()

st.subheader("QRSong handoff")
st.caption("Export the verified Spotify tracks, create a public Spotify playlist from them, and paste that playlist into QRSong to generate hidden-playback cards.")
qrsong_rows = [
    {
        "rank": row["source_rank"],
        "composer": row["composer"],
        "title": row["title"],
        "year": row["year"] if row.get("year_status") in ("verified", "exact") else "",
        "spotify_url": f"https://open.spotify.com/track/{row['spotify_track_id']}",
        "spotify_track_id": row["spotify_track_id"],
        "recording": row.get("spotify_recording", ""),
    }
    for row in works.iter_rows(named=True)
    if row.get("spotify_track_id") and row.get("year_status") == "verified"
]
qrsong_columns = ["rank", "composer", "title", "year", "spotify_url", "spotify_track_id", "recording"]
qrsong_csv = pl.DataFrame(qrsong_rows, schema={column: pl.String for column in qrsong_columns}).write_csv().encode("utf-8")
st.download_button(
    "Download QRSong track handoff",
    qrsong_csv,
    file_name="qrsong_tracks.csv",
    mime="text/csv",
    use_container_width=True,
)
