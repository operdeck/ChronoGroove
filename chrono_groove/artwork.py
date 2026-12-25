"""Optional card artwork: a per-deck sidecar index and inline encoding.

Artwork is curated design-time data. It lives beside a deck's catalog in
``artwork.csv`` so re-running an importer, the year curation, or the news
publisher cannot erase it, and it is embedded as a data URL at load time so the
app never fetches an image at runtime.
"""

import base64
import csv
from pathlib import Path

ARTWORK_FILENAME = "artwork.csv"
ARTWORK_COLUMNS = ("id", "image", "alt", "credit", "source_url")
REQUIRED_TEXT_COLUMNS = ("alt", "credit", "source_url")

MEDIA_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}


def image_data_url(path: Path) -> str:
    """Inline an optimized local asset, the same way QR codes reach the component."""
    media_type = MEDIA_TYPES.get(path.suffix.lower())
    if media_type is None:
        raise ValueError(f"Unsupported artwork format for {path}")
    return f"data:{media_type};base64,{base64.b64encode(path.read_bytes()).decode()}"


def read_artwork_index(deck_dir: Path) -> dict[str, dict]:
    """Read a deck's optional artwork sidecar, keyed by the catalog's card id.

    A deck without the sidecar simply has no artwork. A row with a missing
    description or a reference to a local file that does not exist is a data
    error, so a typo cannot quietly downgrade a card to text-only.
    """
    path = deck_dir / ARTWORK_FILENAME
    if not path.is_file():
        return {}

    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    index: dict[str, dict] = {}
    for row in rows:
        card_id = (row.get("id") or "").strip()
        image = (row.get("image") or "").strip()
        if not card_id or not image:
            raise ValueError(f"{path} needs an id and an image on every row")
        missing = [column for column in REQUIRED_TEXT_COLUMNS if not (row.get(column) or "").strip()]
        if missing:
            raise ValueError(f"Artwork for card {card_id} in {path} is missing: {', '.join(missing)}")
        asset = deck_dir / image
        if not asset.is_file():
            raise ValueError(f"Artwork for card {card_id} points at a missing file: {asset}")
        index[card_id] = {
            "asset": asset,
            "alt": row["alt"].strip(),
            "credit": row["credit"].strip(),
            "source_url": row["source_url"].strip(),
        }
    return index


def artwork_payload(card: dict) -> dict | None:
    """Return the optional artwork payload for one loaded card."""
    image = card.get("artwork") or ""
    if not image:
        return None
    return {
        "image": image,
        "alt": card.get("artwork_alt", ""),
        "credit": card.get("artwork_credit", ""),
    }
