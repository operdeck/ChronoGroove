# Year curation workflow

Card years are curated at design time. The app never infers a date from a title, recording, or external service. Each verified work has one final composition or premiere year in the catalog, and that year is the value used to judge its position in the timeline game.

Unverified works stay `pending` and are excluded from the app, games, and QRSong export until their date and recording are sourced.

## Files

- `data/npo_klassiek_top_400_2025/source_works.csv` — the committed classical source list (composer, title, period, genre, fact).
- `data/npo_klassiek_top_400_2025/year_curation.csv` — the reviewed source manifest.
- `data/npo_klassiek_top_400_2025/works.csv` — the app-facing catalog. Do not hand-edit `year`, `year_status`, `year_basis`, `year_source`, or `year_note` here; apply the manifest instead.
- `scripts/import_works_manifest.py` — rebuilds pending rows from the source list while preserving curated years and Spotify links.
- `scripts/apply_year_curation.py` — validates the curation manifest and writes the curated values into `works.csv`.
- `tests/test_catalog.py` — verifies that curation entries are source-backed and that the catalog matches the manifest.

The bundled NPO Klassiek Top 400 deck is `family=classical`, so every verified card must use `composition` or `premiere`; the loader rejects a release-year row.

## Manifest format

The CSV must have exactly these columns, in this order:

| Column | Meaning |
| --- | --- |
| `id` | The catalog work ID, matching `works.csv` (for example `001`). |
| `year` | The final four-digit year, between 1400 and 2100. |
| `year_basis` | Either `composition` or `premiere`. |
| `source_url` | An HTTPS source that supports the year. |
| `source_note` | A short note explaining why the source applies to this work and the selected recording. |

Example:

```csv
id,year,year_basis,source_url,source_note
001,1727,premiere,https://en.wikipedia.org/wiki/St_Matthew_Passion,First performed on Good Friday 11 April 1727 in Leipzig; the selected aria belongs to BWV 244.
```

When a work has several plausible dates, choose the single final composition or premiere year used by the card and explain the choice in `source_note`. Do not put a range in `year`. Keep one row per work, do not duplicate IDs, and do not add IDs that are missing from the catalog.

## Apply curated dates

From the repository root:

```bash
uv run python scripts/apply_year_curation.py
```

The script:

1. Rejects malformed rows, duplicate IDs, non-HTTPS sources, missing notes, and IDs that are not in the catalog.
2. Marks matching works `verified` and copies the year, basis, source URL, and note into `works.csv`.
3. Marks works without a manifest row `pending`, clearing their year fields.

Run the tests after applying a change:

```bash
uv run pytest
```

Automatic Wikidata year inference is retired. `scripts/enrich_years_wikidata.py` is intentionally disabled; curate source-backed dates in the manifest and apply them with `scripts/apply_year_curation.py` instead.

Recording links are curated separately with the Spotify playlist workflow (`scripts/enrich_spotify_playlist.py`). A music card is playable only when its year is verified and it has a Spotify track ID. Other decks define their own playability: the news deck requires a verified review status and a valid year, and shared game code only checks each row's `playable` flag.
