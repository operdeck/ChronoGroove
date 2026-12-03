"""Reusable card-face markup and QR helpers, independent of Streamlit layout."""

from base64 import b64encode
from html import escape
from io import BytesIO

import qrcode


CARD_STYLES = """
.work-card { background: #fffdf8; border: 1px solid #ded4c7; border-radius: 8px; padding: 1.35rem; min-height: 360px; box-shadow: 0 8px 24px rgba(66, 48, 32, .06); display: flex; flex-direction: column; }
.work-meta { color: #52605a; font-size: .72rem; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; }
.work-year { color: var(--orange); font-family: 'Playfair Display', serif; font-size: 4.8rem; line-height: .9; text-align: center; margin: 1.35rem 0 1.1rem; }
.work-card h3 { font-size: 1.45rem; line-height: 1.15; margin: 0 0 .25rem; }
.work-composer { color: #52605a; font-weight: 700; }
.work-fact { color: #66716b; font-size: .88rem; line-height: 1.45; margin-top: 1rem; }
.work-basis { color: #8a948d; font-size: .76rem; line-height: 1.35; margin-top: .5rem; }
.work-recording { color: #52605a; font-size: .82rem; line-height: 1.4; margin-top: auto; padding-top: 1rem; border-top: 1px solid #e7ded3; }
.spotify-code, .source-code { margin-top: .65rem; }
.spotify-code img, .source-code img { display: block; height: 2.25rem; max-width: 100%; width: 12rem; object-fit: contain; object-position: left center; }
"""


def spotify_track_url(row: dict) -> str | None:
    track_id = row.get("spotify_track_id")
    return f"https://open.spotify.com/track/{track_id}" if track_id else None


def qr_image_bytes(url: str | None) -> bytes | None:
    """Render a QR code for any link, or nothing when there is no link."""
    if not url:
        return None
    qr_image = BytesIO()
    qrcode.make(url).save(qr_image, format="PNG")
    return qr_image.getvalue()


def qr_data_url(url: str | None) -> str | None:
    """Return a link's QR code as an inline image source."""
    qr_image = qr_image_bytes(url)
    if qr_image is None:
        return None
    return f"data:image/png;base64,{b64encode(qr_image).decode('ascii')}"


def card_markup(row: dict) -> str:
    """Render the printable-style card face for the row's deck."""
    return news_card_markup(row) if row.get("kind") == "news" else music_card_markup(row)


def music_card_markup(row: dict) -> str:
    """Render a music card face as HTML for the current preview."""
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


def news_card_markup(row: dict) -> str:
    """Render the revealed side of a news card: year, title, background, and source."""
    source_url = row.get("source_url")
    source_qr = f'<img src="{qr_data_url(source_url)}" alt="Source QR code">' if source_url else ""
    source = escape(str(row.get("source_title", "")))
    source_kind = escape(str(row.get("source_kind", "")))
    source_line = f"{source}{f' · {source_kind}' if source_kind else ''}"
    return (
        f'<div class="work-card"><div class="work-meta">{escape(str(row.get("region", "")))} · '
        f'{escape(str(row.get("category", "")))}</div><div class="work-year">{escape(str(row.get("year", "")))}</div>'
        f'<h3>{escape(str(row.get("event_title", "")))}</h3>'
        f'<div class="work-fact">{escape(str(row.get("background", "")))}</div>'
        f'<div class="work-basis"><strong>Year basis:</strong> {escape(str(row.get("date_basis", "")))}</div>'
        f'<div class="work-recording"><strong>Source:</strong> {source_line}'
        f'<div class="source-code">{source_qr}</div></div>'
        f"</div>"
    )
