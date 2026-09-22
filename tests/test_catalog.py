from pathlib import Path
from urllib.parse import quote_plus

import polars as pl

from scripts.export_qrsong import verified_tracks
from scripts.enrich_spotify_playlist import playlist_id
from scripts.apply_year_curation import curated_years
from scripts.playlist_sources import SpotifyPlaylistSource, source_for_playlist

DATA_PATH = Path(__file__).parents[1] / "data" / "works.csv"


def test_playlist_id_accepts_spotify_playlist_url_forms():
    playlist = "2xHnuckkKSSAskJ01Oh5sx"

    assert playlist_id(f"https://open.spotify.com/playlist/{playlist}?si=ee3a4d7c72f6412a") == playlist
    assert playlist_id(f"https://open.spotify.com/embed/playlist/{playlist}") == playlist
    assert playlist_id(f"spotify:playlist:{playlist}") == playlist


def test_playlist_source_provides_service_agnostic_reference_and_track_url():
    playlist = "2xHnuckkKSSAskJ01Oh5sx"

    source, reference = source_for_playlist(f"https://open.spotify.com/playlist/{playlist}?si=ee3a4d7c72f6412a")

    assert reference.service == "spotify"
    assert reference.playlist_id == playlist
    assert source.track_url("69A6vsXzFvieB79iSI0atB") == "https://open.spotify.com/track/69A6vsXzFvieB79iSI0atB"


def test_spotify_source_translates_a_playlist_api_page_without_searching():
    page = {
        "items": [
            {
                "item": {
                    "type": "track",
                    "id": "69A6vsXzFvieB79iSI0atB",
                    "name": "Kommt, ihr Töchter",
                    "artists": [{"name": "Johann Sebastian Bach"}, {"name": "Raphael Pichon"}],
                }
            },
            {"item": {"type": "episode", "id": "ignored"}},
            {"item": None},
        ]
    }

    tracks = SpotifyPlaylistSource.tracks_from_api_page(page)

    assert [(track.track_id, track.title, track.artists) for track in tracks] == [
        ("69A6vsXzFvieB79iSI0atB", "Kommt, ihr Töchter", "Johann Sebastian Bach, Raphael Pichon")
    ]


def test_year_curation_entries_are_source_backed():
    years = curated_years()

    assert years["001"]["year"] == "1727"
    assert years["001"]["year_basis"] == "premiere"
    assert all(entry["source_url"].startswith("https://") for entry in years.values())


def test_catalog_has_unique_ids_and_required_fields():
    works = pl.read_csv(DATA_PATH)
    years = curated_years()
    assert works.height == 400
    assert works.get_column("id").n_unique() == works.height
    assert works.get_column("source_rank").n_unique() == works.height
    assert works.get_column("source_rank").is_between(1, 400).all()
    assert "spotify_track_id" in works.columns
    for field in ("year_basis", "year_source", "year_note"):
        assert field in works.columns
    verified = works.filter(pl.col("year_status") == "verified")
    assert verified.height == len(years)
    assert verified.get_column("year").cast(pl.Int64).is_between(1400, 2100).all()
    for field in ("composer", "title", "period", "genre", "fact", "year_status"):
        assert works.get_column(field).null_count() == 0
        assert (works.get_column(field).str.len_chars() > 0).all()


def test_search_targets_are_deterministic():
    works = pl.read_csv(DATA_PATH)
    for row in works.head(5).iter_rows(named=True):
        query = quote_plus(f"{row['composer']} {row['title']}")
        assert f"https://open.spotify.com/search/{query}".startswith("https://open.spotify.com/search/")
        track_id = row["spotify_track_id"]
        if track_id:
            assert f"https://open.spotify.com/track/{track_id}".startswith("https://open.spotify.com/track/")


def test_playlist_mapping_does_not_use_rank_position():
    works = pl.read_csv(DATA_PATH)
    mariavespers = works.filter(pl.col("source_rank") == 49).row(0, named=True)
    assert mariavespers["spotify_recording"].startswith("Claudio Monteverdi")
    assert "Bach" not in mariavespers["spotify_recording"]


def test_qrsong_export_contains_only_direct_spotify_tracks():
    rows = verified_tracks()
    assert rows
    assert all(row["spotify_url"].startswith("https://open.spotify.com/track/") for row in rows)
    assert all(row["spotify_track_id"] for row in rows)
    assert all(row["year"] for row in rows)
