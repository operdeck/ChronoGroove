"""Attach exact Spotify track IDs from a public playlist to a tracklist catalog."""

import argparse
import csv
from difflib import SequenceMatcher
import json
import re
import unicodedata
from pathlib import Path

if __package__:
    from .playlist_sources import SpotifyPlaylistSource
else:
    from playlist_sources import SpotifyPlaylistSource


ROOT = Path(__file__).parents[1]
TRACKLIST_DATA_DIR = ROOT / "data" / "npo_klassiek_top_400_2025"
DATA_PATH = TRACKLIST_DATA_DIR / "works.csv"
PLAYLIST_URL = "https://open.spotify.com/playlist/2xHnuckkKSSAskJ01Oh5sx"
SPOTIFY_SOURCE = SpotifyPlaylistSource()


def playlist_id(playlist_url: str) -> str:
    return SPOTIFY_SOURCE.parse_playlist(playlist_url).playlist_id


def fetch_tracks(playlist_url: str = PLAYLIST_URL) -> list[dict]:
    playlist = SPOTIFY_SOURCE.parse_playlist(playlist_url)
    tracks = [
        {"uri": f"spotify:track:{track.track_id}", "title": track.title, "subtitle": track.artists, "album": track.album}
        for track in SPOTIFY_SOURCE.fetch_tracks(playlist)
    ]
    if not tracks:
        raise RuntimeError("No Spotify tracks found in the configured playlist")
    return tracks


def normalize(value: str) -> str:
    value = re.sub(r"['’‘`´‐‑‒–—―]", " ", value)
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", value)).strip()


def extract_catalog_number_map(value: str) -> dict[str, set[str]]:
    numbers: dict[str, set[str]] = {}
    for catalog, number in re.findall(r"\b(bwv|kv|k|op|d|rv)\s*(\d+)\b", normalize(value)):
        catalog = "k" if catalog == "kv" else catalog
        numbers.setdefault(catalog, set()).add(number)
    return numbers


def extract_catalog_numbers(value: str) -> set[str]:
    return {
        f"{catalog} {number}"
        for catalog, numbers in extract_catalog_number_map(value).items()
        for number in numbers
    }


TITLE_ALIASES = {
    "mariavespers": ("vespro", "beata vergine"),
    "het zwanenmeer": ("swan lake",),
    "de notenkraker": ("nutcracker",),
    "die zauberflote": ("magic flute",),
    "libertango": ("libertango",),
    "toccata en fuga": ("toccata and fugue",),
    "interstellar": ("cornfield chase",),
    "inception": ("time",),
    "gladiator": ("now we are free",),
    "ouverture die hebriden": ("die hebriden", "the hebrides"),
    "all improvviso": ("ciaccona", "voglio una casa"),
}
TITLE_TOKEN_ALIASES = {
    "symfonie": ("symphony",),
    "pianoconcert": ("piano concerto",),
    "pianoconcerten": ("piano concertos",),
    "vioolconcert": ("violin concerto",),
    "vioolconcerten": ("violin concertos",),
    "celloconcert": ("cello concerto",),
    "trompetconcert": ("trumpet concerto",),
    "hoornconcert": ("horn concerto",),
    "strijkkwartet": ("string quartet",),
    "pianotrio": ("piano trio",),
    "vioolsonate": ("violin sonata",),
    "pianosonates": ("piano sonatas",),
    "klaviersonates": ("keyboard sonatas",),
    "orkestsuites": ("orchestral suites",),
    "ouverture": ("overture",),
    "fuga": ("fugue",),
    "concerten": ("concertos",),
}
COMPOSER_ALIASES = {
    "pjotr iljitsj tsjaikovski": ("pyotr ilyich tchaikovsky", "peter tchaikovsky"),
    "tsjaikovski": ("tchaikovsky", "pyotr ilyich tchaikovsky"),
    "dmitri sjostakovitsj": ("dmitri shostakovich", "dmitriy shostakovich"),
    "sjostakovitsj": ("shostakovich",),
    "nikolaj rimski korsakov": ("nikolai rimsky korsakov", "nikolay rimsky korsakov"),
    "rimski korsakov": ("rimsky korsakov",),
    "sergej rachmaninov": ("sergei rachmaninoff", "sergey rachmaninoff"),
    "rachmaninov": ("rachmaninoff",),
    "modest moessorgski": ("modest mussorgsky",),
    "sergej prokofjev": ("sergei prokofiev",),
    "sergej prokofjew": ("sergei prokofiev",),
    "prokofjev": ("prokofiev",),
    "prokofjew": ("prokofiev",),
}
GENERIC_TITLE_TOKENS = {
    "adagio",
    "allegro",
    "andante",
    "concert",
    "concerto",
    "major",
    "minor",
    "moderato",
    "nummer",
    "opus",
    "suite",
}
TRACK_OVERRIDES = {
    "084": {
        "uri": "spotify:track:5nnnoeboXoY57eZPDsPr4i",
        "title": "Toccata & Fugue in D Minor, BWV 565",
        "subtitle": "Johann Sebastian Bach, Simone Stella",
        "album": "",
        "source": "NPO Klassiek Top 400 2025 playlist, shared exact work match",
    },
    "088": {
        "uri": "spotify:track:4Ro3eHa5VBQTTulzDAJOYK",
        "title": "Der Tod und das Mädchen, D. 531 (Op. 7/3)",
        "subtitle": "Franz Schubert, Jessye Norman, Phillip Moll",
        "album": "",
        "source": "Spotify exact-work fallback; NPO playlist contains D.810 quartet",
    },
    "150": {
        "uri": "spotify:track:5nnnoeboXoY57eZPDsPr4i",
        "title": "Toccata & Fugue in D Minor, BWV 565",
        "subtitle": "Johann Sebastian Bach, Simone Stella",
        "album": "",
        "source": "NPO Klassiek Top 400 2025 playlist, shared exact work match",
    },
    "201": {
        "uri": "spotify:track:6Oh1khtruNhhaxYS9YeeX4",
        "title": "Nocturne 1: De maan roeit brandend langs 't wolkenrif, en 't bos is paars: vergiftigd.",
        "subtitle": "Mathilde Wantenaar",
        "album": "",
        "source": "Spotify composer fallback; exact Nachtmuziek recording unavailable",
    },
    "227": {
        "uri": "spotify:track:4GsLv2LgMwl6Qah84JsMgm",
        "title": "Schubert: Rondo in A Major, D. 951",
        "subtitle": "Franz Schubert, Aimi Kobayashi, Kyohei Sorita",
        "album": "",
        "source": "Spotify exact-work fallback; exact D.951 absent from NPO playlist",
    },
    "286": {
        "uri": "spotify:track:0JwPhK1bp0MRS9suvyPbon",
        "title": "Concerto for Violin and Oboe in C Minor, BWV 1060R: II. Adagio",
        "subtitle": "Johann Sebastian Bach, Janine Jansen, Ramon Ortega Quero",
        "album": "",
        "source": "NPO Klassiek Top 400 2025 playlist, shared exact work match",
    },
    "340": {
        "uri": "spotify:track:0JwPhK1bp0MRS9suvyPbon",
        "title": "Concerto for Violin and Oboe in C Minor, BWV 1060R: II. Adagio",
        "subtitle": "Johann Sebastian Bach, Janine Jansen, Ramon Ortega Quero",
        "album": "",
        "source": "NPO Klassiek Top 400 2025 playlist, shared exact work match",
    },
}


