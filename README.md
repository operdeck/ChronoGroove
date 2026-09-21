# Chrono Groove

A small Python project for curating classical-music timeline cards inspired by music guessing games.

## Run the catalog

```bash
uv sync
uv run streamlit run app.py
```

The first catalog is a curated starter canon rather than a definitive ranking. It is intentionally broad across eras and forms. Spotify links currently open a precise search query; track-specific Spotify Codes should only be generated after we choose an exact recording. Qobuz links use the same search query and can later be pinned to a specific album or recording.

## Project shape

- `data/works.csv`: curated work-level metadata and short card facts
- `app.py`: interim catalog browser
- `tests/`: data-quality checks

Next steps are to select canonical recordings, enrich each row with a Spotify track URI and Qobuz URL, then add printable front/back card layouts.
