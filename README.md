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
2. Scan the new card's QR code with a separate phone and listen to the track.
3. Place the hidden card in the timeline, then reveal it.
4. Correct cards stay in your collection, with the newest card highlighted in green until the next turn. An incorrectly placed card stays in that team's timeline with a red cross and outline until the next turn, without joining the collection. The first team to reach the target wins.
5. The scan instruction and reveal result share one fixed status area, so the action buttons stay in place between playing and revealed states.
6. Accepted cards add notes to your team's staff score, and each score lists that team's won and lost cards. When the game ends, results show every team's correct and missed cards with a practice suggestion.
7. The sidebar links the game and playlist management in both directions.

The app does not play audio. Revealed cards can be flipped between their details and QR code, and the Catalog links to the exact Spotify recording used for each card.

## Music catalog

The game is separate from its music data, but the current release bundles one supported tracklist: the 2025 [NPO Klassiek Top 400](https://www.npoklassiek.nl/thema/klassieke-top-400-lijst), with 400 classical works. Additional tracklists are not bundled yet. The source ranking and per-track provenance are retained in the catalog data.

Dates and recordings are curated rather than guessed. Uncertain or incomplete rows stay pending and are excluded from games and QRSong exports until verified. The playlist importer accepts a public Spotify playlist URL and only matches exact track references; it does not replace recordings with search results.

### Optional Spotify API enrichment

Running the app does not require Spotify credentials. The enrichment scripts use Spotify's Client Credentials flow to fetch playlist tracks and to fill missing exact track links in `data/npo_klassiek_top_400_2025/works.csv`.

1. Create an app in the [Spotify Developer Dashboard](https://developer.spotify.com/dashboard). A placeholder redirect URI such as `http://localhost:8888/callback` is sufficient; these scripts do not ask anyone to log in.
2. Copy the app's **Client ID** and **Client Secret** into environment variables:

   ```bash
   export SPOTIFY_CLIENT_ID=your-client-id
   export SPOTIFY_CLIENT_SECRET=your-client-secret
   ```

   or copy the example file and fill in both values:

   ```bash
   cp .spotify_credentials.example.json .spotify_credentials.json
   ```

   ```json
   {
     "client_id": "your-client-id",
     "client_secret": "your-client-secret"
   }
   ```

   Environment variables take priority when both are provided. `.spotify_credentials.json` is ignored by Git; never commit real credentials.
3. Run either enrichment script from the repository root:

   ```bash
   uv run python scripts/enrich_spotify_playlist.py
   uv run python scripts/enrich_spotify_api.py
   ```

   The playlist script attaches exact tracks from the bundled NPO Klassiek Top 400 playlist. The API script searches Spotify for works that still have no `spotify_track_id` and records the top result.

Both scripts rewrite `works.csv`. The Streamlit app only reads that file, so restart the app after enrichment to pick up newly linked tracks. The running app itself never reads Spotify credentials or calls the Spotify API.

## Development

```bash
uv run pytest
cd chrono_groove/timeline_component
npm ci
npm run build
```

Python owns game state and placement rules; the React component handles card dragging and local card flips. See [game rules](GAME_RULES.md), [architecture](ARCHITECTURE.md), and the [year-curation workflow](docs/year-curation.md).
