"""Reusable card-face markup, independent of Streamlit layout."""

from html import escape


CARD_STYLES = """
.work-card { background: #fffdf8; border: 1px solid #ded4c7; border-radius: 8px; padding: 1.35rem; min-height: 360px; box-shadow: 0 8px 24px rgba(66, 48, 32, .06); display: flex; flex-direction: column; }
.work-meta { color: #52605a; font-size: .72rem; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; }
.work-year { color: var(--orange); font-family: 'Playfair Display', serif; font-size: 4.8rem; line-height: .9; text-align: center; margin: 1.35rem 0 1.1rem; }
.work-card h3 { font-size: 1.45rem; line-height: 1.15; margin: 0 0 .25rem; }
.work-composer { color: #52605a; font-weight: 700; }
.work-fact { color: #66716b; font-size: .88rem; line-height: 1.45; margin-top: 1rem; }
.work-recording { color: #52605a; font-size: .82rem; line-height: 1.4; margin-top: auto; padding-top: 1rem; border-top: 1px solid #e7ded3; }
.spotify-code { margin-top: .65rem; }
.spotify-code img { display: block; height: 2.25rem; max-width: 100%; width: 12rem; object-fit: contain; object-position: left center; }
"""


def spotify_track_url(row: dict) -> str | None:
    track_id = row.get("spotify_track_id")
    return f"https://open.spotify.com/track/{track_id}" if track_id else None


def card_markup(row: dict) -> str:
    """Render the printable-style card face as HTML for the current preview."""
    year = f"ca. {row['year']}" if row.get("year_status") == "estimated" else str(row.get("year", ""))
    recording = row.get("spotify_recording") or "Playlist recording"
    track_id = row.get("spotify_track_id")
    spotify_code = (
        f'<div class="spotify-code"><img src="https://scannables.scdn.co/uri/plain/png/FFFFFF/black/640/spotify:track:{escape(str(track_id), quote=True)}" alt="Spotify Code"></div>'
        if track_id
        else ""
    )
    return (
        f'<div class="work-card"><div class="work-meta">{escape(str(row.get("period", "")))} · '
        f'{escape(str(row.get("genre", "")))}</div><div class="work-year">{escape(year)}</div>'
        f'<h3>{escape(str(row.get("title", "")))}</h3>'
        f'<div class="work-composer">{escape(str(row.get("composer", "")))}</div>'
        f'<div class="work-fact"><strong>Did you know?</strong> {escape(str(row.get("year_note", "")))}</div>'
        f'<div class="work-recording"><strong>Listen to:</strong> {escape(str(recording))}{spotify_code}</div></div>'
    )