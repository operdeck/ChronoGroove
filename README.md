# Chrono Groove

A Streamlit app for browsing music timeline cards and playing a shared-screen chronological music game. The current catalog features classical recordings, with tracklists selected independently of the game.

## Run the app
Use the view selector to switch between **Catalog** and **Game**; Game supports 1 to 5 seats.

```bash
uv sync
uv run streamlit run app.py
```

The catalog contains all 400 works from the Dutch NPO Klassiek Klassieke Top 400 2025, as published by [NPO Klassiek](https://www.npoklassiek.nl/thema/klassieke-top-400-lijst) and reproduced as a complete table by [Hitnoteringen](https://www.hitnoteringen.nl/hitlijsten/klassieke-top-400/2025). The importer is repeatable with `uv run python scripts/import_npo_top400.py`; the source ranking is always retained.

The Catalog view has a tracklist selector. The NPO Klassiek Top 400 (2025) is the only supported tracklist today; games use the selection active when they start and keep that source for restarts.

The Catalog's Card link preview reuses the game's revealed timeline card, including its click-to-flip QRSong QR side. The Spotify Track button opens the exact playlist recording. During a game, click a revealed timeline card to flip it to its QR code; click again to return to the card details. The Streamlit app does not manage playlists or search for replacement recordings; its catalog and game views use the locally generated catalog.

The playlist matcher intentionally rejects uncertain matches. This means the catalog may temporarily contain pending rows rather than wrong recordings. Date curation is completed separately in the checked-in source manifest below.

## Playlist source

The catalog importer accepts a configurable public Spotify playlist URL. The supplied Classical Top 400 playlist is the default:

```bash
uv run python scripts/enrich_spotify_playlist.py \
	--playlist-url "https://open.spotify.com/playlist/2xHnuckkKSSAskJ01Oh5sx?si=ee3a4d7c72f6412a"
```

For local Spotify enrichment, store credentials in the untracked project file `.spotify_credentials.json`:

```json
{
	"client_id": "your-client-id",
	"client_secret": "your-client-secret"
}
```

The enrichment scripts also accept `SPOTIFY_CLIENT_ID` and `SPOTIFY_CLIENT_SECRET` environment variables, which take priority over the file. Never commit the credentials file.

Normal Spotify URLs, embed URLs, and `spotify:playlist:` URIs are accepted. The importer never searches Spotify or substitutes a recording. Playlist-source parsing and retrieval are isolated in `scripts/playlist_sources.py`; future providers such as Qobuz can add a source adapter without changing the card UI or catalog consumers.

## Project shape

- `AGENTS.md`: repository-wide guidance for coding agents
- `ARCHITECTURE.md`: module ownership and application boundaries
- `GAME_RULES.md`: current online game behavior
- `data/npo_klassiek_top_400_2025/works.csv`: 400 ranked works with provenance, metadata, and short card facts
- `data/npo_klassiek_top_400_2025/year_curation.csv`: design-time source manifest that must eventually cover all 400 works
- `app.py`: Streamlit launcher
- `chrono_groove/catalog.py`: supported tracklist registry, catalog loading, filtering, and QRSong handoff data
- `chrono_groove/cards.py`: reusable card-face rendering, separate from the UI layout
- `chrono_groove/game.py`: authoritative game state, placement validation, turn progression, and scoring
- `chrono_groove/game_ui.py`: shared-screen game flow in Streamlit
- `chrono_groove/timeline_placement.py`: Streamlit bridge for the interactive React timeline
- `chrono_groove/timeline_component/`: React drag surface; only the new card moves, and Python validates the proposed position
- `chrono_groove/ui.py`: Streamlit page composition
- `scripts/import_npo_top400.py`: repeatable Dutch Top 400 importer
- `scripts/playlist_sources.py` and `scripts/enrich_spotify_playlist.py`: playlist retrieval, grooming, and exact track-reference matching
- `scripts/enrich_spotify_api.py`: automatically choose Spotify's top search result for remaining works
- `scripts/export_qrsong.py`: export verified Spotify tracks for the QRSong handoff
- `tests/`: catalog data-quality and game-state/rule tests

Playlist grooming stays in the command-line scripts. Python owns game rules and state; the React component handles only the drag interaction and reports a proposed position.

Build the interactive timeline component after changing its React source:

```bash
cd chrono_groove/timeline_component
npm ci
npm run build
```

### Date curation

Card dates are curated during design and checked into `data/npo_klassiek_top_400_2025/year_curation.csv`; they are not inferred at runtime. The playlist has 400 works, and all 400 must be curated before the catalog is complete. Each entry must identify a catalog ID, a single final composition or premiere year, an HTTPS source URL, and a short note explaining why the source applies to that work. A note may preserve a broader composition range, but the card prominently displays only the final year stored in the `year` field. Apply the reviewed entries with:

```bash
uv run python scripts/apply_year_curation.py
```

This marks sourced rows `verified` and leaves every unsourced work `pending`. Pending rows are intentionally excluded from the app and QRSong export until all dates and recordings are curated and verified.

### QRSong handoff

QRSong provides its own scanner and hidden-playback mode, which is compatible with custom cards. The app's **QRSong handoff** download and `uv run python scripts/export_qrsong.py` both produce a CSV containing the verified direct Spotify URLs and card metadata. Create a public Spotify playlist containing those tracks, then paste that playlist URL into [QRSong's playlist generator](https://www.qrsong.io/en/generate/playlist). Pending rows are excluded until their recordings are verified.
