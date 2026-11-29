"""Choose one Spotify track automatically for every unresolved work.

Requires SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET in the environment.
Spotify's search ranking supplies the default recording choice; playlist IDs
already present remain preferred.
"""

import argparse
import base64
import csv
import json
import os
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen


ROOT = Path(__file__).parents[1]
SPOTIFY_CREDENTIALS_PATH = ROOT / ".spotify_credentials.json"
TRACKLIST_DATA_DIR = ROOT / "data" / "npo_klassiek_top_400_2025"
DATA_PATH = TRACKLIST_DATA_DIR / "works.csv"
TOKEN_URL = "https://accounts.spotify.com/api/token"
SEARCH_URL = "https://api.spotify.com/v1/search"


def spotify_token() -> str:
    client_id = os.environ.get("SPOTIFY_CLIENT_ID")
    client_secret = os.environ.get("SPOTIFY_CLIENT_SECRET")
    if (not client_id or not client_secret) and SPOTIFY_CREDENTIALS_PATH.exists():
        with SPOTIFY_CREDENTIALS_PATH.open(encoding="utf-8") as handle:
            credentials_file = json.load(handle)
        client_id = credentials_file.get("client_id")
        client_secret = credentials_file.get("client_secret")
    if not client_id or not client_secret:
        raise RuntimeError("Set SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET before running this script")
    credentials = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
    request = Request(
        TOKEN_URL,
        data=b"grant_type=client_credentials",
        headers={"Authorization": f"Basic {credentials}", "Content-Type": "application/x-www-form-urlencoded"},
    )
    with urlopen(request, timeout=20) as response:
        return json.load(response)["access_token"]


def search_track(token: str, composer: str, title: str) -> dict | None:
    query = urlencode({"q": f'artist:"{composer}" track:"{title}"', "type": "track", "limit": 1, "market": "NL"})
    request = Request(f"{SEARCH_URL}?{query}", headers={"Authorization": f"Bearer {token}"})
    with urlopen(request, timeout=20) as response:
        items = json.load(response).get("tracks", {}).get("items", [])
    return items[0] if items else None


def main(data_path: Path = DATA_PATH) -> None:
    token = spotify_token()
    with data_path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    selected = 0
    for row in rows:
        if row.get("spotify_track_id"):
            continue
        track = search_track(token, row["composer"], row["title"])
        if track:
            row["spotify_track_id"] = track["id"]
            row["spotify_source"] = "Spotify API top search result"
            row["spotify_recording"] = f"{track['artists'][0]['name']} - {track['name']}"
            selected += 1

    with data_path.open("w", newline="", encoding="utf-8") as handle:
        fieldnames = list(rows[0].keys())
        for field in ("spotify_track_id", "spotify_source", "spotify_recording"):
            if field not in fieldnames:
                fieldnames.append(field)
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"Selected {selected} additional Spotify recordings")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fill missing Spotify track IDs through Spotify search.")
    parser.add_argument(
        "--data-path",
        type=Path,
        default=DATA_PATH,
        help="Catalog works.csv to enrich (default: bundled NPO Klassiek Top 400 2025)",
    )
    arguments = parser.parse_args()
    main(arguments.data_path)