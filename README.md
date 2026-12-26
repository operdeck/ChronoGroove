# Chrono Groove

**Hear the song. Put it on the timeline.** Chrono Groove is a shared-screen timeline game with three bundled decks: two music playlists and a news collection. In a music deck you scan a track, listen, and place its hidden card in time. In the news deck you read a question about a historical event and place the hidden event card in time. Either way, you reveal the year to see whether the placement was right.

One groove per deck, one timeline per deck — and, since the surname behind this repo is Perdeck, one pun per deck.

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

### macOS app shortcut

Build a clickable app with a Dock icon:

```bash
uv run python scripts/install_macos_app.py --force
```

Then drag `~/Applications/Chrono Groove.app` to the Dock. It serves on **http://localhost:8600** (change with `--port`), opens the browser, and stops the server when you quit from the Dock. See [macOS app](docs/macos-app.md).

## How a turn works

1. On the setup page, click the deck tile you want (classical playlist, popular playlist, or news collection), pick 1 to 5 teams and a target score, then name the teams, give each one a themed icon, and start the game.
2. For a music deck, scan the new card's QR code with a separate phone using [QRSong](https://www.qrsong.io/), a Spotify QR player, and listen to the track. For the news deck, read the question on the shared screen; there is no audio and no QR before reveal.
3. Place the hidden card in the timeline, then reveal it.
4. Correct cards stay in your collection, with the newest card highlighted in green until the next turn. An incorrectly placed card stays in that team's timeline with a red cross and outline until the next turn, without joining the collection. The first team to reach the target wins.
5. The instruction and reveal result share one fixed status area, so the action buttons stay in place between playing and revealed states.
6. Accepted cards add notes to your team's staff score, with a treble clef, skull, or megaphone for the deck's family. Each score lists that team's won and lost cards. When the game ends, results show every team's correct and missed cards with a practice suggestion.
7. If a revealed card looks wrong, choose **Flag this card**, enter a brief reason in the dialog, and save. Its attempt and any point are removed, and the same team is encouraged to play again. A winning card can also be flagged, revoking the win. The card is excluded from future games until it is groomed.

The app does not play audio. Before reveal, a music card shows the QRSong QR code. After reveal it shows the track's Spotify Code; revealed news cards flip between details and their primary-source QR code.

## Decks

The game is separate from its data. Every bundled deck lives under `data/` and is registered in `chrono_groove/catalog.py`.

### Music catalog

The current music release bundles two tracklists:

- the 2025 [NPO Klassiek Top 400](https://www.npoklassiek.nl/thema/klassieke-top-400-lijst), with 400 classical works, curated by composition or premiere year;
- **Death Metal Top 100**, 100 tracks from the [True Metal Playlists](https://open.spotify.com/playlist/3Wu5a8j0WzMtxHGsa8vOKa) collection, anchored to each track's first release.

Each deck declares a family that fixes what its year means: `news` (event year), `classical` (composition/premiere) or `popular` (first release). The loader rejects a playable card whose year basis does not match, so the anchors cannot silently mix.

The source ranking and per-track provenance are retained in the catalog data.

Dates and recordings are curated rather than guessed. Uncertain or incomplete rows stay pending and are excluded from games and QRSong exports until verified. The NPO playlist importer accepts a public Spotify playlist URL and only matches exact track references; it does not replace recordings with search results. Reviewed exact matches live in each deck's `spotify_overrides.json`, and `scripts/export_qrsong.py --deck-id <deck-id>` writes one `exports/qrsong_<deck-id>.csv` per deck. Optional [Spotify API enrichment](docs/spotify-api-enrichment.md) is documented separately.

For a new public playlist, `scripts/import_spotify_playlist.py` builds the deck from playlist order, Spotify track metadata, and MusicBrainz first-release dates; reissue years without an independent match stay pending. See [music decks](docs/music-decks.md).

### News deck

**Historische gebeurtenissen 1970–2026** holds 202 source-linked events, selected from a Dutch perspective with international coverage. Each card has a Dutch question front, a year, an event title, a short background, and a source reference. Cards are Dutch even when the interface is English.

The candidate issues are the source of the staging dataset. `scripts/import_news_candidates.py` harvests them into `data/historie_1970_2026/candidates.csv`, and `scripts/publish_news_deck.py` validates and publishes `data/historie_1970_2026/events.csv`, which the app loads. Only `verified` records become playable cards; a `candidate`, `hold`, or `needs_review` record cannot enter a game, and invalid years, missing date bases, questions, backgrounds, or sources fail the publish check.

Source links and the QR codes shown on reveal are audited with `scripts/verify_news_deck.py`: the checked-in `source_check.csv` records link health and the evidence for each year, while editorial corrections live in `review_overrides.csv` and are applied at publish time.

The published cards are imported from the review issues without editorial source-by-source verification yet. Every row records its issue provenance and a review note that names the deferred review gate, so later curation can tighten the data in place. See [news deck](docs/news-deck.md) for the schema and workflow.

## Development

```bash
uv run ruff check .
uv run pytest
uv run python scripts/export_qrsong.py --deck-id death_metal_top_100
uv run python scripts/import_news_candidates.py
uv run python scripts/publish_news_deck.py --accept-unreviewed
cd chrono_groove/timeline_component
npm ci
npm test
npm run build
```

Python owns game state and placement rules; the React component handles card dragging and local card flips. See [game rules](GAME_RULES.md), [architecture](ARCHITECTURE.md), and the [year-curation workflow](docs/year-curation.md).
