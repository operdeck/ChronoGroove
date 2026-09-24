"""Export verified Spotify tracks in a QRSong-friendly handoff format."""

import csv
from pathlib import Path


ROOT = Path(__file__).parents[1]
TRACKLIST_DATA_DIR = ROOT / "data" / "npo_klassiek_top_400_2025"
DATA_PATH = TRACKLIST_DATA_DIR / "works.csv"
DEFAULT_OUTPUT = ROOT / "exports" / "qrsong_tracks.csv"


def verified_tracks() -> list[dict[str, str]]:
    with DATA_PATH.open(newline="", encoding="utf-8") as handle:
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


def write_export(output_path: Path = DEFAULT_OUTPUT) -> int:
    rows = verified_tracks()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0].keys() if rows else ["rank", "composer", "title", "year", "spotify_url", "spotify_track_id", "recording"], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


if __name__ == "__main__":
    count = write_export()
    print(f"Exported {count} verified Spotify tracks to {DEFAULT_OUTPUT}")
    print("Create a public Spotify playlist from these track URLs, then paste that playlist URL into QRSong.")
