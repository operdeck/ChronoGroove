# Chrono Groove

A small Python project for curating classical-music timeline cards inspired by music guessing games.

## Run the catalog

```bash
uv sync
uv run streamlit run app.py
```

The catalog is seeded from the Dutch NPO Klassiek Klassieke Top 400 2025, as published by [NPO Klassiek](https://www.npoklassiek.nl/thema/klassieke-top-400-lijst) and reproduced as a complete table by [Hitnoteringen](https://www.hitnoteringen.nl/hitlijsten/klassieke-top-400/2025). The importer is repeatable with `uv run python scripts/import_npo_top400.py`. Composition years are marked `exact` when they came from the original seed metadata and `estimated` otherwise; the source ranking is always retained.

The card workflow previews exact track links and renders standard QR codes for QRSong. The Streamlit app does not manage playlists or search for replacement recordings; it only displays the locally generated catalog.

The playlist matcher intentionally rejects uncertain matches. This means the catalog may temporarily contain pending rows rather than wrong recordings. To fill those rows automatically, configure the Spotify API credentials below and run the API enrichment script.

## Playlist source

The catalog importer accepts a configurable public Spotify playlist URL. The supplied Classical Top 400 playlist is the default:

```bash
uv run python scripts/enrich_spotify_playlist.py \
	--playlist-url "https://open.spotify.com/playlist/2xHnuckkKSSAskJ01Oh5sx?si=ee3a4d7c72f6412a"
```

Normal Spotify URLs, embed URLs, and `spotify:playlist:` URIs are accepted. Spotify credentials are required only to paginate and read every track in the supplied playlist; the importer never searches Spotify or substitutes a recording. Playlist-source parsing and retrieval are isolated in `scripts/playlist_sources.py`; future providers such as Qobuz can add a source adapter without changing the card UI or catalog consumers.

## Project shape

- `data/works.csv`: 400 ranked works with provenance, metadata, and short card facts
- `app.py`: read-only card, QR preview, and QRSong handoff
- `scripts/import_npo_top400.py`: repeatable Dutch Top 400 importer
- `scripts/playlist_sources.py`: provider-neutral playlist references and service adapters
- `scripts/enrich_spotify_playlist.py`: attach exact Spotify track IDs from a configurable public Spotify playlist using composer/title matching, never playlist position
- `scripts/enrich_spotify_api.py`: automatically choose Spotify's top search result for remaining works
- `scripts/export_qrsong.py`: export verified Spotify tracks for the QRSong handoff
- `tests/`: data-quality checks

### Spotify credentials

The playlist importer uses Spotify's Client Credentials flow to paginate public playlist items. It does not log in as you, control playback, search the catalog, or choose recordings: the configured playlist remains the only recording source.

1. Open the [Spotify Developer Dashboard](https://developer.spotify.com/dashboard) and sign in.
2. Create an app and open its **Settings**.
3. Copy the **Client ID** and **Client Secret**.
4. Spotify may require a redirect URL when creating the app. Use `http://127.0.0.1:8888/callback`; this script does not use the redirect because it does not use user login.
5. Set the credentials in the terminal for the current terminal session:

	```bash
	export SPOTIFY_CLIENT_ID="your-client-id"
	export SPOTIFY_CLIENT_SECRET="your-client-secret"
	```

6. Refresh the tracks from the playlist:

	```bash
	uv run python scripts/enrich_spotify_playlist.py \
	  --playlist-url "https://open.spotify.com/playlist/2xHnuckkKSSAskJ01Oh5sx?si=ee3a4d7c72f6412a"
	```

The script writes only the configured playlist's selected track IDs and recording names to `data/works.csv`. Never commit the credentials or put them in project files.

### Date curation

Card dates are curated during design and checked into `data/year_curation.csv`; they are not inferred at runtime. Each entry must identify a catalog ID, a composition or premiere year, an HTTPS source URL, and a short note explaining why the source applies to that work. Apply the reviewed entries with:

```bash
uv run python scripts/apply_year_curation.py
```

This marks sourced rows `verified` and leaves every unsourced work `pending`. The card/export admission rule will use these statuses once the curation has been populated.

### QRSong handoff

QRSong provides its own scanner and hidden-playback mode, so it is compatible with custom cards even though the third-party music app is not. The app's **QRSong handoff** download and `uv run python scripts/export_qrsong.py` both produce a CSV containing the verified direct Spotify URLs and card metadata. Create a public Spotify playlist containing those tracks, then paste that playlist URL into [QRSong's playlist generator](https://www.qrsong.io/en/generate/playlist). Pending rows are excluded until their recordings are verified.
