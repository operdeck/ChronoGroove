---
applyTo: "**/*.py"
---

# Python Boundaries
- ALWAYS update relevant project documentation and agent instructions in the same change when code changes documented behavior, ownership, or workflows.

- Keep game rules and state transitions in Python; the React component may handle drag interaction and local revealed-card flips, but only proposes insertion positions to Python.
- Keep attempt history and reveal outcomes in `game.py`; keep live-score, results, and practice-copy rendering in `game_ui.py`.
- Keep deck registration in `catalog.py` and the typed news schema and validation in `news.py`. Shared game rows must expose `id`, `year`, `kind`, `playable`, and a display title; do not require Spotify fields outside music decks.
- `catalog.load_deck()` must fail with a clear `ValueError` for an unknown, missing, unreadable, empty, or unverified deck, and that contract stays tested.
- Drive results and practice advice from the deck's `item_noun`, `category_fields`, and `display_fields` rather than hard-coding music or news field names in `game_ui.py`.
- Parameterize data scripts with `--data-path`/`--curation-path`/`--playlist-url`/`--deck-id`; never hard-code one deck's paths, card ids, labels, or Spotify overrides in shared code. Deck-specific reviewed matches belong in `data/<deck_id>/spotify_overrides.json`.
- Declare each deck's `family` (`news`, `classical`, `popular`) and allowed `year_bases`; loaders reject a playable card whose basis does not match. Classical decks get years from `year_curation.csv`, popular decks from first release.
- Keep the app game-only and read/groom at design time: player flags live in `data/card_flags.csv`, open flags exclude cards from games, and `scripts/review_card_flags.py` clears them after grooming. Do not add browsing or grooming screens.
- Keep playlist ingestion and matching in `scripts/`; app-facing catalog operations belong in `chrono_groove/`.
- Read `GAME_RULES.md` before changing game behavior and add focused tests for rule changes.
- Use `uv` for dependency management and run `uv run pytest` for Python changes.