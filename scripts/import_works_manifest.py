"""Import a committed works manifest into a music deck as curatable rows.

Use this for repertoire where the year means composition or premiere, so years
must come from `year_curation.csv` rather than the recording. The manifest is a
plain list of works (composer, title, period, genre, fact); rerunning preserves
already curated years and Spotify links.
"""

import argparse
import csv
import sys
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).parents[1]
if str(ROOT) not in sys.path:  # keep `uv run python scripts/...` working
    sys.path.insert(0, str(ROOT))

if __package__:
    from .works_manifest import read_works_csv, write_works_csv
else:
    from works_manifest import read_works_csv, write_works_csv


CLASSICAL_DATA_DIR = ROOT / "data" / "npo_klassiek_top_400_2025"
DEFAULT_MANIFEST = CLASSICAL_DATA_DIR / "source_works.csv"
DEFAULT_DATA_PATH = CLASSICAL_DATA_DIR / "works.csv"
MANIFEST_COLUMNS = ("source_rank", "composer", "title", "period", "genre", "fact")
REQUIRED_COLUMNS = ("composer", "title")
PRESERVED_FIELDS = (
    "year",
    "year_status",
    "year_basis",
    "year_source",
    "year_note",
    "spotify_track_id",
    "spotify_source",
    "spotify_recording",
)


def read_manifest(path: Path = DEFAULT_MANIFEST) -> list[dict]:
    """Read and validate a committed works manifest."""
    if not path.exists():
        raise ValueError(f"Works manifest not found: {path}")
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        fieldnames = tuple(reader.fieldnames or ())
        missing = [column for column in REQUIRED_COLUMNS if column not in fieldnames]
        if missing:
            raise ValueError(f"Works manifest is missing columns: {', '.join(missing)}")
        unknown = sorted(set(fieldnames) - set(MANIFEST_COLUMNS))
        if unknown:
            raise ValueError(f"Unknown works manifest columns: {', '.join(unknown)}")
        rows = list(reader)

    seen_ranks: set[str] = set()
    for row in rows:
        if None in row:
            raise ValueError(
                "A works manifest row has more values than columns; quote fields that contain commas"
            )
        composer = row.get("composer", "").strip()
        title = row.get("title", "").strip()
        if not composer or not title:
            raise ValueError("Every works manifest row needs a composer and a title")
        rank = row.get("source_rank", "").strip()
        if rank:
            if rank in seen_ranks:
                raise ValueError(f"Duplicate source_rank in the works manifest: {rank}")
            seen_ranks.add(rank)
    if not rows:
        raise ValueError(f"The works manifest is empty: {path}")
    return rows


def build_rows(manifest_rows: list[dict], previous: list[dict]) -> list[dict]:
    """Build catalog rows, keeping curated years and links for works already known.

    The manifest key is the stable rank/id, not the work identity: the catalog may
    list the same work twice with different recordings.
    """
    previous_by_id = {row["id"]: row for row in previous}
    work_counts = Counter((row["composer"], row["title"]) for row in previous)
    previous_by_work = {
        (row["composer"], row["title"]): row
        for row in previous
        if work_counts[(row["composer"], row["title"])] == 1
    }
    rows = []
    for index, item in enumerate(manifest_rows, start=1):
        composer = item["composer"].strip()
        title = item["title"].strip()
        rank = int(item.get("source_rank") or index)
        row_id = f"{rank:03d}"
        old = previous_by_id.get(row_id)
        if old is None:
            old = previous_by_work.get((composer, title), {})
        elif (old["composer"], old["title"]) != (composer, title):
            # The rank now holds a different work; never inherit its curated year.
            old = previous_by_work.get((composer, title), {})
        row = {
            "id": row_id,
            "source_rank": rank,
            "composer": composer,
            "title": title,
            "period": item.get("period", "").strip() or old.get("period", ""),
            "genre": item.get("genre", "").strip() or old.get("genre", ""),
            "fact": item.get("fact", "").strip() or old.get("fact", ""),
        }
        for field in PRESERVED_FIELDS:
            row[field] = old.get(field, "") or ("pending" if field == "year_status" else "")
        rows.append(row)

    ids = [row["id"] for row in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("The works manifest produces duplicate ids; add unique source_rank values")
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Import a committed works manifest into a music deck.")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--data-path", type=Path, default=DEFAULT_DATA_PATH)
    args = parser.parse_args(argv)

    manifest_rows = read_manifest(args.manifest)
    rows = build_rows(manifest_rows, read_works_csv(args.data_path))
    write_works_csv(rows, args.data_path)

    verified = sum(1 for row in rows if row["year_status"] == "verified")
    print(f"Imported {len(rows)} works from {args.manifest} into {args.data_path}")
    print(f"{verified} keep a curated year; {len(rows) - verified} stay pending until year_curation.csv covers them.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
