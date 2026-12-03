---
applyTo: "**/*.py"
---

# Python Boundaries
- ALWAYS update relevant project documentation and agent instructions in the same change when code changes documented behavior, ownership, or workflows.

- Keep game rules and state transitions in Python; the React component may handle drag interaction and local revealed-card flips, but only proposes insertion positions to Python.
- Keep attempt history and reveal outcomes in `game.py`; keep live-score, results, and practice-copy rendering in `game_ui.py`.
- Keep deck registration in `catalog.py` and the typed news schema and validation in `news.py`. Shared game rows must expose `id`, `year`, `kind`, `playable`, and a display title; do not require Spotify fields outside music decks.
- Keep playlist ingestion and matching in `scripts/`; app-facing catalog operations belong in `chrono_groove/`.
- Read `GAME_RULES.md` before changing game behavior and add focused tests for rule changes.
- Use `uv` for dependency management and run `uv run pytest` for Python changes.