# Music decks: classical and popular

Music decks load `data/<deck-id>/works.csv` and declare a **family** in `chrono_groove/catalog.py`:

- `classical` — the year means composition or premiere, so years are curated;
- `popular` — the year means first release, so playlist metadata can supply it.

The deck also declares its allowed `year_bases`; `catalog.load_deck()` rejects a playable card whose basis does not match, so a release year can never silently enter a classical deck (or a composition year a popular one).

## Two source paths, one manifest per deck

Both paths write the shared `works.csv` schema from `scripts/works_manifest.py`:

- **Classical**: a committed `data/<deck-id>/source_works.csv` lists composer, title, period, genre, and fact. `scripts/import_works_manifest.py` turns it into catalog rows, preserving any curated years and Spotify links; `year_curation.csv` then supplies source-backed composition or premiere years. The source list is data, not a scraper.
- **Popular**: `scripts/import_spotify_playlist.py` reads a public playlist and resolves first-release years through MusicBrainz, with a Spotify album-year fallback for non-reissue albums.

Adding another classical list means authoring a manifest and curation file, not writing a scraper. Ranking from an external chart is deliberately not part of the schema; `source_rank` only keeps stable ids and display order.

## Add a classical list

1. Create `data/<deck-id>/source_works.csv` with `source_rank,composer,title,period,genre,fact`.
2. Build pending catalog rows: `uv run python scripts/import_works_manifest.py --manifest data/<deck-id>/source_works.csv --data-path data/<deck-id>/works.csv`.
3. Curate years in `data/<deck-id>/year_curation.csv` and apply them with `scripts/apply_year_curation.py --data-path data/<deck-id>/works.csv --curation-path data/<deck-id>/year_curation.csv --allowed-bases composition,premiere` (see [year curation](year-curation.md)).
4. Attach Spotify tracks with `scripts/enrich_spotify_playlist.py --data-path ... --playlist-url ...`.
5. Register the deck with `family=FAMILY_CLASSICAL` and `year_bases=("composition", "premiere")`.

The bundled NPO Klassiek catalog is exactly this workflow: `source_works.csv` plus `year_curation.csv` reproduce the current `works.csv` field for field.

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

Placement uses the year only, so the year anchor must be the same thing players are guessing. The deck family decides what that is:

| Family | Year basis | Source of truth |
| --- | --- | --- |
| `classical` | `composition` or `premiere` | `year_curation.csv`, one source-backed entry per work |
| `popular` | `release` | MusicBrainz release group first-release date, Spotify album year only for non-reissue albums |
| `news` | `event` | the cited event source and `date_basis` |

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
    FAMILY_POPULAR,
    "100 death metal tracks from the True Metal Playlists collection, anchored to first release.",
    item_noun="tracks",
    category_fields=("period", "genre"),
    display_fields=("composer", "period", "genre"),
    year_bases=("release",),
),
```

The setup page deck tiles, game deck binding, QRSong export script, scoring, and results pick it up without further changes.

Results and practice advice also come from the deck declaration: `item_noun="tracks"`, `category_fields=("period", "genre")`, and `display_fields=("composer", "period", "genre")`. For playlist decks the release decade is therefore the practice category. If a deck's period is constant, reorder `category_fields` so the advice field actually distinguishes its cards.

## Exact-match overrides

Playlist matching is heuristic, so a deck can pin reviewed exact tracks in `data/<deck-id>/spotify_overrides.json`:

```json
{
  "084": {
    "uri": "spotify:track:5nnnoeboXoY57eZPDsPr4i",
    "title": "Toccata & Fugue in D Minor, BWV 565",
    "subtitle": "Johann Sebastian Bach, Simone Stella",
    "album": "",
    "source": "NPO Klassiek Top 400 2025 playlist, shared exact work match"
  }
}
```

`scripts/enrich_spotify_playlist.py` reads the file from the directory of the `--data-path` it enriches; a deck without the file uses title/composer matching only. Every entry needs a `spotify:track:` URI, and the loader rejects anything else so a typo cannot silently unlink a card. Keep the deck's reviewed tracks here rather than in script code.

## Card artwork

A revealed card may show one optional illustration of its credited artist or composer. Curation lives in `data/<deck-id>/artwork.csv`, keyed by the catalog's card id:

```csv
id,image,alt,credit,source_url
84,artwork/bach-portrait.jpg,"Portrait of Johann Sebastian Bach by Elias Gottlob Haussmann","Elias Gottlob Haussmann (1746), public domain, via Wikimedia Commons",https://commons.wikimedia.org/wiki/File:Johann_Sebastian_Bach.jpg
```

- `image` is a path inside `data/<deck-id>/`; `alt`, `credit`, and `source_url` are required on every row.
- Keep the optimized file next to the sidecar under `data/<deck-id>/artwork/`: a square thumbnail crop (roughly 240×240), JPEG/PNG/WebP, roughly 7–21 kB.
- The classical deck illustrates the **credited composer**: one portrait per composer, reused by every card of that composer (383 of its 400 works are covered by 134 portraits). Playlist decks name each track's artist or composer, so their sample illustrates the artist.
- The sidecar is separate from `works.csv` on purpose, so re-running an importer, year curation, or enrichment cannot erase curated artwork.
- The app never fetches or hotlinks an image. `catalog.load_deck()` inlines each file as a data URL, and only the revealed card face renders it.
- The component draws the thumbnail as a small overlay in the card's top-right corner, beside the year. It therefore takes no room from the year, title, note, recording line, or Spotify Code; cards narrower than 600px stay text-only because a corner thumbnail would cover the year there. News cards have more free space and no Spotify Code, so there the same image is drawn as a full-width banner above the meta line instead. The credit is printed on the image itself (with the full text in the image's tooltip) and `source_url` keeps the full provenance.
- A row that names a local file that does not exist fails the deck load with a clear `ValueError`; a card without a row stays text-only.
- Prefer public-domain files, and record the licence in `credit` and the source page in `source_url` for anything else. A music deck ships a small sample rather than illustrating every card; the news deck is illustrated as far as free licences allow (see [news deck](news-deck.md#card-artwork)).

## QRSong export

```bash
uv run python scripts/export_qrsong.py --deck-id death_metal_top_100
```

The script resolves the deck from `chrono_groove/catalog.py`, exports only `year_status=verified` rows with a direct Spotify track, and writes `exports/qrsong_<deck-id>.csv`, so one deck never overwrites another's handoff. It writes exactly one row per recording: when a deck lists the same recording on two cards, only the earlier rank is exported and the script prints the skipped rank with the rank that already owns that track. Both cards stay in the deck, because the source chart may legitimately place a work twice; only the handoff needs distinct tracks, since a repeated track cannot identify two cards in QRSong. Pass `--data-path` or `--output` for a one-off file or a different catalogue path.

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
