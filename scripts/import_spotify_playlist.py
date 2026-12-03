"""Import any public Spotify playlist into a playable music deck manifest.

The playlist itself is read from the public embed page, and each track page's
metadata provides artist, album, and release year. The resulting works.csv uses
the same schema as the bundled classical catalog, with the album release year as
the card's year anchor.
"""

import argparse
import csv
import json
import re
import sys
import time
import unicodedata
from html import unescape
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen


ROOT = Path(__file__).parents[1]
DATA_ROOT = ROOT / "data"
USER_AGENT = "Mozilla/5.0 (compatible; ChronoGroove deck importer)"
MUSICBRAINZ_USER_AGENT = "ChronoGroove/0.1 (https://github.com/operdeck/ChronoGroove)"
SPOTIFY_ID = re.compile(r"^[A-Za-z0-9]{22}$")
NEXT_DATA = re.compile(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', re.S)
OG_DESCRIPTION = re.compile(r'<meta property="og:description" content="([^"]*)"')
TRACK_DESCRIPTION = re.compile(r"^(?P<artist>.+?) · (?P<album>.+?) · (?:Song|Single|Album) · (?P<year>\d{4})$")
REISSUE_MARKERS = (
    "reissue",
    "re-issue",
    "remaster",
)
CLEANUP_MARKERS = REISSUE_MARKERS + (
    "deluxe",
    "anniversary",
    "expanded",
    "special edition",
    "collector",
    "bonus track",
)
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


def playlist_id_from_url(value: str) -> str:
    """Accept a public playlist URL, embed URL, or Spotify playlist URI."""
    candidate = value.strip()
    if candidate.startswith("spotify:playlist:"):
        candidate = candidate.rsplit(":", 1)[-1]
    else:
        path = urlparse(candidate).path.rstrip("/")
        candidate = path.rsplit("/", 1)[-1]
    if not SPOTIFY_ID.match(candidate):
        raise ValueError(f"Not a Spotify playlist URL or URI: {value}")
    return candidate


def slug_from_label(label: str) -> str:
    """Turn a deck label into a stable data directory name."""
    slug = re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")
    if not slug:
        raise ValueError("A deck label must contain letters or digits")
    return slug


def _normalize_text(value: str) -> str:
    """Lowercase ASCII form used for album and artist comparisons."""
    decomposed = unicodedata.normalize("NFKD", value)
    ascii_text = "".join(character for character in decomposed if not unicodedata.combining(character))
    return re.sub(r"[^a-z0-9]+", " ", ascii_text.lower()).strip()


def is_reissue_album(album: str) -> bool:
    """Detect reissue-style album titles, whose Spotify year is not the first release."""
    lowered = album.lower()
    return any(marker in lowered for marker in REISSUE_MARKERS)


def clean_album_title(album: str) -> str:
    """Strip reissue and deluxe markers to recover the original album title."""

    def keep(match: re.Match) -> str:
        return "" if any(marker in match.group(0).lower() for marker in CLEANUP_MARKERS) else match.group(0)

    cleaned = re.sub(r"\s*[\(\[][^\)\]]*[\)\]]", keep, album)
    cleaned = re.sub(
        r"\s*[-\u2013\u2014]\s*(re-?issue|remaster(ed)?|deluxe( edition)?|expanded( edition)?|"
        r"special edition|anniversary( edition)?|collector'?s edition)\b.*$",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    return re.sub(r"\s+", " ", cleaned).strip(" -\u2013\u2014")


def fetch_html(url: str, *, attempts: int = 3, delay: float = 0.0) -> str:
    """Fetch a page with a small retry loop for transient failures."""
    last_error: Exception | None = None
    for attempt in range(attempts):
        if delay:
            time.sleep(delay)
        try:
            request = Request(url, headers={"User-Agent": USER_AGENT})
            with urlopen(request, timeout=30) as response:
                return response.read().decode("utf-8", "replace")
        except (HTTPError, URLError, TimeoutError) as error:
            last_error = error
            time.sleep(1 + attempt)
    raise RuntimeError(f"Could not fetch {url}: {last_error}") from last_error


def _walk_for_track_list(node):
    if isinstance(node, dict):
        if isinstance(node.get("trackList"), list):
            yield node
        for value in node.values():
            yield from _walk_for_track_list(value)
    elif isinstance(node, list):
        for value in node:
            yield from _walk_for_track_list(value)


def parse_playlist_entity(html: str) -> dict:
    """Extract the playlist title and ordered tracks from a Spotify embed page."""
    match = NEXT_DATA.search(html)
    if not match:
        raise ValueError("The playlist page did not expose Spotify embed data")
    entities = list(_walk_for_track_list(json.loads(match.group(1))))
    if not entities:
        raise ValueError("The playlist page contained no track list")
    entity = entities[0]
    tracks = []
    for position, track in enumerate(entity["trackList"], start=1):
        uri = str(track.get("uri", ""))
        title = str(track.get("title", "")).strip()
        artist = str(track.get("subtitle", "")).strip()
        track_id = uri.rsplit(":", 1)[-1] if uri.startswith("spotify:track:") else ""
        if not track_id or not title or not artist:
            continue
        if track.get("isPlayable") is False:
            continue
        tracks.append(
            {
                "position": position,
                "track_id": track_id,
                "title": unescape(title),
                "artist": unescape(artist),
            }
        )
    playlist_id = str(entity.get("uri", "")).rsplit(":", 1)[-1]
    return {
        "playlist_id": playlist_id,
        "title": str(entity.get("title") or entity.get("name") or "").strip(),
        "subtitle": str(entity.get("subtitle") or "").strip(),
        "tracks": tracks,
    }


def parse_track_metadata(html: str, track_id: str) -> dict:
    """Read artist, album, and release year from a public Spotify track page."""
    match = OG_DESCRIPTION.search(html)
    if not match:
        raise ValueError(f"Track page {track_id} did not expose an og:description")
    description = unescape(match.group(1)).strip()
    parsed = TRACK_DESCRIPTION.match(description)
    if not parsed:
        raise ValueError(f"Could not parse track metadata for {track_id}: {description!r}")
    return {
        "track_id": track_id,
        "artist": parsed["artist"].strip(),
        "album": parsed["album"].strip(),
        "year": int(parsed["year"]),
        "source_url": f"https://open.spotify.com/track/{track_id}",
    }


def decade_label(year: int) -> str:
    """Use the release decade as the card's period so catalog filters stay useful."""
    return f"{int(year) // 10 * 10}s"


def select_release_group(payload: dict, artist: str, album: str) -> dict | None:
    """Pick the best matching MusicBrainz release group for an artist and album."""
    target_artist = _normalize_text(artist)
    target_album = _normalize_text(album)
    if not target_artist or not target_album:
        return None
    target_tokens = set(target_artist.split())
    best = None
    for group in payload.get("release-groups", []):
        score = int(group.get("score") or 0)
        if score < 80:
            continue
        credit = " ".join(
            part.get("artist", {}).get("name", "") for part in group.get("artist-credit", [])
        )
        normalized_credit = _normalize_text(credit)
        artist_matches = (
            target_artist in normalized_credit
            or normalized_credit in target_artist
            or bool(target_tokens & set(normalized_credit.split()))
        )
        if not artist_matches:
            continue
        title = str(group.get("title") or "")
        normalized_title = _normalize_text(title)
        title_matches = (
            normalized_title == target_album
            or (len(normalized_title) > 3 and normalized_title in target_album)
            or (len(target_album) > 3 and target_album in normalized_title)
        )
        if not title_matches:
            continue
        date = str(group.get("first-release-date") or "")
        year_match = re.match(r"(\d{4})", date)
        if not year_match:
            continue
        candidate = {
            "title": title,
            "date": date,
            "year": int(year_match.group(1)),
            "score": score,
            "url": f"https://musicbrainz.org/release-group/{group['id']}",
        }
        key = (normalized_title == target_album, score, -candidate["year"])
        if best is None or key > best[0]:
            best = (key, candidate)
    return best[1] if best else None


def lookup_release_group(artist: str, album: str, *, delay: float) -> dict | None:
    """Query MusicBrainz for the original release group of a Spotify album."""
    safe_artist = artist.replace('"', "")
    safe_album = album.replace('"', "")
    query = f'artist:"{safe_artist}" AND releasegroup:"{safe_album}"'
    url = "https://musicbrainz.org/ws/2/release-group/?" + urlencode(
        {"query": query, "fmt": "json", "limit": "5"}
    )
    request = Request(url, headers={"User-Agent": MUSICBRAINZ_USER_AGENT})
    payload = None
    last_error: Exception | None = None
    for attempt in range(4):
        if delay:
            time.sleep(delay)
        try:
            with urlopen(request, timeout=30) as response:
                payload = json.loads(response.read().decode("utf-8"))
            break
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as error:
            last_error = error
            if isinstance(error, HTTPError) and error.code not in {429, 503}:
                break
            time.sleep(2 ** (attempt + 1))
    if payload is None:
        print(f"MusicBrainz lookup failed for {artist} - {album}: {last_error}")
        return None
    return select_release_group(payload, artist, album)


def resolve_release_year(spotify: dict, *, delay: float) -> dict:
    """Anchor the card to the first release, falling back to Spotify's album year."""
    original_album = clean_album_title(spotify["album"])
    match = lookup_release_group(spotify["artist"], original_album, delay=delay) if original_album else None
    if match:
        return {
            **spotify,
            "release_group": match,
            "year": match["year"],
            "year_source": match["url"],
            "year_note": f"First released on {match['title']} ({match['date']}).",
            "year_status": "verified",
        }
    if is_reissue_album(spotify["album"]):
        return {
            **spotify,
            "release_group": None,
            "year": spotify["year"],
            "year_source": spotify["source_url"],
            "year_note": (
                f"Spotify lists this track on the reissue {spotify['album']} ({spotify['year']}); "
                "no independent first-release match was found."
            ),
            "year_status": "pending",
        }
    return {
        **spotify,
        "release_group": None,
        "year": spotify["year"],
        "year_source": spotify["source_url"],
        "year_note": f"Released on {spotify['album']} ({spotify['year']}).",
        "year_status": "verified",
    }


def works_rows(
    playlist: dict,
    metadata_by_track: dict[str, dict],
    *,
    genre: str,
    playlist_url: str,
) -> list[dict]:
    """Build playable works.csv rows from playlist order and track metadata."""
    rows = []
    for track in playlist["tracks"]:
        metadata = metadata_by_track.get(track["track_id"])
        if metadata is None:
            raise ValueError(f"Missing release metadata for track {track['track_id']}")
        position = track["position"]
        year = int(metadata["year"])
        album = metadata["album"]
        artist = metadata["artist"] or track["artist"]
        rows.append(
            {
                "id": f"{position:03d}",
                "source_rank": position,
                "composer": artist,
                "year": year,
                "year_status": metadata["year_status"],
                "title": track["title"],
                "period": decade_label(year),
                "genre": genre,
                "fact": f"Track {position} in {playlist['title'] or playlist_url}.",
                "spotify_track_id": track["track_id"],
                "spotify_source": f"{playlist['title']} ({playlist['playlist_id']}), position {position}",
                "spotify_recording": album,
                "year_basis": "release",
                "year_source": metadata["year_source"],
                "year_note": metadata["year_note"],
            }
        )
    if not rows:
        raise ValueError("The playlist contained no playable tracks with metadata")
    return rows


def write_works_csv(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=WORKS_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)



def load_track_metadata(
    playlist: dict,
    *,
    cache_path: Path,
    refresh: bool,
    delay: float,
    mb_delay: float,
) -> dict[str, dict]:
    """Fetch per-track release metadata, reusing a cached snapshot by default."""
    cached: dict[str, dict] = {}
    if cache_path.exists() and not refresh:
        payload = json.loads(cache_path.read_text(encoding="utf-8"))
        if payload.get("playlist_id") == playlist["playlist_id"]:
            cached = {
                item["track_id"]: item
                for item in payload.get("tracks", [])
                if "year_status" in item and item["year_status"] == "verified"
            }
        else:
            print(f"Ignoring cache for another playlist: {cache_path}")

    metadata: dict[str, dict] = {}
    failures = []
    for track in playlist["tracks"]:
        track_id = track["track_id"]
        if track_id in cached:
            metadata[track_id] = cached[track_id]
            continue
        try:
            html = fetch_html(f"https://open.spotify.com/track/{track_id}", delay=delay)
            metadata[track_id] = resolve_release_year(parse_track_metadata(html, track_id), delay=mb_delay)
        except (RuntimeError, ValueError) as error:
            failures.append(f"{track_id} ({track['artist']} - {track['title']}): {error}")

    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(
        json.dumps(
            {
                "playlist_id": playlist["playlist_id"],
                "title": playlist["title"],
                "tracks": [
                    metadata[track["track_id"]]
                    for track in playlist["tracks"]
                    if track["track_id"] in metadata
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    if failures:
        raise ValueError("Could not read release metadata for:\n" + "\n".join(failures))
    return metadata


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Import a public Spotify playlist as a music deck.")
    parser.add_argument("--playlist-url", required=True, help="public Spotify playlist URL or spotify:playlist URI")
    parser.add_argument("--deck-id", help="data directory name (default: slug of the playlist title)")
    parser.add_argument("--genre", required=True, help="genre label stored on every card, e.g. 'Death metal'")
    parser.add_argument("--output", type=Path, help="works.csv path (default: data/<deck-id>/works.csv)")
    parser.add_argument("--cache", type=Path, help="track metadata snapshot (default: data/<deck-id>/playlist_tracks.json)")
    parser.add_argument("--refresh", action="store_true", help="ignore the cached snapshot and refetch track pages")
    parser.add_argument("--delay", type=float, default=0.2, help="seconds between track page requests")
    parser.add_argument("--mb-delay", type=float, default=1.5, help="seconds between MusicBrainz requests")
    args = parser.parse_args(argv)

    playlist_id = playlist_id_from_url(args.playlist_url)
    playlist = parse_playlist_entity(fetch_html(f"https://open.spotify.com/embed/playlist/{playlist_id}"))
    deck_id = args.deck_id or slug_from_label(playlist["title"] or playlist_id)
    output_path = args.output or DATA_ROOT / deck_id / "works.csv"
    cache_path = args.cache or DATA_ROOT / deck_id / "playlist_tracks.json"

    metadata = load_track_metadata(
        playlist,
        cache_path=cache_path,
        refresh=args.refresh,
        delay=args.delay,
        mb_delay=args.mb_delay,
    )
    rows = works_rows(playlist, metadata, genre=args.genre, playlist_url=args.playlist_url)
    write_works_csv(rows, output_path)

    years = [row["year"] for row in rows]
    playable = [row for row in rows if row["year_status"] == "verified"]
    print(f"Imported {len(rows)} tracks from {playlist['title']!r} into {output_path}")
    print(f"Years {min(years)}-{max(years)}; each card uses its first-release year as the year anchor.")
    print(f"{len(playable)} of {len(rows)} tracks have a verified first-release year.")
    for row in rows:
        if row["year_status"] != "verified":
            print(f"  pending: {row['id']} {row['composer']} - {row['title']}: {row['year_note']}")
    print(f"Register the deck in chrono_groove/catalog.py as '{deck_id}' before it appears in the app.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

