# Optional Spotify API enrichment

Running the app does not require Spotify credentials. The enrichment scripts use Spotify's Client Credentials flow to fetch playlist tracks and to fill missing exact track links in `data/npo_klassiek_top_400_2025/works.csv`.

## Create Spotify credentials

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

## Run enrichment

From the repository root:

```bash
uv run python scripts/enrich_spotify_playlist.py
uv run python scripts/enrich_spotify_api.py
```

The playlist script attaches exact tracks from the bundled NPO Klassiek Top 400 playlist. The API script searches Spotify for works that still have no `spotify_track_id` and records the top result.

Both scripts rewrite `works.csv`. The Streamlit app only reads that file, so restart the app after enrichment to pick up newly linked tracks. The running app itself never reads Spotify credentials or calls the Spotify API.
