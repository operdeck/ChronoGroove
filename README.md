# Chrono Groove

A small Python project for curating classical-music timeline cards inspired by music guessing games.

## Run the catalog

```bash
uv sync
uv run streamlit run app.py
```

The catalog is seeded from the Dutch NPO Klassiek Klassieke Top 400 2025, as published by [NPO Klassiek](https://www.npoklassiek.nl/thema/klassieke-top-400-lijst) and reproduced as a complete table by [Hitnoteringen](https://www.hitnoteringen.nl/hitlijsten/klassieke-top-400/2025). The importer is repeatable with `uv run python scripts/import_npo_top400.py`. Composition years are marked `exact` when they came from the original seed metadata and `estimated` otherwise; the source ranking is always retained.

Spotify links currently open a deterministic default search target. When a track-specific Spotify ID is added, the UI switches to a proprietary Spotify Code; until then it shows a normal Spotify QR fallback. Qobuz links use the same default search target and can later be pinned to a specific album or recording.

## Project shape

- `data/works.csv`: 400 ranked works with provenance, metadata, and short card facts
- `app.py`: interim catalog browser
- `scripts/import_npo_top400.py`: repeatable Dutch Top 400 importer
- `tests/`: data-quality checks

Next steps are to enrich each row with a canonical recording URI and Qobuz URL, using the review export to replace disliked defaults, then add printable front/back card layouts.
