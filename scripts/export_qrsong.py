"""Export verified Spotify tracks in a QRSong-friendly handoff format."""

import argparse
import csv
from pathlib import Path


ROOT = Path(__file__).parents[1]
TRACKLIST_DATA_DIR = ROOT / "data" / "npo_klassiek_top_400_2025"
DATA_PATH = TRACKLIST_DATA_DIR / "works.csv"
DEFAULT_OUTPUT = ROOT / "exports" / "qrsong_tracks.csv"


def verified_tracks(data_path: Path = DATA_PATH) -> list[dict[str, str]]:
    with data_path.open(newline="", encoding="utf-8") as handle:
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


def write_export(output_path: Path = DEFAULT_OUTPUT, data_path: Path = DATA_PATH) -> int:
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
        "--data-path",
        type=Path,
        default=DATA_PATH,
        help="works.csv to export (default: bundled NPO Klassiek Top 400 2025)",
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args(argv)

    count = write_export(args.output, args.data_path)
    print(f"Exported {count} verified Spotify tracks from {args.data_path} to {args.output}")
    print("Create a public Spotify playlist from these track URLs, then paste that playlist URL into QRSong.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

