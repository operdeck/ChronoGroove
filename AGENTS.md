# Project Guidelines

## Start Here

- Read [ARCHITECTURE.md](ARCHITECTURE.md) before changing app structure or game flow.
- Read [GAME_RULES.md](GAME_RULES.md) before changing game behavior. Update it when product rules change; do not infer unresolved behavior in code.
- Keep the existing Streamlit app as the product UI unless the user changes that direction.

## Architecture Boundaries

- `scripts/` owns catalog import, playlist grooming, source adapters, data enrichment, news candidate staging, and news deck publication.
- `chrono_groove/catalog.py` owns deck registration plus app-facing loading, filtering, and export preparation. `chrono_groove/news.py` owns the typed news schema, validation, and coverage summaries.
- `chrono_groove/cards.py` owns the link and QR helpers used by game cards; `chrono_groove/ui.py` owns the game-only Streamlit shell. `chrono_groove/flags.py` owns player-reported card flags.
- Game rules and state belong in Python under `chrono_groove/`. Python is authoritative for turn progression, placement validation, scoring, and wins.
- `chrono_groove/timeline_component/` owns the interactive timeline surface, including local flips between revealed card details and QR codes. It may return a proposed insertion index to Python; it must not decide whether a move is correct.
- Keep the built timeline component in `chrono_groove/timeline_component/build/` so the Streamlit app can run without Node.js.

## Build and Test

- Python dependencies: `uv sync`
- Python lint: `uv run ruff check .` (rules live in `pyproject.toml`; E501 stays off because curated facts and Dutch card text run long)
- Python tests: `uv run pytest`
- Run the app: `uv run streamlit run app.py`
- Build the drag component: `cd chrono_groove/timeline_component && npm ci && npm run build`
- Test the drag component's placement logic: `cd chrono_groove/timeline_component && npm test`
- Refresh the news deck: `uv run python scripts/import_news_candidates.py && uv run python scripts/publish_news_deck.py --accept-unreviewed` (drop the flag once the review gate closes)
- Audit news sources and reveal links: `uv run python scripts/verify_news_deck.py`; fix broken links or wrong years in `data/historie_1970_2026/review_overrides.csv`, then republish. The checked-in `source_check.csv` report must stay free of broken links.
- Import a public Spotify playlist as a popular-music deck: `uv run python scripts/import_spotify_playlist.py --playlist-url "<url>" --genre "<genre>"`; review the printed pending rows before treating the deck as release-quality. A checked-in `playlist_tracks.json` snapshot keeps reruns offline and reproducible.
- Rebuild a classical deck's pending rows from its committed list: `uv run python scripts/import_works_manifest.py --manifest data/<deck>/source_works.csv --data-path data/<deck>/works.csv`; curated years and Spotify links are preserved.
- Apply curated classical years: `uv run python scripts/apply_year_curation.py --data-path data/<deck>/works.csv --curation-path data/<deck>/year_curation.csv --allowed-bases composition,premiere` (defaults target the bundled NPO deck).
- Export a deck for QRSong: `uv run python scripts/export_qrsong.py --deck-id <deck-id>` writes `exports/qrsong_<deck-id>.csv`; pass `--data-path`/`--output` for a one-off path.
- Build the macOS app shortcut: `uv run python scripts/install_macos_app.py --force` (writes `~/Applications/Chrono Groove.app`; see `docs/macos-app.md`).
- Card flags: `uv run python scripts/review_card_flags.py` lists open player flags; clear a groomed card with `--clear DECK_ID:CARD_ID --resolution "..."`.
- Curate card illustrations in `data/<deck>/artwork.csv` (`id,image,alt,credit,source_url`) with the optimized file under `data/<deck>/artwork/`. Keep artwork out of generated catalogs so importers, year curation, and the news publisher cannot erase it; never fetch or hotlink an image at runtime; record the credit and source page for every entry; and let a reference to a missing local file fail the load with a clear `ValueError`. Artwork is optional and renders only on a revealed card.
- For drag or responsive UI changes, run the app and verify the interaction in a browser at desktop and mobile widths.
- CI (`.github/workflows/ci.yml`) runs `uv run pytest` and the timeline component rebuild check on every pull request and every push to `main`, so merges are always validated.

