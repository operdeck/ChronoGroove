"""Export a music deck's verified Spotify tracks in a QRSong-friendly handoff format."""

import argparse
import csv
import sys
from pathlib import Path


ROOT = Path(__file__).parents[1]
if str(ROOT) not in sys.path:  # keep `uv run python scripts/...` working
    sys.path.insert(0, str(ROOT))

from chrono_groove.catalog import DECKS, DEFAULT_DECK_ID  # noqa: E402


EXPORT_DIR = ROOT / "exports"


def deck_data_path(deck_id: str = DEFAULT_DECK_ID) -> Path:
    """Resolve a registered music deck's works.csv."""
    try:
        deck = DECKS[deck_id]
    except KeyError as error:
        raise ValueError(f"Unsupported deck: {deck_id}") from error
    if not deck.is_music:
        raise ValueError(f"Deck '{deck.label}' has no Spotify tracks to export")
    return deck.path


def default_output_path(deck_id: str = DEFAULT_DECK_ID) -> Path:
    """Give every deck its own export file so one deck never overwrites another."""
    return EXPORT_DIR / f"qrsong_{deck_id}.csv"


def verified_tracks(data_path: Path | None = None) -> list[dict[str, str]]:
    path = data_path or deck_data_path()
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    output = []
    for row in rows:
        track_id = row.get("spotify_track_id", "")
        if not track_id or row.get("year_status") != "verified":
            continue
        output.append(
            {
                "rank": row["source_rank"],
                "composer": row["composer"],
                "title": row["title"],
                "year": row["year"],
                "spotify_url": f"https://open.spotify.com/track/{track_id}",
                "spotify_track_id": track_id,
                "recording": row.get("spotify_recording", ""),
            }
        )
    return output


def write_export(output_path: Path, data_path: Path | None = None) -> int:
    rows = verified_tracks(data_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0].keys() if rows else ["rank", "composer", "title", "year", "spotify_url", "spotify_track_id", "recording"], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export a music deck's verified Spotify tracks for QRSong.")
    parser.add_argument(
        "--deck-id",
        default=DEFAULT_DECK_ID,
        help=f"registered music deck to export (default: {DEFAULT_DECK_ID})",
    )
    parser.add_argument(
        "--data-path",
        type=Path,
        help="works.csv to export instead of the registered deck's path",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="CSV to write (default: exports/qrsong_<deck-id>.csv)",
    )
    args = parser.parse_args(argv)

    try:
        data_path = args.data_path or deck_data_path(args.deck_id)
    except ValueError as error:
        parser.error(str(error))

    output_path = args.output or default_output_path(args.deck_id)
    count = write_export(output_path, data_path)
    print(f"Exported {count} verified Spotify tracks from {data_path} to {output_path}")
    print("Create a public Spotify playlist from these track URLs, then paste that playlist URL into QRSong.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