def matching_score(row: dict, track: dict) -> float:
    composer = normalize(row["composer"])
    composer_aliases = (composer, *COMPOSER_ALIASES.get(composer, ()))
    composer_tokens = [token for token in composer.split() if len(token) > 3]
    title = normalize(row["title"])
    title_tokens = {token for token in title.split() if len(token) > 3}
    translated_title_tokens = set(title_tokens)
    for token in title_tokens:
        for alias in TITLE_TOKEN_ALIASES.get(token, ()):
            translated_title_tokens.update(alias.split())
    aliases = tuple(alias for key, values in TITLE_ALIASES.items() if key in title for alias in values)
    subtitle = normalize(track.get("subtitle", ""))
    track_title = normalize(track.get("title", ""))
    track_album = normalize(track.get("album", ""))
    exact_composer = any(normalize(alias) in subtitle for alias in composer_aliases)
    composer_overlap = sum(token in subtitle for token in composer_tokens)
    distinctive_tokens = translated_title_tokens - GENERIC_TITLE_TOKENS
    title_overlap = len(distinctive_tokens.intersection(track_title.split()))
    album_overlap = len(distinctive_tokens.intersection(track_album.split()))
    alias_match = any(normalize(alias) in f"{track_title} {track_album}" for alias in aliases)
    track_identity = f"{track_title} {track_album}"
    catalog_numbers = extract_catalog_numbers(title)
    track_catalog_numbers = extract_catalog_numbers(track_identity)
    catalog_match = bool(catalog_numbers.intersection(track_catalog_numbers))
    catalog_map = extract_catalog_number_map(title)
    track_catalog_map = extract_catalog_number_map(track_identity)
    catalog_conflict = any(
        not catalog_map[catalog].intersection(track_catalog_map[catalog])
        for catalog in catalog_map.keys() & track_catalog_map.keys()
    )
    work_numbers = set(re.findall(r"(?:nr|no|number|symphony)\s*\.?\s*(\d+)", title))
    track_work_numbers = set(re.findall(r"(?:nr|no|number|symphony)\s*\.?\s*(\d+)", track_identity))
    work_number_match = bool(work_numbers.intersection(track_work_numbers))
    work_number_conflict = bool(work_numbers and track_work_numbers and not work_number_match)
    title_similarity = max(
        SequenceMatcher(None, title, track_title).ratio(),
        SequenceMatcher(None, title, track_album).ratio(),
    )
    return (
        (30 if exact_composer else 8 * composer_overlap)
        + 6 * title_overlap
        + 4 * album_overlap
        + (20 if alias_match else 0)
        + (18 if catalog_match else 0)
        - (30 if catalog_conflict else 0)
        + (20 if work_number_match else 0)
        - (24 if work_number_conflict else 0)
        + 8 * title_similarity
    )