## Change Conventions
- The default branch is `main`. Use feature branches and open a pull request against `main`; do not commit directly to `main`. The configured GitHub remote is `origin` (`https://github.com/operdeck/ChronoGroove.git`).
- Commit each completed coherent change after its focused validation passes; do not defer finished work. Keep commits small and focused, group only related code, tests, documentation, and generated artifacts, and keep unrelated or pre-existing work out of the commit.
- Never commit `.spotify_credentials.json`, API keys, tokens, or other credentials. Keep credentials in ignored local configuration or environment variables.
- Resolve unclear gameplay behavior in `GAME_RULES.md` before encoding assumptions in code.
- Register a new card source as a `Deck` in `chrono_groove/catalog.py` and keep shared game code deck-agnostic: game rows expose `id`, `year`, `kind`, `playable`, and a display title. Never gate the shared game flow on Spotify fields; only rows a deck marks playable may enter a game. Declare `item_noun`, `category_fields`, and `display_fields` on the deck, and drive results and practice advice from those instead of deck-specific keys.
- Playlist setup and Spotify enrichment are design-time, agent-led tasks under `scripts/`: no runtime network or credential use in the app or tests, no inferred years, keep provenance, and review the data diff. Keep deck-specific reviewed exact matches in `data/<deck>/spotify_overrides.json`, never in shared scripts.
- For a popular-music playlist deck, generate `works.csv` with `scripts/import_spotify_playlist.py` instead of hand-writing rows. Keep the shared music schema, set `year_basis=release`, record a source in `year_source`, and leave unmatched reissue years as `pending` rather than guessing; then register the deck and document it. Classical repertoire uses a committed `source_works.csv` plus `scripts/import_works_manifest.py` and `year_curation.csv`. Both paths write the shared manifest in `scripts/works_manifest.py`; do not add a site scraper for a ranked chart.
- Declare every deck's `family` (`news`, `classical`, `popular`) and allowed `year_bases`; loaders reject a playable card whose year basis does not match the family, so composition years cannot leak into popular decks or release years into classical ones.
- Product copy uses "per deck" as a deliberate running pun on the owner's surname. Keep it where it reads naturally, never in a widget label, error message, or file path, and do not "fix" it away.
- Keep the app game-only: source browsing and card grooming are design-time activities. Player flags live in `data/card_flags.csv`; open flags exclude a card from new games and restarts, and grooming clears them with `scripts/review_card_flags.py`. Do not add a grooming UI.
- Edit news cards in `data/historie_1970_2026/candidates.csv` and republish with `scripts/publish_news_deck.py`; do not hand-edit the generated `events.csv`. Keep `review_status` honest, and use `--accept-unreviewed` only while the review gate documented in `docs/news-deck.md` is still open.
- Keep news card content Dutch: questions, event titles, backgrounds, and source titles stay in Dutch even though the Streamlit interface and code identifiers are English. Do not translate card data to match the UI.
- Automation may import candidates and propose metadata, but only human editorial review plus the independent model review may set a news card's `review_status` to `verified`. Never let a script or model claim that review happened.
- ALWAYS keep agent guidance and project documentation in sync with the code. When behavior, ownership, or workflows change, update the relevant `AGENTS.md`, `ARCHITECTURE.md`, `GAME_RULES.md`, `README.md`, `docs/`, and applicable `.github/instructions/` files in the same change. Remove stale planned or draft wording when behavior is implemented.
- Add focused tests for game rules and state transitions; keep browser-specific drag behavior in the component.
- Update `ARCHITECTURE.md` when ownership or module boundaries change.
- Keep dependency changes in the matching manifest and lockfile: `pyproject.toml`/`uv.lock` for Python and the component's `package.json`/`package-lock.json` for JavaScript.
- Do not add accounts, multiplayer networking, persistence, or other infrastructure without an explicit product requirement.