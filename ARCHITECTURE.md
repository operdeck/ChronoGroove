# Architecture

## Current Application

The product is one Streamlit application launched by `app.py`. It is game-only: the setup page brings source, seat count, target, and team names together in the main view. Streamlit owns the shared-screen session state.

- `scripts/` contains repeatable data workflows: importing the source catalog, curating years, retrieving playlists, matching exact track references, bootstrapping playlist decks, exporting QRSong handoffs, staging and publishing the news deck, and reviewing player-flagged cards.
- `chrono_groove/catalog.py` registers the supported decks and loads the selected deck's playable cards.
- `chrono_groove/news.py` owns the typed news-card schema, review-status validation, and coverage summaries.
- `chrono_groove/cards.py` owns the link and QR helpers used by game cards. `chrono_groove/artwork.py` owns the optional card-artwork sidecar schema and the inline encoding the loader uses.
- `chrono_groove/flags.py` owns player-reported card flags and the exclusion of still-flagged cards.
- `chrono_groove/ui.py` composes the game-only Streamlit shell and delegates to the game UI.
- `chrono_groove/game_ui.py` composes the shared-screen game flow; `chrono_groove/timeline_placement.py` bridges the React drag component into Streamlit.

## Game Boundaries

`GAME_RULES.md` is the product behavior reference. Keep game state and rule decisions in Python modules under `chrono_groove/`; do not put scoring or winner decisions in the browser component.

Decks registered in `catalog.py` describe a selectable source: a label, a kind (`music` or `news`), a data path, and a description. Each deck loads its own documented row schema, but every card exposes `id`, `year`, `kind`, `playable`, and a display title so shared game code stays deck-agnostic. Only rows a deck marks `playable` may enter a game: a music deck derives that from a verified year plus a direct Spotify track, and the news deck derives it from a verified review status plus a valid year. Music cards additionally provide composer, period, genre, note, recording, and Spotify track fields; news cards provide question, event title, background, region, category, date basis, and source references.

Decks also declare how their cards are grouped and shown: `item_noun` ("tracks" or "events"), `category_fields` in advice priority order, and `display_fields` for the results metadata line. The results page and practice suggestions read those declarations instead of guessing deck-specific keys, so a new deck only needs its own values, not changes to `game_ui.py`.

Every deck declares a **family** that fixes what its year means: `news` (event year), `classical` (composition or premiere) or `popular` (first release). The family determines the row kind and the allowed `year_bases`, and `load_deck()` rejects a playable card whose basis does not match. Classical source lists live in a committed `source_works.csv` and are imported with `scripts/import_works_manifest.py`; popular playlists use `scripts/import_spotify_playlist.py`; neither path scrapes a chart, and ranking is not part of the schema.

The game setup page shows every deck as one clickable tile and selects it. A game captures that selection in `GameState.deck_id` when it starts and reloads the same deck on restart. Adding another source means registering another `Deck` and presenting its rows through `game_ui.py`; game rules, placement validation, scoring, and wins stay unchanged.

Each music deck declares its own year anchor. The classical catalog uses composition or premiere years from `year_curation.csv`; playlist decks use first release. `scripts/import_spotify_playlist.py` bootstraps a playlist deck from a public Spotify playlist, reads track metadata from public track pages, and takes first-release dates from MusicBrainz release groups, falling back to Spotify's album year only when the album is not a reissue. Unmatched reissue rows stay `pending` and are not playable.

Deck-specific data stays in the deck directory: reviewed exact Spotify matches live in `data/<deck>/spotify_overrides.json`, so the shared enrichment script never embeds one deck's card ids or tracks. `scripts/export_qrsong.py --deck-id <deck-id>` resolves the registered deck and writes `exports/qrsong_<deck-id>.csv`, one handoff per deck, written fresh on every run. `load_deck()` fails with a clear `ValueError` for an unknown, missing, unreadable, empty, or unverified deck instead of returning a partial catalog.

The timeline is an isolated Streamlit custom component implemented in React:

- `chrono_groove/timeline_component/src/` contains editable frontend source.
- Only the newly drawn card is draggable. Existing timeline cards are fixed; insertion slots are drop targets. While a card is dragged, `src/dnd.js` resolves the slot nearest the pointer instead of demanding a hit inside the narrow slot, and the row slides apart around that slot with transforms only, so the drop zone gains room without reflowing the row or disturbing the dragged card. Dragging above or below the row proposes no position.
- The component receives a neutral card payload: `title`, `year`, `meta`, `note`, optional `question`, `qr_code` with a `qr_face` marker, and an optional `spotify_code` image. Music cards show their QRSong QR on the question side and the Spotify Code on the revealed face; news cards show their question instead and put the primary-source QR on the revealed card's flip side.
- The component returns the selected insertion index through Streamlit's component API. Python validates and commits that proposal on reveal.
- Revealed cards may show one optional illustration from `data/<deck-id>/artwork.csv`. `catalog.load_deck()` inlines each listed local file as a data URL, so neither Python nor the component fetches artwork at runtime; the component draws it on the revealed face only, as a full-width banner on news cards and a compact corner thumbnail on the packed music cards (no room is taken from the music text, and cards under 600px stay text-only), and keeps the question face and the QR flip unchanged.
- Clicking a revealed card flips it locally between its details and QR code; this presentation state does not alter game state.
- The active timeline component is keyed per game instance and turn (`game_ui.active_timeline_key`), and playing and revealed share that key so the component stays in place at reveal. Streamlit replays a custom component's last value for the same key on every rerun, so a single fixed key let the position chosen in one turn overwrite the next turn's fresh `insertion_index` and made new cards start somewhere other than the left-most slot.
- `chrono_groove/timeline_component/build/` is the generated runtime bundle loaded by Python. Rebuild it after frontend source changes and keep it in sync with source.
- `chrono_groove/timeline_component/package.json` and `package-lock.json` own frontend dependencies.

