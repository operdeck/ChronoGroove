"""Catalog loading, filtering, and QRSong handoff data."""

from pathlib import Path

import polars as pl


DATA_PATH = Path(__file__).parents[1] / "data" / "works.csv"
QRSong_COLUMNS = ["rank", "composer", "title", "year", "spotify_url", "spotify_track_id", "recording"]


def load_catalog(data_path: Path = DATA_PATH) -> pl.DataFrame:
    """Load works whose dates are ready to appear on cards."""
    works = pl.read_csv(data_path)
    return works.filter(pl.col("year_status") == "verified")


def filter_catalog(
    works: pl.DataFrame,
    search: str = "",
    periods: list[str] | None = None,
    genres: list[str] | None = None,
    linked_only: bool = False,
    sort_order: str = "Timeline",
) -> pl.DataFrame:
    """Apply the catalog UI filters and ordering without mutating the input."""
    filtered = works
    if search:
        needle = search.lower()
        filtered = filtered.filter(
            pl.any_horizontal(
                pl.col("composer").str.to_lowercase().str.contains(needle),
                pl.col("title").str.to_lowercase().str.contains(needle),
                pl.col("year_note").str.to_lowercase().str.contains(needle),
            )
        )
    if periods:
        filtered = filtered.filter(pl.col("period").is_in(periods))
    if genres:
        filtered = filtered.filter(pl.col("genre").is_in(genres))
    if linked_only:
        filtered = filtered.filter(pl.col("spotify_track_id").fill_null("") != "")
    if sort_order == "Composer":
        return filtered.sort(["composer", "year", "title"])
    if sort_order == "Title":
        return filtered.sort("title")
    return filtered.sort(["year", "composer", "title"])


def qrsong_handoff_csv(works: pl.DataFrame) -> bytes:
    """Serialize verified direct Spotify tracks for QRSong playlist creation."""
    rows = [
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
        if row.get("spotify_track_id") and row.get("year_status") == "verified"
    ]
    return pl.DataFrame(rows, schema={column: pl.String for column in QRSong_COLUMNS}).write_csv().encode("utf-8")