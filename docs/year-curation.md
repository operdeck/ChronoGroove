# Curating classical years

Classical decks use curated years: the card's year is the work's composition or premiere, not a recording's release date. The app never infers that date from a title, recording, or external service. Each verified work gets one final year from a source-backed manifest, and that year is what the game judges.

This workflow applies to every deck with `family=classical`. Popular-music decks use first-release years from playlist metadata ([music decks](music-decks.md)); news decks use event years ([news deck](news-deck.md)).

Unverified works stay `pending` and are excluded from the app, games, and QRSong export until their date and recording are sourced.

## Files per deck

- `data/<deck>/source_works.csv` — the committed source list (composer, title, period, genre, fact).
- `data/<deck>/year_curation.csv` — the reviewed year manifest.
- `data/<deck>/works.csv` — the app-facing catalog. Do not hand-edit `year`, `year_status`, `year_basis`, `year_source`, or `year_note`; apply the manifest instead.
- `scripts/import_works_manifest.py` — rebuilds pending rows from the source list while preserving curated years and Spotify links.
- `scripts/apply_year_curation.py` — validates the year manifest and writes it into `works.csv`.

The bundled NPO Klassiek Top 400 deck (`data/npo_klassiek_top_400_2025/`) is the reference example, and the scripts default to its paths when no arguments are given. Other classical decks pass `--data-path` and `--curation-path`.

The loader enforces the deck's `family`: a classical deck only accepts `composition` or `premiere` rows and rejects a release year.

## Manifest format

The CSV must have exactly these columns, in this order:

| Column | Meaning |
| --- | --- |
| `id` | The catalog work ID, matching `works.csv` (for example `001`). |
| `year` | The final four-digit year, between 1400 and 2100. |
| `year_basis` | `composition` or `premiere`, matching the deck's allowed bases. |
| `source_url` | An HTTPS source that supports the year. |
| `source_note` | A short note explaining why the source applies to this work and the selected recording. |

Example:

```csv
id,year,year_basis,source_url,source_note
001,1727,premiere,https://en.wikipedia.org/wiki/St_Matthew_Passion,First performed on Good Friday 11 April 1727 in Leipzig; the selected aria belongs to BWV 244.
```

When a work has several plausible dates, choose the single final composition or premiere year used by the card and explain the choice in `source_note`. Do not put a range in `year`. Keep one row per work, do not duplicate IDs, and do not add IDs that are missing from the catalog. The catalog may list the same work twice with different recordings; both rows still need their own entry.

## Apply curated dates

For the bundled NPO deck:

```bash
uv run python scripts/apply_year_curation.py
```

For any other classical deck:

```bash
uv run python scripts/apply_year_curation.py \
  --data-path data/<deck>/works.csv \
  --curation-path data/<deck>/year_curation.csv \
  --allowed-bases composition,premiere
```

The script:

1. Rejects malformed rows, duplicate IDs, years outside 1400–2100, bases the deck does not allow, non-HTTPS sources, missing notes, and IDs that are not in the catalog.
2. Marks matching works `verified` and copies the year, basis, source URL, and note into `works.csv`.
3. Marks works without a manifest row `pending`, clearing their year fields.

Run the tests after applying a change:

```bash
uv run pytest
```

## Full classical workflow

1. Author `data/<deck>/source_works.csv` with `source_rank,composer,title,period,genre,fact`.
2. Build pending rows: `scripts/import_works_manifest.py --manifest ... --data-path ...`.
3. Curate years in `year_curation.csv`.
4. Apply them: `scripts/apply_year_curation.py --data-path ... --curation-path ... --allowed-bases composition,premiere`.
5. Attach Spotify tracks: `scripts/enrich_spotify_playlist.py --data-path ... --playlist-url ...`.
6. Register the deck with `family=FAMILY_CLASSICAL`, `year_bases=("composition", "premiere")`.

Automatic Wikidata year inference is retired. `scripts/enrich_years_wikidata.py` is intentionally disabled; curate source-backed dates in the manifest and apply them with `scripts/apply_year_curation.py` instead.

Recording links are curated separately with the Spotify playlist workflow (`scripts/enrich_spotify_playlist.py`). Shared game code only checks each row's `playable` flag: a classical card needs a verified year and a Spotify track ID, while other decks define their own playability.
