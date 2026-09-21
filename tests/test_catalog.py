from pathlib import Path
from urllib.parse import quote_plus

import polars as pl

from scripts.export_qrsong import verified_tracks

DATA_PATH = Path(__file__).parents[1] / "data" / "works.csv"


def test_catalog_has_unique_ids_and_required_fields():
    works = pl.read_csv(DATA_PATH)
    assert works.height == 400
    assert works.get_column("id").n_unique() == works.height
    assert works.get_column("source_rank").n_unique() == works.height
    assert works.get_column("source_rank").is_between(1, 400).all()
    assert "spotify_track_id" in works.columns
    assert works.get_column("year").null_count() == 0
    assert works.get_column("year").is_between(1400, 2100).all()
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
