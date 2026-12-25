---
applyTo: "{data/**,scripts/**,chrono_groove/catalog.py}"
---

# Catalog and deck data

Deck setup, playlist import, and Spotify enrichment are **design-time, agent-led**
activities. They use `scripts/` and committed data. The running app never calls Spotify,
MusicBrainz, or any other network service, and never reads credentials.

- ALWAYS update `AGENTS.md`, `ARCHITECTURE.md`, `README.md`, `docs/`, and this guidance in the same change when deck data or scripts change.
- Keep one directory per deck: `data/<deck_id>/` with `works.csv` as the app-facing catalog. Classical decks add `source_works.csv` and `year_curation.csv`; playlist decks add `playlist_tracks.json`.
- Keep deck-specific reviewed exact matches in `data/<deck_id>/spotify_overrides.json`. Never embed one deck's card ids, override tracks, labels, or source notes in `scripts/`; only the bundled NPO Klassiek defaults may name a specific deck.
- Parameterize scripts through `--data-path`, `--curation-path`, `--playlist-url`, and `--deck-id`. A script must work for any registered deck without code edits.
- Never infer or guess a year. Classical years come from `year_curation.csv` with an HTTPS source and note; popular years come from a MusicBrainz first release, and unmatched reissue rows stay `pending`. A pending row never becomes playable.
- Preserve source order and provenance in `source_rank`, `spotify_source`, `year_source`, and `year_note`. Report enrichment and match counts whenever you run an importer or enricher.
- Review the data diff before committing: enrichment rewrites `works.csv`, so confirm that only the intended deck changed.
- Never commit `.spotify_credentials.json`, API keys, or tokens; keep them in ignored local configuration or environment variables.
- Keep curated card artwork in `data/<deck_id>/artwork.csv` plus the optimized files in `data/<deck_id>/artwork/`, never inside `works.csv`/`events.csv` or in script code. Every row needs `alt`, `credit`, and a `source_url`, and its local file must exist; the loader inlines it and fails loudly when it does not.
- `chrono_groove/catalog.py` must fail with a clear `ValueError` for an unknown, missing, unreadable, empty, or unverified deck. Keep that contract tested.

## End-to-end workflow for a new deck

1. Confirm the deck id, label, playlist URL or source page, and its provenance and rights.
2. Create `data/<deck_id>/` and register the deck in `chrono_groove/catalog.py` with its `family`, `year_bases`, `item_noun`, `category_fields`, and `display_fields`.
3. Import the source rows while preserving source order: `scripts/import_spotify_playlist.py` for a public playlist, `scripts/import_works_manifest.py` for a committed classical list.
4. Curate classical years in `year_curation.csv`, then apply them with `scripts/apply_year_curation.py --data-path data/<deck_id>/works.csv --curation-path data/<deck_id>/year_curation.csv --allowed-bases composition,premiere`.
5. Enrich tracks with `scripts/enrich_spotify_playlist.py --data-path data/<deck_id>/works.csv --playlist-url <url>`, review the exact matches, and record only reviewed exceptions in `spotify_overrides.json`. Use `scripts/enrich_spotify_api.py` only for rows that remain unresolved.
6. Run `uv run pytest`, then the app: check that the deck appears as its own tile on the setup page, a game starts and restarts on the same deck, and `scripts/export_qrsong.py --deck-id <deck_id>` writes `exports/qrsong_<deck_id>.csv`.
7. Update `README.md`, `docs/music-decks.md` or `docs/year-curation.md`, and this guidance in the same change.
