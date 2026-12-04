import csv
import json
from pathlib import Path

import pytest

from scripts import enrich_spotify_api, enrich_spotify_playlist


FIELDS = ["id", "composer", "title", "spotify_track_id", "spotify_source", "spotify_recording"]


def write_works(path: Path, row: dict) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerow(row)


def read_works(path: Path) -> dict:
    with path.open(newline="", encoding="utf-8") as handle:
        return next(csv.DictReader(handle))


def read_work_rows(path: Path) -> dict[str, dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        return {row["id"]: row for row in csv.DictReader(handle)}


def write_rows(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def empty_row(card_id: str, composer: str, title: str) -> dict:
    return {
        "id": card_id,
        "composer": composer,
        "title": title,
        "spotify_track_id": "",
        "spotify_source": "",
        "spotify_recording": "",
    }


def track(uri: str, title: str, subtitle: str) -> dict:
    return {"uri": uri, "title": title, "subtitle": subtitle, "album": ""}


def test_playlist_enrichment_applies_overrides_from_the_deck_directory(tmp_path):
    data_path = tmp_path / "works.csv"
    tracks_path = tmp_path / "tracks.json"
    write_rows(
        data_path,
        [empty_row("999", "Test Composer", "Test Work"), empty_row("998", "Other Composer", "Other Work")],
    )
    tracks_path.write_text(
        json.dumps(
            [
                track("spotify:track:matched123", "Test Work", "Test Composer"),
                track("spotify:track:other123", "Other Work", "Other Composer"),
            ]
        ),
        encoding="utf-8",
    )
    (tmp_path / enrich_spotify_playlist.OVERRIDES_FILENAME).write_text(
        json.dumps(
            {
                "999": {
                    "uri": "spotify:track:reviewed456",
                    "title": "Test Work",
                    "subtitle": "Test Composer",
                    "album": "",
                    "source": "Reviewed exact recording",
                }
            }
        ),
        encoding="utf-8",
    )

    enrich_spotify_playlist.main(tracks_json=tracks_path, data_path=data_path)

    rows = read_work_rows(data_path)
    assert rows["999"]["spotify_track_id"] == "reviewed456"
    assert rows["999"]["spotify_source"] == "Reviewed exact recording"
    assert rows["998"]["spotify_track_id"] == "other123"


def test_playlist_enrichment_rejects_invalid_deck_overrides(tmp_path):
    data_path = tmp_path / "works.csv"
    tracks_path = tmp_path / "tracks.json"
    write_works(data_path, empty_row("999", "Test Composer", "Test Work"))
    tracks_path.write_text(
        json.dumps([track("spotify:track:matched123", "Test Work", "Test Composer")]),
        encoding="utf-8",
    )
    overrides_path = tmp_path / enrich_spotify_playlist.OVERRIDES_FILENAME

    overrides_path.write_text(json.dumps({"999": {"uri": "https://example.org/track"}}), encoding="utf-8")
    with pytest.raises(ValueError, match="spotify:track: uri"):
        enrich_spotify_playlist.main(tracks_json=tracks_path, data_path=data_path)

    overrides_path.write_text("not json", encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid Spotify overrides file"):
        enrich_spotify_playlist.main(tracks_json=tracks_path, data_path=data_path)


def test_playlist_enrichment_uses_requested_catalog_and_skips_bundled_overrides(tmp_path):
    data_path = tmp_path / "works.csv"
    tracks_path = tmp_path / "tracks.json"
    write_works(
        data_path,
        {
            "id": "999",
            "composer": "Test Composer",
            "title": "Test Work",
            "spotify_track_id": "",
            "spotify_source": "",
            "spotify_recording": "",
        },
    )
    tracks_path.write_text(
        json.dumps(
            [
                {
                    "uri": "spotify:track:custom123",
                    "title": "Test Work",
                    "subtitle": "Test Composer",
                    "album": "",
                }
            ]
        ),
        encoding="utf-8",
    )

    enrich_spotify_playlist.main(tracks_json=tracks_path, data_path=data_path)

    row = read_works(data_path)
    assert row["spotify_track_id"] == "custom123"
    assert row["spotify_recording"] == "Test Composer - Test Work"
    assert row["spotify_source"] == "Spotify playlist, unique title/composer match"


def test_api_enrichment_uses_requested_catalog(tmp_path, monkeypatch):
    data_path = tmp_path / "works.csv"
    write_works(
        data_path,
        {
            "id": "999",
            "composer": "Test Composer",
            "title": "Test Work",
            "spotify_track_id": "",
            "spotify_source": "",
            "spotify_recording": "",
        },
    )
    monkeypatch.setattr(enrich_spotify_api, "spotify_token", lambda: "token")
    monkeypatch.setattr(
        enrich_spotify_api,
        "search_track",
        lambda token, composer, title: {
            "id": "api123",
            "artists": [{"name": "Test Artist"}],
            "name": "Test Track",
        },
    )

    enrich_spotify_api.main(data_path)

    row = read_works(data_path)
    assert row["spotify_track_id"] == "api123"
    assert row["spotify_source"] == "Spotify API top search result"
    assert row["spotify_recording"] == "Test Artist - Test Track"