def matching_track(row: dict, tracks: list[dict]) -> dict | None:
    candidates = [(matching_score(row, track), track) for track in tracks]
    candidates = [(score, track) for score, track in candidates if score >= 12]
    return max(candidates, key=lambda item: item[0])[1] if candidates else None


def matching_tracks_in_order(rows: list[dict], tracks: list[dict], max_tracks_per_work: int = 12) -> list[dict]:
    if len(tracks) < len(rows):
        raise ValueError(f"Playlist has {len(tracks)} tracks for {len(rows)} works")

    previous = [float("-inf")] * len(tracks)
    backtrack: list[list[int]] = []
    for row_index, row in enumerate(rows):
        current = [float("-inf")] * len(tracks)
        choices = [-1] * len(tracks)
        first_track = row_index
        last_track = len(tracks) - (len(rows) - row_index)
        for track_index in range(first_track, last_track + 1):
            score = matching_score(row, tracks[track_index])
            if row_index == 0:
                if track_index < max_tracks_per_work:
                    current[track_index] = score
                continue
            start = max(row_index - 1, track_index - max_tracks_per_work)
            candidates = previous[start:track_index]
            if not candidates:
                continue
            best_previous = max(range(start, track_index), key=previous.__getitem__)
            if previous[best_previous] != float("-inf"):
                current[track_index] = previous[best_previous] + score
                choices[track_index] = best_previous
        previous = current
        backtrack.append(choices)

    final_start = max(len(rows) - 1, len(tracks) - max_tracks_per_work)
    final_index = max(range(final_start, len(tracks)), key=previous.__getitem__)
    if previous[final_index] == float("-inf"):
        raise RuntimeError("Could not align every catalog work with the ordered playlist")
    indices = [final_index]
    for row_index in range(len(rows) - 1, 0, -1):
        indices.append(backtrack[row_index][indices[-1]])
    return [tracks[index] for index in reversed(indices)]


def matching_tracks_unique(rows: list[dict], tracks: list[dict]) -> list[dict]:
    if len(tracks) < len(rows):
        raise ValueError(f"Playlist has {len(tracks)} tracks for {len(rows)} works")

    candidates = [
        (matching_score(row, track), row_index, track_index)
        for row_index, row in enumerate(rows)
        for track_index, track in enumerate(tracks)
    ]
    candidates.sort(key=lambda candidate: (-candidate[0], candidate[1], candidate[2]))
    assignment = [-1] * len(rows)
    used_tracks = set()
    for _, row_index, track_index in candidates:
        if assignment[row_index] == -1 and track_index not in used_tracks:
            assignment[row_index] = track_index
            used_tracks.add(track_index)
            if len(used_tracks) == len(rows):
                break
    return [tracks[track_index] for track_index in assignment]


def apply_track_overrides(rows: list[dict], tracks: list[dict], *, enabled: bool = True) -> list[dict]:
    if not enabled:
        return tracks
    return [TRACK_OVERRIDES.get(row["id"], track) for row, track in zip(rows, tracks, strict=True)]


def main(playlist_url: str = PLAYLIST_URL, tracks_json: Path | None = None, data_path: Path = DATA_PATH) -> None:
    if tracks_json:
        with tracks_json.open(encoding="utf-8") as handle:
            tracks = json.load(handle)
    else:
        tracks = fetch_tracks(playlist_url)
    with data_path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    bundled_tracklist = data_path.resolve() == DATA_PATH.resolve()
    matched_tracks = apply_track_overrides(
        rows,
        matching_tracks_unique(rows, tracks),
        enabled=bundled_tracklist,
    )
    source_label = "NPO Klassiek Top 400 2025 playlist" if bundled_tracklist else "Spotify playlist"
    for row, track in zip(rows, matched_tracks, strict=True):
        track_id = track["uri"].rsplit(":", 1)[-1] if track else ""
        row["spotify_track_id"] = track_id
        row["spotify_source"] = track.get("source", f"{source_label}, unique title/composer match")
        row["spotify_recording"] = f"{track['subtitle']} - {track['title']}" if track else ""

    with data_path.open("w", newline="", encoding="utf-8") as handle:
        fieldnames = list(rows[0].keys())
        for field in ("spotify_track_id", "spotify_source", "spotify_recording"):
            if field not in fieldnames:
                fieldnames.append(field)
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"Attached {sum(bool(row['spotify_track_id']) for row in rows)} verified playlist matches; {sum(not row['spotify_track_id'] for row in rows)} remain pending")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Attach Spotify tracks from a public playlist.")
    parser.add_argument("--playlist-url", default=PLAYLIST_URL, help="Spotify playlist URL or spotify:playlist URI")
    parser.add_argument("--tracks-json", type=Path, help="Use a previously fetched playlist track snapshot")
    parser.add_argument(
        "--data-path",
        type=Path,
        default=DATA_PATH,
        help="Catalog works.csv to enrich (default: bundled NPO Klassiek Top 400 2025)",
    )
    arguments = parser.parse_args()
    main(arguments.playlist_url, arguments.tracks_json, arguments.data_path)