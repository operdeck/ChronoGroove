# Music decks: adding a Spotify playlist

Music decks are registered in `chrono_groove/catalog.py` with kind `music` and load `data/<deck-id>/works.csv`. The bundled NPO Klassiek Top 400 uses the classical catalog workflow ([year curation](year-curation.md)); any other public Spotify playlist can be bootstrapped with `scripts/import_spotify_playlist.py`. The newest example is **Death Metal Top 100**.

## Two import paths, one manifest

Both importers write the shared `works.csv` schema from `scripts/works_manifest.py`, so the app never needs to know which importer produced a deck. They answer different questions, and neither replaces the other:

- `scripts/import_npo_top400.py` is a **ranked-source adapter**. It scrapes a ranked works list (composer + work title), keeps already curated `period`, `genre`, and `fact`, and seeds estimated years. Those rows stay unplayable until `year_curation.csv` supplies source-backed composition or premiere years. Use this path for classical repertoire where the work, not the recording, is the card.
- `scripts/import_spotify_playlist.py` is a **playlist importer**. It reads tracks and release metadata, so it can produce playable cards for any public playlist where the release year is the right anchor. It cannot recover a work-level ranking or composition years.

A new ranked site or catalog needs a small adapter that emits the shared manifest; do not bend either importer to cover the other's source shape.

## Add a playlist deck

```bash
uv run python scripts/import_spotify_playlist.py \
  --playlist-url "https://open.spotify.com/playlist/<playlist-id>" \
  --genre "Death metal"
```

The importer needs no Spotify credentials:

1. Reads the public embed page for the playlist title and ordered tracks.
2. Reads each public track page for artist, album, and Spotify's album year.
3. Looks up the original release group in MusicBrainz for a first-release date, which avoids reissue and deluxe-edition years.
4. Writes `data/<deck-id>/works.csv` plus a `playlist_tracks.json` snapshot so reruns are fast and reproducible.
5. Prints the playable/pending count and the deck id to register.

Use `--deck-id` to pin a directory name, `--genre` for the card genre label (required), `--refresh` to refetch track metadata, and `--mb-delay` to be gentler on MusicBrainz.

## Year rules

Placement uses the year only, so the year anchor must be the same thing players are guessing.

- `year_basis` is `release` for playlist decks. The classical catalog uses `composition` or `premiere` instead.
- When MusicBrainz has a release-group match, `year_source` points at it and `year_note` says "First released on …".
- For an album without a reissue marker, Spotify's album year is used when MusicBrainz has no match.
- If Spotify lists the track on a reissue or remaster and MusicBrainz has no match, the row is written as `year_status=pending` and excluded from the game until someone curates it. Never let a reissue year become the card's answer.

All rows stay in `works.csv` so pending cards are visible, but `catalog.load_deck()` and the QRSong export only take `year_status=verified` rows with a direct Spotify track.

## Register the deck

Add one entry to `catalog.DECKS`:

```python
DEATH_METAL_DECK_ID: Deck(
    "Death Metal Top 100",
    MUSIC_KIND,
    DATA_ROOT / DEATH_METAL_DECK_ID / "works.csv",
    "100 death metal tracks from the True Metal Playlists collection, anchored to first release.",
),
```

The Catalog picker, game deck binding, QRSong handoff download, card faces, scoring, and results pick it up without further changes.

Results and practice advice also come from the deck declaration: `item_noun="tracks"`, `category_fields=("period", "genre")`, and `display_fields=("composer", "period", "genre")`. For playlist decks the release decade is therefore the practice category. If a deck's period is constant, reorder `category_fields` so the advice field actually distinguishes its cards.

## Schema notes

`works.csv` uses the shared music schema. For non-classical decks:

- `composer` holds the credited artist or band.
- `period` holds the release decade (`1980s`, `1990s`, …) so the existing period filter and practice suggestions stay useful.
- `genre` is the label you passed to the importer.
- `spotify_recording` holds the album name shown under "Listen to".
- `year_note` records the release claim and its date.

## Limits and review

- The public embed page returns at most 100 tracks. For a longer playlist, split it or extend the importer with the Spotify API and credentials.
- MusicBrainz matching is heuristic: artist plus cleaned album title. Check the printed pending rows and spot-check matches before treating a new deck as release-quality.
- The runtime app never calls Spotify or MusicBrainz; it only reads the bundled CSV.
