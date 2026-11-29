# Architecture

## Current Application

The product remains one Streamlit application launched by `app.py`. It opens in Game mode; setup puts seat count and target in the sidebar and team names on the setup page. Sidebar links switch between game and catalog views, and Streamlit owns the shared-screen session state.

- `scripts/` contains repeatable data workflows: importing the source catalog, curating years, retrieving playlists, matching exact track references, and exporting QRSong handoffs.
- `chrono_groove/catalog.py` registers supported tracklists, loads and filters the selected app-facing catalog, and prepares the QRSong download.
- `chrono_groove/cards.py` renders reusable card faces independently of page layout.
- `chrono_groove/ui.py` composes the Streamlit interface and delegates card and catalog work to their modules.
- `chrono_groove/game_ui.py` composes the shared-screen game flow; `chrono_groove/timeline_placement.py` bridges the React drag component into Streamlit.

## Game Boundaries

`GAME_RULES.md` is the product behavior reference. Keep game state and rule decisions in Python modules under `chrono_groove/`; do not put scoring or winner decisions in the browser component.

Tracklists registered in `catalog.py` must provide the common catalog row schema consumed by the browser and game. The Catalog view selects a registered tracklist; each game captures that selection when it starts and reuses it on restart, independent of later catalog browsing.

The timeline is an isolated Streamlit custom component implemented in React:

- `chrono_groove/timeline_component/src/` contains editable frontend source.
- Only the newly drawn card is draggable. Existing timeline cards are fixed; insertion slots are drop targets.
- The component returns the selected insertion index through Streamlit's component API. Python validates and commits that proposal on reveal.
- Clicking a revealed card flips it locally between its details and QR code; this presentation state does not alter game state.
- `chrono_groove/timeline_component/build/` is the generated runtime bundle loaded by Python. Rebuild it after frontend source changes and keep it in sync with source.
- `chrono_groove/timeline_component/package.json` and `package-lock.json` own frontend dependencies.

This keeps drag interaction responsive without moving the rest of the app out of Streamlit. Revisit the framework choice only if the shared-screen requirements grow beyond what this embedded component can support.

## Implemented Game Flow

`chrono_groove/game.py` owns seat setup, selection and shuffling of verified playable cards, active turn, proposed insertion position, reveal result, the fixed target, restart, deck exhaustion, end/win state, and the per-reveal attempt history used by results. `advance_turn` can either rotate to the next seat or retain the current seat for a player-declared composer bonus turn. Streamlit stores one shared game's state in its session. `game_ui.py` provides the shared timeline-card payload used by both the Catalog preview and game; it also displays the active card QR, a persistent scan/result status line, flippable revealed timelines, live note-staff team scores with compact won and lost card lists, an end-of-game results page with correct and missed cards plus practice suggestions, and game actions, including both turn-advance choices after multiplayer reveals. The active timeline component is reused between playing and revealed with a fixed frame height, so the primary controls do not shift. A rejected card is shown inline in the seat's timeline at its attempted position with a red outline and cross until the next turn; it never enters the collection. When a reveal is judged, Python also passes the card's ID and outcome to the timeline component for a presentation-only green or red highlight; the component renders that highlight without deciding correctness. The Catalog preview lazily mounts the same read-only React card when opened. The React component locally flips a revealed card to its QR code and returns to the card details on the next click; Python remains authoritative for game state and placement.

## Validation

- Python rule and UI tests: `uv run pytest`
- Streamlit smoke test: `uv run streamlit run app.py` or the existing `AppTest` pattern in tests.
- React component build: `cd chrono_groove/timeline_component && npm ci && npm run build`
- Verify actual drag/drop in a browser; a successful bundle build alone does not validate the interaction.