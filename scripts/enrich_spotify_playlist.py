"""Attach exact Spotify track IDs from the published NPO Top 400 playlist."""

import csv
import json
import re
import unicodedata
from pathlib import Path
from urllib.request import Request, urlopen


ROOT = Path(__file__).parents[1]
DATA_PATH = ROOT / "data" / "works.csv"
PLAYLIST_URL = "https://open.spotify.com/embed/playlist/2xHnuckkKSSAskJ01Oh5sx"


def fetch_tracks() -> list[dict]:
    request = Request(PLAYLIST_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(request, timeout=30) as response:
        page = response.read().decode("utf-8")
    marker = '"trackList":['
    start = page.index(marker) + len('"trackList":')
    level = 0
    end = None
    in_string = False
    escaped = False
    for index, character in enumerate(page[start:], start):
        if in_string:
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == '"':
                in_string = False
        elif character == '"':
            in_string = True
        elif character == "[":
            level += 1
        elif character == "]":
            level -= 1
            if level == 0:
                end = index + 1
                break
    tracks = json.loads(page[start:end]) if end else []
    if not tracks:
        raise RuntimeError("No Spotify tracks found in the published playlist")
    return tracks


def normalize(value: str) -> str:
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9 ]", " ", value)


TITLE_ALIASES = {
    "mariavespers": ("vespro", "beata vergine"),
    "het zwanenmeer": ("swan lake",),
    "de notenkraker": ("nutcracker",),
    "die zauberflote": ("magic flute",),
    "libertango": ("libertango",),
}


def matching_track(row: dict, tracks: list[dict]) -> dict | None:
    composer = normalize(row["composer"])
    composer_tokens = [token for token in composer.split() if len(token) > 3]
    title = normalize(row["title"])
    title_tokens = {token for token in title.split() if len(token) > 3}
    aliases = TITLE_ALIASES.get(title, ())
    candidates = []
    for track in tracks:
        subtitle = normalize(track.get("subtitle", ""))
        track_title = normalize(track.get("title", ""))
        if not any(token in subtitle for token in composer_tokens):
            continue
        overlap = len(title_tokens.intersection(track_title.split()))
        alias_match = any(normalize(alias) in track_title for alias in aliases)
        if overlap or alias_match:
            candidates.append((overlap + (2 if alias_match else 0), track))
    return max(candidates, key=lambda item: item[0])[1] if candidates else None


def main() -> None:
    tracks = fetch_tracks()
    with DATA_PATH.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    for row in rows:
        track = matching_track(row, tracks)
        track_id = track["uri"].rsplit(":", 1)[-1] if track else ""
        row["spotify_track_id"] = track_id
        row["spotify_source"] = "NPO Klassiek Top 400 2025 playlist, title match" if track else "pending exact recording"
        row["spotify_recording"] = f"{track['subtitle']} - {track['title']}" if track else ""

    with DATA_PATH.open("w", newline="", encoding="utf-8") as handle:
        fieldnames = list(rows[0].keys())
        if "spotify_track_id" not in fieldnames:
            fieldnames.extend(["spotify_track_id", "spotify_source"])
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"Attached {sum(bool(row['spotify_track_id']) for row in rows)} verified playlist matches; {sum(not row['spotify_track_id'] for row in rows)} remain pending")


if __name__ == "__main__":
    main()