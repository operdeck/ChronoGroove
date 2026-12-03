"""Card link and QR helpers shared by the game and design-time scripts."""

from base64 import b64encode
from io import BytesIO

import qrcode


def spotify_track_url(row: dict) -> str | None:
    track_id = row.get("spotify_track_id")
    return f"https://open.spotify.com/track/{track_id}" if track_id else None


def spotify_code_url(row: dict) -> str | None:
    """Return the scannable Spotify Code image for the card's track."""
    track_id = row.get("spotify_track_id")
    if not track_id:
        return None
    return f"https://scannables.scdn.co/uri/plain/png/FFFFFF/black/640/spotify:track:{track_id}"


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
