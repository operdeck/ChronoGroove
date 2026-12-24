# Optional Spotify API enrichment

Running the app does not require Spotify credentials. The enrichment scripts use Spotify's Client Credentials flow to fetch playlist tracks and to fill missing exact track links. By default they target the bundled tracklist at `data/npo_klassiek_top_400_2025/works.csv`; use `--data-path` to enrich another tracklist's `works.csv`.

## Create Spotify credentials

1. Create an app in the [Spotify Developer Dashboard](https://developer.spotify.com/dashboard). The dashboard demands a redirect URI, but these scripts never log anyone in, so any valid placeholder works: register `http://127.0.0.1:8888/callback`. Spotify only permits plain HTTP on an explicit loopback IP, so `http://localhost:8888/callback` is rejected with "This redirect URI is not secure"; every non-loopback redirect URI has to use `https://`. Keep the port in the registered URI, because the dashboard also refuses a loopback address without one. `https://` passes the dashboard on any host, so `https://localhost:8888/callback` registers as well, but nothing serves TLS there — it only stays harmless while these scripts use Client Credentials, which sends no `redirect_uri`. Pick the loopback-IP URI if you may add user login later.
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

## Run enrichment

From the repository root, run the bundled NPO Klassiek Top 400 tracklist:

```bash
uv run python scripts/enrich_spotify_playlist.py
uv run python scripts/enrich_spotify_api.py
```

For another tracklist, pass its `works.csv` and playlist URL:

```bash
uv run python scripts/enrich_spotify_playlist.py \
  --data-path data/<tracklist>/works.csv \
  --playlist-url https://open.spotify.com/playlist/<playlist-id>

uv run python scripts/enrich_spotify_api.py --data-path data/<tracklist>/works.csv
```

The playlist script attaches exact tracks from the configured playlist. The API script searches Spotify for works that still have no `spotify_track_id` and records the top result. Each deck can keep reviewed exact matches in `data/<deck>/spotify_overrides.json`; the bundled NPO tracklist ships with one, and other decks use title/composer matching until they add their own.

Both scripts rewrite the selected `works.csv`. The Streamlit app only reads that file, so restart the app after enrichment to pick up newly linked tracks. The running app itself never reads Spotify credentials or calls the Spotify API.
