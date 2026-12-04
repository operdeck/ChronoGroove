# macOS app shortcut

The repo can build a real macOS app bundle with its own Dock icon:

```bash
uv run python scripts/install_macos_app.py --force
```

It writes `~/Applications/Chrono Groove.app` and prints how to install it. The app serves on **http://localhost:8600**, so it does not collide with other Streamlit apps on 8501; change the port with `--port`. Drag the app into the Dock (or find it in Launchpad). Quit from the Dock icon's menu to stop the server.

## Why a script-only `.app` bounces

macOS expects a GUI app to finish launching. A bundle whose executable is a long-running shell script never reports that, so its Dock icon bounces indefinitely — and if the script backgrounds its work incorrectly, the app never finishes its run handler and can only be force-quit. The generated bundle avoids both problems with a **stay-open AppleScript applet** (`osacompile -s`):

1. The app finishes launching normally.
2. `on run` starts the Streamlit server in the background, records its PID, and returns — so the app becomes idle and responsive.
3. `on quit` schedules a kill for that PID, then quits immediately.

The server log is `/tmp/chrono-groove.log`; if the launch command fails, the AppleScript error is written to `/tmp/chrono-groove-error.txt`. Closing the browser tab does not stop the app; use the Dock's Quit.

## Icon and rebuilds

The script generates a 1024 px icon (dark green tile, cream music note, orange timeline), converts it to `.icns`, and replaces the AppleScript app's default icon resources. Rebuild after moving the repository or changing the launcher:

```bash
uv run python scripts/install_macos_app.py --repo /path/to/ChronoGroove --force
```

If the Dock keeps showing an old icon, run `killall Dock` once to refresh the cache.

Requirements: macOS with `osacompile`, `sips`, and `iconutil` (all built in), plus Pillow, which is already installed through `qrcode[pil]`.

For debugging, the stub honours `CHRONO_GROOVE_APP_PORT` and `CHRONO_GROOVE_APP_HEADLESS=1`, so it can be launched from a terminal without opening a browser.