This keeps drag interaction responsive without moving the rest of the app out of Streamlit. Revisit the framework choice only if the shared-screen requirements grow beyond what this embedded component can support.

## Implemented Game Flow

`chrono_groove/game.py` owns seat setup (each `GameSeat` keeps its name, its chosen icon, and its collected cards), selection and shuffling of the active deck's playable cards, active turn, proposed insertion position, reveal result, the fixed target, restart, deck exhaustion, end/win state, and the per-reveal attempt history used by results. `advance_turn` can either rotate to the next seat or retain the current seat for a player-declared composer or event bonus turn. Streamlit stores one shared game's state in its session. `game_ui.py` also marks the page with the active deck's family so a CSS palette repaints the background per deck (classical blue, news yellow, popular black with light text), and it provides the neutral timeline-card payload used by the game; it also displays the active card's question or QR, a persistent instruction/result status line, flippable revealed timelines, live note-staff team scores with compact won and lost card lists, an end-of-game results page with correct and missed cards plus practice suggestions, and game actions, including both turn-advance choices after multiplayer reveals. The instruction reads "Scan the track…" for music decks and "Read the question…" for the news deck, and ships as a short and a full form that CSS swaps at 768px so the status bar stays one line on phones, and the reveal, score lists, results, and practice suggestions read each card's own metadata instead of assuming music fields. The active timeline component is reused between playing and revealed with a fixed frame height, so the primary controls do not shift. A rejected card is shown inline in the seat's timeline at its attempted position with a red outline and cross until the next turn; it never enters the collection. When a reveal is judged, Python also passes the card's ID and outcome to the timeline component for a presentation-only green or red highlight; the component renders that highlight without deciding correctness. The React component locally flips a revealed card to its QR code and returns to the card details on the next click; Python remains authoritative for game state and placement.

The score staff uses a treble clef, skull, or megaphone according to the deck's declared family while retaining the same note sequence for all decks.

After a reveal, including a winning reveal, the game UI offers a **Flag this card** dialog. A successful save records the original outcome with `chrono_groove/flags.py` and voids the attempt in `game.py`, removing its card and any point or win. The UI emphasizes the same team's next turn while retaining the choice to advance. Games start or restart without cards whose flag is still open. Grooming happens at design time; the app has no grooming screen.

Music cards flip to their track QR code. News cards have no QR before reveal: their question is the card front, and flipping a revealed news card shows the QR code of its primary source. That QR presentation is local, read-only state, and Python still decides placement correctness.

## Card flags and grooming

`data/card_flags.csv` records player disagreements raised from the reveal dialog. Each row stores the deck, card id and title, year, reveal outcome, reason, status, and timestamps. The app appends rows while playing and never edits them; a card with an open flag is filtered out when a game starts or restarts.

Grooming is a design-time activity: inspect open flags with `uv run python scripts/review_card_flags.py`, fix the data, then clear the flag with `--clear DECK_ID:CARD_ID --resolution "..."`. Clearing is what allows the card back into games. There is intentionally no grooming UI.

## News deck data

The news deck is the "Historische gebeurtenissen 1970–2026" collection. `data/historie_1970_2026/candidates.csv` is the staging dataset and `data/historie_1970_2026/events.csv` is the published, playable dataset; only rows whose `review_status` is `verified` reach the game. Both files use the typed schema in `chrono_groove/news.py`: a stable `id`, `year`, `date_basis`, `event_title`, `question`, `background`, `region`, `category`, one source reference (`source_url`, `source_title`, `source_kind`, `source_claim`), review status and notes, and provenance.

`scripts/import_news_candidates.py` harvests the candidate issues through the GitHub CLI and writes the staging file; it proposes region, category, source kind, and a date basis from the imported text, and those proposals remain editable columns. `scripts/publish_news_deck.py` validates the staging rows (required text, year range, review status, https source) and writes the playable dataset. The published file currently also carries provenance and review notes naming the deferred editorial source check; see `docs/news-deck.md` for the workflow and its current gate.

## Validation

- Python rule and UI tests: `uv run pytest`
- Python lint: `uv run ruff check .` (configured in `pyproject.toml`)
- Streamlit smoke test: `uv run streamlit run app.py` or the existing `AppTest` pattern in tests.
- React component build: `cd chrono_groove/timeline_component && npm ci && npm run build`
- React component logic tests: `cd chrono_groove/timeline_component && npm test`
- News deck refresh: `uv run python scripts/import_news_candidates.py` then `uv run python scripts/publish_news_deck.py --accept-unreviewed` while the review gate is open; drop the flag once every published card has passed editorial review.
- Card flags: `uv run python scripts/review_card_flags.py` lists open flags; clear a groomed card with `--clear DECK_ID:CARD_ID --resolution "..."`.
- Verify actual drag/drop in a browser; a successful bundle build alone does not validate the interaction.