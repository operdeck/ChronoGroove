# Project Guidelines

## Start Here

- Read [ARCHITECTURE.md](ARCHITECTURE.md) before changing app structure or game flow.
- Read [GAME_RULES.md](GAME_RULES.md) before changing game behavior. Update it when product rules change; do not infer unresolved behavior in code.
- Keep the existing Streamlit app as the product UI unless the user changes that direction.

## Architecture Boundaries

- `scripts/` owns catalog import, playlist grooming, source adapters, and data enrichment.
- `chrono_groove/catalog.py` owns app-facing catalog loading, filtering, and export preparation.
- `chrono_groove/cards.py` owns reusable card-face rendering; `chrono_groove/ui.py` owns Streamlit page composition.
- Game rules and state belong in Python under `chrono_groove/`. Python is authoritative for turn progression, placement validation, scoring, and wins.
- `chrono_groove/timeline_component/` owns the interactive timeline surface, including local flips between revealed card details and QR codes. It may return a proposed insertion index to Python; it must not decide whether a move is correct.
- Keep the built timeline component in `chrono_groove/timeline_component/build/` so the Streamlit app can run without Node.js.

## Build and Test

- Python dependencies: `uv sync`
- Python tests: `uv run pytest`
- Run the app: `uv run streamlit run app.py`
- Build the drag component: `cd chrono_groove/timeline_component && npm ci && npm run build`
- For drag or responsive UI changes, run the app and verify the interaction in a browser at desktop and mobile widths.
- CI (`.github/workflows/ci.yml`) runs `uv run pytest` and the timeline component rebuild check on every pull request and every push to `main`, so merges are always validated.

## Change Conventions
- The default branch is `main`. Use feature branches and open a pull request against `main`; do not commit directly to `main`. The configured GitHub remote is `origin` (`https://github.com/operdeck/ChronoGroove.git`).
- Commit each completed coherent change after its focused validation passes; do not defer finished work. Keep commits small and focused, group only related code, tests, documentation, and generated artifacts, and keep unrelated or pre-existing work out of the commit.
- Never commit `.spotify_credentials.json`, API keys, tokens, or other credentials. Keep credentials in ignored local configuration or environment variables.

- Resolve unclear gameplay behavior in `GAME_RULES.md` before encoding assumptions in code.
- ALWAYS keep agent guidance and project documentation in sync with the code. When behavior, ownership, or workflows change, update the relevant `AGENTS.md`, `ARCHITECTURE.md`, `GAME_RULES.md`, `README.md`, and applicable `.github/instructions/` files in the same change. Remove stale planned or draft wording when behavior is implemented.
- Add focused tests for game rules and state transitions; keep browser-specific drag behavior in the component.
- Update `ARCHITECTURE.md` when ownership or module boundaries change.
- Keep dependency changes in the matching manifest and lockfile: `pyproject.toml`/`uv.lock` for Python and the component's `package.json`/`package-lock.json` for JavaScript.
- Do not add accounts, multiplayer networking, persistence, or other infrastructure without an explicit product requirement.