"""Focused tests for the optional revealed-card artwork sidecar."""

import base64

import polars as pl
import pytest

from chrono_groove import catalog
from chrono_groove.artwork import image_data_url, read_artwork_index
from chrono_groove.game_ui import timeline_card_payload

# Smallest valid PNG, so tests exercise real encoding without image tooling.
PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


def _deck_dir(tmp_path):
    deck_dir = tmp_path / "deck"
    (deck_dir / "artwork").mkdir(parents=True)
    (deck_dir / "artwork" / "bach.png").write_bytes(PNG_BYTES)
    return deck_dir


def _works_frame(ids=(1, 2)):
    return pl.DataFrame({"id": list(ids), "title": [f"Work {value}" for value in ids]})


def _write_sidecar(deck_dir, rows):
    header = "id,image,alt,credit,source_url\n"
    (deck_dir / "artwork.csv").write_text(header + rows, encoding="utf-8")


def _deck(deck_dir):
    return catalog.Deck(
        "Test deck",
        catalog.MUSIC_KIND,
        deck_dir / "works.csv",
        catalog.FAMILY_CLASSICAL,
        year_bases=("composition",),
    )


def test_a_deck_without_a_sidecar_has_no_artwork_columns(tmp_path):
    deck_dir = _deck_dir(tmp_path)
    _write_sidecar(deck_dir, "")
    (deck_dir / "artwork.csv").unlink()

    assert read_artwork_index(deck_dir) == {}
    frame = catalog._attach_artwork(_works_frame(), _deck(deck_dir))

    assert "artwork" not in frame.columns
    assert timeline_card_payload({"id": 1, "year": 1700, "title": "Work 1", "kind": "music"})["artwork"] is None


def test_curated_artwork_reaches_the_card_payload(tmp_path):
    deck_dir = _deck_dir(tmp_path)
    _write_sidecar(
        deck_dir,
        "1,artwork/bach.png,Bach portrait,Unknown painter (public domain),https://example.org/bach\n",
    )

    frame = catalog._attach_artwork(_works_frame(), _deck(deck_dir))
    rows = {str(row["id"]): row for row in frame.iter_rows(named=True)}

    assert rows["1"]["artwork"].startswith("data:image/png;base64,")
    assert rows["1"]["artwork_alt"] == "Bach portrait"
    assert rows["1"]["artwork_source"] == "https://example.org/bach"
    assert rows["2"]["artwork"] == ""

    payload = timeline_card_payload({**rows["1"], "kind": "music", "year": 1700, "title": "Work 1"})
    assert payload["artwork"] == {
        "image": rows["1"]["artwork"],
        "alt": "Bach portrait",
        "credit": "Unknown painter (public domain)",
    }


def test_news_payload_carries_artwork_too(tmp_path):
    deck_dir = _deck_dir(tmp_path)
    _write_sidecar(deck_dir, "historie-001,artwork/bach.png,Event photo,Sample credit,https://example.org/e\n")

    frame = catalog._attach_artwork(pl.DataFrame({"id": ["historie-001"]}), _deck(deck_dir))
    card = {**frame.row(0, named=True), "kind": "news", "year": 1989, "event_title": "Event", "question": "?"}

    assert timeline_card_payload(card)["artwork"]["alt"] == "Event photo"


def test_a_missing_local_asset_is_a_clear_data_error(tmp_path):
    deck_dir = _deck_dir(tmp_path)
    (deck_dir / "artwork" / "bach.png").unlink()
    _write_sidecar(deck_dir, "1,artwork/bach.png,Bach portrait,Credit,https://example.org/bach\n")

    with pytest.raises(ValueError, match="points at a missing file"):
        catalog._attach_artwork(_works_frame(), _deck(deck_dir))


def test_an_undescribed_entry_is_a_data_error(tmp_path):
    deck_dir = _deck_dir(tmp_path)
    _write_sidecar(deck_dir, "1,artwork/bach.png,,Public domain,https://example.org/bach\n")

    with pytest.raises(ValueError, match="is missing: alt"):
        read_artwork_index(deck_dir)


def test_unsupported_image_format_is_rejected(tmp_path):
    asset = tmp_path / "artwork" / "portrait.gif"
    asset.parent.mkdir()
    asset.write_bytes(b"GIF89a")

    with pytest.raises(ValueError, match="Unsupported artwork format"):
        image_data_url(asset)
