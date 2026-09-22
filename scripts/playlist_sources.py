"""Playlist-source abstractions used by catalog importers."""

import base64
from dataclasses import dataclass
import json
import os
import re
from typing import Protocol
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen


SPOTIFY_PLAYLIST_ID_PATTERN = re.compile(r"^[A-Za-z0-9]{22}$")
SPOTIFY_TOKEN_URL = "https://accounts.spotify.com/api/token"
SPOTIFY_PLAYLIST_ITEMS_URL = "https://api.spotify.com/v1/playlists/{playlist_id}/items?limit=100&market=NL"
SPOTIFY_CREDENTIALS_PATH = Path(__file__).parents[1] / ".spotify_credentials.json"


@dataclass(frozen=True)
class PlaylistReference:
    service: str
    playlist_id: str
    source_url: str


@dataclass(frozen=True)
class PlaylistTrack:
    service: str
    track_id: str
    title: str
    artists: str
    album: str = ""


class PlaylistSource(Protocol):
    service: str

    def parse_playlist(self, playlist_url: str) -> PlaylistReference: ...

    def track_url(self, track_id: str) -> str: ...

    def fetch_tracks(self, playlist: PlaylistReference) -> list[PlaylistTrack]: ...


class SpotifyPlaylistSource:
    service = "spotify"

    def parse_playlist(self, playlist_url: str) -> PlaylistReference:
        if playlist_url.startswith("spotify:playlist:"):
            playlist_id = playlist_url.removeprefix("spotify:playlist:")
        else:
            parsed = urlparse(playlist_url)
            parts = [part for part in parsed.path.split("/") if part]
            if parsed.netloc != "open.spotify.com":
                raise ValueError(f"Unsupported Spotify playlist URL: {playlist_url}")
            if parts[:1] == ["playlist"]:
                playlist_id = parts[1] if len(parts) == 2 else ""
            elif parts[:2] == ["embed", "playlist"]:
                playlist_id = parts[2] if len(parts) == 3 else ""
            else:
                playlist_id = ""
        if not SPOTIFY_PLAYLIST_ID_PATTERN.fullmatch(playlist_id):
            raise ValueError(f"Invalid Spotify playlist URL: {playlist_url}")
        return PlaylistReference("spotify", playlist_id, playlist_url)

    def track_url(self, track_id: str) -> str:
        return f"https://open.spotify.com/track/{track_id}"

    def fetch_tracks(self, playlist: PlaylistReference) -> list[PlaylistTrack]:
        token = self._access_token()
        next_url = SPOTIFY_PLAYLIST_ITEMS_URL.format(playlist_id=playlist.playlist_id)
        tracks = []
        while next_url:
            request = Request(next_url, headers={"Authorization": f"Bearer {token}"})
            with urlopen(request, timeout=30) as response:
                page = json.load(response)
            tracks.extend(self.tracks_from_api_page(page))
            next_url = page.get("next")
        if not tracks:
            raise RuntimeError("No playable Spotify tracks found in the configured playlist")
        return tracks

    @staticmethod
    def tracks_from_api_page(page: dict) -> list[PlaylistTrack]:
        tracks = []
        for entry in page.get("items", []):
            track = entry.get("item") or {}
            track_id = track.get("id")
            if track.get("type") != "track" or not track_id:
                continue
            artists = ", ".join(artist["name"] for artist in track.get("artists", []) if artist.get("name"))
            tracks.append(
                PlaylistTrack("spotify", track_id, track.get("name", ""), artists, track.get("album", {}).get("name", ""))
            )
        return tracks

    @staticmethod
    def _access_token() -> str:
        client_id, client_secret = spotify_credentials()
        if not client_id or not client_secret:
            raise RuntimeError(
                "Set SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET to retrieve all tracks from a Spotify playlist"
            )
        credentials = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
        request = Request(
            SPOTIFY_TOKEN_URL,
            data=b"grant_type=client_credentials",
            headers={"Authorization": f"Basic {credentials}", "Content-Type": "application/x-www-form-urlencoded"},
        )
        with urlopen(request, timeout=20) as response:
            return json.load(response)["access_token"]


SOURCES: tuple[PlaylistSource, ...] = (SpotifyPlaylistSource(),)


def spotify_credentials() -> tuple[str | None, str | None]:
    client_id = os.environ.get("SPOTIFY_CLIENT_ID")
    client_secret = os.environ.get("SPOTIFY_CLIENT_SECRET")
    if client_id and client_secret:
        return client_id, client_secret
    if SPOTIFY_CREDENTIALS_PATH.exists():
        with SPOTIFY_CREDENTIALS_PATH.open(encoding="utf-8") as handle:
            credentials = json.load(handle)
        return credentials.get("client_id"), credentials.get("client_secret")
    return client_id, client_secret


def source_for_playlist(playlist_url: str) -> tuple[PlaylistSource, PlaylistReference]:
    for source in SOURCES:
        try:
            return source, source.parse_playlist(playlist_url)
        except ValueError:
            continue
    raise ValueError(f"Unsupported playlist service: {playlist_url}")