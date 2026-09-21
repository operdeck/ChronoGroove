from io import BytesIO
from pathlib import Path
from urllib.parse import quote_plus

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
    .work-card { background: #fffdf8; border: 1px solid #ded4c7; border-radius: 8px; padding: 1.1rem; min-height: 220px; box-shadow: 0 8px 24px rgba(66, 48, 32, .06); }
    .work-year { color: var(--orange); font-size: .78rem; font-weight: 700; letter-spacing: .12em; }
    .work-card h3 { font-size: 1.35rem; margin: .35rem 0 .2rem; }
    .work-composer { color: #52605a; font-weight: 700; }
    .work-fact { color: #66716b; font-size: .88rem; line-height: 1.45; margin-top: .85rem; }
    .pill { display: inline-block; background: #e4eadf; color: #3e5143; border-radius: 999px; padding: .2rem .55rem; margin: .7rem .25rem 0 0; font-size: .72rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

works = pl.read_csv(DATA_PATH)

st.session_state.setdefault("removed_ids", set())
st.session_state.setdefault("replacement_ids", set())

st.markdown(
    '<div class="hero"><div class="eyebrow">A classical timeline deck</div><h1>Chrono<br>Groove</h1><p>Browse the canon, listen to one default target per work, and flag only the titles or recordings that need another pass.</p></div>',
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header("Curate the canon")
    search = st.text_input("Search works or composers")
    periods = st.multiselect("Period", sorted(works.get_column("period").unique()))
    genres = st.multiselect("Genre", sorted(works.get_column("genre").unique()))
    linked_only = st.checkbox("Only show records with direct Spotify links")
    sort_order = st.radio("Order", ["Timeline", "Composer", "Title"], horizontal=True)
    st.divider()
    st.caption("This catalog is Spotify-only so its exact track codes can be scanned by the music app.")
    direct_track_count = works.filter(pl.col("spotify_track_id").fill_null("") != "").height
    st.metric("Direct Spotify tracks", f"{direct_track_count} / {works.height}")
    st.metric("Removed", len(st.session_state["removed_ids"]))
    st.metric("Recordings to replace", len(st.session_state["replacement_ids"]))
    if st.button("Reset review", use_container_width=True):
        st.session_state["removed_ids"] = set()
        st.session_state["replacement_ids"] = set()
        st.rerun()

filtered = works
if search:
    needle = search.lower()
    filtered = filtered.filter(
        pl.any_horizontal(
            pl.col("composer").str.to_lowercase().str.contains(needle),
            pl.col("title").str.to_lowercase().str.contains(needle),
            pl.col("fact").str.to_lowercase().str.contains(needle),
        )
    )
if periods:
    filtered = filtered.filter(pl.col("period").is_in(periods))
if genres:
    filtered = filtered.filter(pl.col("genre").is_in(genres))
if linked_only:
    filtered = filtered.filter(pl.col("spotify_track_id").fill_null("") != "")
if st.session_state["removed_ids"]:
    filtered = filtered.filter(~pl.col("id").is_in(list(st.session_state["removed_ids"])))
if sort_order == "Composer":
    filtered = filtered.sort(["composer", "year", "title"])
elif sort_order == "Title":
    filtered = filtered.sort("title")
else:
    filtered = filtered.sort(["year", "composer", "title"])

st.caption(f"Showing {filtered.height} of {works.height - len(st.session_state['removed_ids'])} active works")

review_rows = []

for row in filtered.iter_rows(named=True):
    spotify_query = quote_plus(f"{row['composer']} {row['title']}")
    spotify_url = f"https://open.spotify.com/search/{spotify_query}"
    default_recording = row.get("spotify_recording") or f"Top matching result for {row['composer']} - {row['title']}"
    track_id = row.get("spotify_track_id")
    spotify_track_url = f"https://open.spotify.com/track/{track_id}" if track_id else None
    review_rows.append(
        {
            "id": row["id"],
            "title": row["title"],
            "composer": row["composer"],
            "action": "replace recording" if row["id"] in st.session_state["replacement_ids"] else "keep default",
            "default_recording": default_recording,
        }
    )
    year_label = f"ca. {row['year']}" if row.get("year_status") == "estimated" else str(row["year"])
    with st.container(border=False):
        st.markdown(
            f'''<div class="work-card"><div class="work-year">#{row['source_rank']} · {year_label} · {row['period']}</div><h3>{row['title']}</h3><div class="work-composer">{row['composer']}</div><span class="pill">{row['genre']}</span><div class="work-fact">{row['fact']}</div><div class="work-fact"><strong>Default recording:</strong> {default_recording}</div></div>''',
            unsafe_allow_html=True,
        )
        left, replace, remove, right = st.columns([1, 1, 1, 2])
        left.link_button("Direct Spotify track" if spotify_track_url else "Spotify search", spotify_track_url or spotify_url, use_container_width=True)
        if replace.button("Replace recording", key=f"replace-{row['id']}", use_container_width=True):
            st.session_state["replacement_ids"].add(row["id"])
            st.rerun()
        if remove.button("Remove work", key=f"remove-{row['id']}", use_container_width=True):
            st.session_state["removed_ids"].add(row["id"])
            st.session_state["replacement_ids"].discard(row["id"])
            st.rerun()
        with right.expander("Card link preview"):
            st.markdown(f"**{default_recording}**")
            if spotify_track_url:
                st.code(f"Direct track: {spotify_track_url}", language="text")
                normal_qr = BytesIO()
                qrcode.make(spotify_track_url).save(normal_qr, format="PNG")
                st.image(normal_qr.getvalue(), caption="QRSong QR", width=180)
            else:
                st.code(f"Spotify search: {spotify_url}", language="text")
                st.warning("QRSong QR pending exact track selection")
            st.caption("Scan this QR with QRSong to play the track while keeping the answer hidden.")
        st.divider()

st.subheader("Review handoff")
st.caption("Download this small review file and send it back with any notes. Removed works are omitted; flagged recordings are marked for replacement.")
review_schema = {
    "id": pl.String,
    "title": pl.String,
    "composer": pl.String,
    "action": pl.String,
    "default_recording": pl.String,
}
review_csv = pl.DataFrame(review_rows, schema=review_schema).write_csv().encode("utf-8")
st.download_button(
    "Download review decisions",
    review_csv,
    file_name="classical_review_decisions.csv",
    mime="text/csv",
    use_container_width=True,
)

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
    if row.get("spotify_track_id")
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
