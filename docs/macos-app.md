# macOS app shortcut

The repo can build a real macOS app bundle with its own Dock icon:

```bash
uv run python scripts/install_macos_app.py --force
```

It writes `~/Applications/Chrono Groove.app` and prints how to install it. Drag the app into the Dock (or find it in Launchpad). Quit from the Dock icon's menu to stop the server.

## Why a script-only `.app` bounces

macOS expects a GUI app to finish launching. A bundle whose executable is a long-running shell script never reports that, so its Dock icon bounces indefinitely. The generated bundle avoids this by using an AppleScript stub:

1. The app finishes launching normally.
2. `on run` starts the Streamlit server in the background and stores its PID.
3. `on quit` kills that PID before quitting.

The server log is `/tmp/chrono-groove.log`. Closing the browser tab does not stop the app; use the Dock's Quit.

## Icon and rebuilds

The script generates a 1024 px icon (dark green tile, cream music note, orange timeline), converts it to `.icns`, and replaces the AppleScript app's default icon resources. Rebuild after moving the repository or changing the launcher:

```bash
uv run python scripts/install_macos_app.py --repo /path/to/ChronoGroove --force
```

If the Dock keeps showing an old icon, run `killall Dock` once to refresh the cache.

Requirements: macOS with `osacompile`, `sips`, and `iconutil` (all built in), plus Pillow, which is already installed through `qrcode[pil]`.

For debugging, the stub honours `CHRONO_GROOVE_APP_PORT` and `CHRONO_GROOVE_APP_HEADLESS=1`, so it can be launched from a terminal without opening a browser.
