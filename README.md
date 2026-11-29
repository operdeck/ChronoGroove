# Chrono Groove

**Hear the song. Put it on the timeline.** Chrono Groove is a shared-screen music game: scan a track, listen, place its hidden card in time, and reveal the year.

<p align="center">
  <img src="docs/images/chrono-groove-game.png" alt="Six revealed classical tracks in chronological order, with a seventh unrevealed card showing its question mark and QR code" width="100%">
</p>

## Play locally

Requires Python 3.13 or later and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/operdeck/ChronoGroove.git
cd ChronoGroove
uv sync
uv run streamlit run app.py
```

The app includes its built timeline component; Node.js is only needed when rebuilding that component.

## How a turn works

1. Use the setup sidebar to choose 1 to 5 teams and a target score, name the teams, then start the game.
2. Scan the new card's QR code with a separate phone using [QRSong](https://www.qrsong.io/), the Spotify QR player, and listen to the track.
3. Place the hidden card in the timeline, then reveal it.
4. Correct cards stay in your collection, with the newest card highlighted in green until the next turn. An incorrectly placed card stays in that team's timeline with a red cross and outline until the next turn, without joining the collection. The first team to reach the target wins.
5. The scan instruction and reveal result share one fixed status area, so the action buttons stay in place between playing and revealed states.
6. Accepted cards add notes to your team's staff score, and each score lists that team's won and lost cards. When the game ends, results show every team's correct and missed cards with a practice suggestion.
7. The sidebar links the game and playlist management in both directions.

The app does not play audio. Revealed cards can be flipped between their details and QR code, and the Catalog links to the exact Spotify recording used for each card.

## Music catalog

The game is separate from its music data, but the current release bundles one supported tracklist: the 2025 [NPO Klassiek Top 400](https://www.npoklassiek.nl/thema/klassieke-top-400-lijst), with 400 classical works. Additional tracklists are not bundled yet. The source ranking and per-track provenance are retained in the catalog data.

Dates and recordings are curated rather than guessed. Uncertain or incomplete rows stay pending and are excluded from games and QRSong exports until verified. The playlist importer accepts a public Spotify playlist URL and only matches exact track references; it does not replace recordings with search results. Optional [Spotify API enrichment](docs/spotify-api-enrichment.md) is documented separately.

## Development

```bash
uv run pytest
cd chrono_groove/timeline_component
npm ci
npm run build
```

Python owns game state and placement rules; the React component handles card dragging and local card flips. See [game rules](GAME_RULES.md), [architecture](ARCHITECTURE.md), and the [year-curation workflow](docs/year-curation.md).
