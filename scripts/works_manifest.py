"""Shared works.csv manifest schema for music deck importers.

Ranked-source adapters (such as the NPO Klassiek importer) and Spotify playlist
importers both write this manifest so the app only ever reads one music schema.
"""

import csv
from pathlib import Path


WORKS_COLUMNS = [
    "id",
    "source_rank",
    "composer",
    "year",
    "year_status",
    "title",
    "period",
    "genre",
    "fact",
    "spotify_track_id",
    "spotify_source",
    "spotify_recording",
    "year_basis",
    "year_source",
    "year_note",
]


def read_works_csv(path: Path) -> list[dict]:
    """Read a music manifest, returning no rows when the file does not exist yet."""
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def write_works_csv(rows: list[dict], path: Path) -> None:
    """Write rows in the shared manifest column order."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=WORKS_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
