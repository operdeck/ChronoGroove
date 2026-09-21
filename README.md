# Chrono Groove

A small Python project for curating classical-music timeline cards inspired by music guessing games.

## Run the catalog

```bash
uv sync
uv run streamlit run app.py
```

The catalog is seeded from the Dutch NPO Klassiek Klassieke Top 400 2025, as published by [NPO Klassiek](https://www.npoklassiek.nl/thema/klassieke-top-400-lijst) and reproduced as a complete table by [Hitnoteringen](https://www.hitnoteringen.nl/hitlijsten/klassieke-top-400/2025). The importer is repeatable with `uv run python scripts/import_npo_top400.py`. Composition years are marked `exact` when they came from the original seed metadata and `estimated` otherwise; the source ranking is always retained.

The card workflow is Spotify-only so the generated cards can be scanned by the music app. When a track-specific Spotify ID is available, the UI renders both a normal QR containing the direct Spotify track URL for Chrono Groove and the proprietary vertical Spotify Code for Spotify's scanner. Rows without an exact track ID remain visibly pending and expose only a Spotify search link for curation.

The playlist matcher intentionally rejects uncertain matches. This means the catalog may temporarily contain pending rows rather than wrong recordings. To fill those rows automatically, configure the Spotify API credentials below and run the API enrichment script.

## Project shape

- `data/works.csv`: 400 ranked works with provenance, metadata, and short card facts
- `app.py`: interim catalog browser
- `scripts/import_npo_top400.py`: repeatable Dutch Top 400 importer
- `scripts/enrich_spotify_playlist.py`: attach exact Spotify track IDs from the official NPO playlist using composer/title matching, never playlist position
- `scripts/enrich_spotify_api.py`: automatically choose Spotify's top search result for remaining works
- `scripts/export_qrsong.py`: export verified Spotify tracks for the QRSong handoff
- `tests/`: data-quality checks

### Spotify API credentials

The enrichment script uses Spotify's Client Credentials flow to search the Spotify catalog and choose a sensible default recording for works that do not yet have a track ID. It does not log in as you, control playback, or access your playlists.

1. Open the [Spotify Developer Dashboard](https://developer.spotify.com/dashboard) and sign in.
2. Create an app and open its **Settings**.
3. Copy the **Client ID** and **Client Secret**.
4. Spotify may require a redirect URL when creating the app. Use `http://127.0.0.1:8888/callback`; this script does not use the redirect because it does not use user login.
5. Set the credentials in the terminal for the current terminal session:

	```bash
	export SPOTIFY_CLIENT_ID="your-client-id"
	export SPOTIFY_CLIENT_SECRET="your-client-secret"
	```

6. Run the enrichment:

	```bash
	uv run python scripts/enrich_spotify_api.py
	```

The script keeps the official NPO playlist selections first and uses Spotify's top search result for remaining works. It writes the selected track IDs and recording names to `data/works.csv`, which lets the app render real Spotify Codes. Never commit the credentials or put them in project files.

After enrichment, add printable front/back card layouts using the Spotify Code image for each populated `spotify_track_id`.

### QRSong handoff

QRSong provides its own scanner and hidden-playback mode, so it is compatible with custom cards even though the third-party music app is not. The app's **QRSong handoff** download and `uv run python scripts/export_qrsong.py` both produce a CSV containing the verified direct Spotify URLs and card metadata. Create a public Spotify playlist containing those tracks, then paste that playlist URL into [QRSong's playlist generator](https://www.qrsong.io/en/generate/playlist). Pending rows are excluded until their recordings are verified.
