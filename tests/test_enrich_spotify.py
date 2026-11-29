import csv
import json
from pathlib import Path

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
