"""Attach exact Spotify track IDs from the published NPO Top 400 playlist."""

import argparse
import csv
import re
import unicodedata
from pathlib import Path

if __package__:
    from .playlist_sources import SpotifyPlaylistSource
else:
    from playlist_sources import SpotifyPlaylistSource


ROOT = Path(__file__).parents[1]
DATA_PATH = ROOT / "data" / "works.csv"
PLAYLIST_URL = "https://open.spotify.com/playlist/2xHnuckkKSSAskJ01Oh5sx"
SPOTIFY_SOURCE = SpotifyPlaylistSource()


def playlist_id(playlist_url: str) -> str:
    return SPOTIFY_SOURCE.parse_playlist(playlist_url).playlist_id


def fetch_tracks(playlist_url: str = PLAYLIST_URL) -> list[dict]:
    playlist = SPOTIFY_SOURCE.parse_playlist(playlist_url)
    tracks = [
        {"uri": f"spotify:track:{track.track_id}", "title": track.title, "subtitle": track.artists}
        for track in SPOTIFY_SOURCE.fetch_tracks(playlist)
    ]
    if not tracks:
        raise RuntimeError("No Spotify tracks found in the configured playlist")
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


def main(playlist_url: str = PLAYLIST_URL) -> None:
    tracks = fetch_tracks(playlist_url)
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
    parser = argparse.ArgumentParser(description="Attach Spotify tracks from a public playlist.")
    parser.add_argument("--playlist-url", default=PLAYLIST_URL, help="Spotify playlist URL or spotify:playlist URI")
    arguments = parser.parse_args()
    main(arguments.playlist_url)