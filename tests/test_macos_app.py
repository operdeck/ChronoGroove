"""Tests for the macOS app builder's platform-independent parts."""

from pathlib import Path

from scripts.install_macos_app import DEFAULT_APP_PATH, DEFAULT_APP_PORT, applescript_source


def test_applescript_starts_the_server_in_background_and_stops_it_on_quit():
    repo = Path("/Users/example/Chrono Groove")

    source = applescript_source(repo)

    assert DEFAULT_APP_PORT == 8600
    assert 'set repoPath to "/Users/example/Chrono Groove"' in source
    assert 'quoted form of repoPath' in source
    assert "|| exit 1; export PATH=" in source
    assert "exec .venv/bin/python -m streamlit run app.py" in source
    assert "exec uv run streamlit run app.py" in source
    assert "2>&1 & echo $!" in source
    assert "&& ( if" not in source
    assert "--server.port 8600" in source
    assert applescript_source(repo, port=8700).count("--server.port 8700") == 1
    assert "on quit" in source
    assert "( sleep 0.5; kill " in source
    assert "CHRONO_GROOVE_APP_PORT" in source
    assert "CHRONO_GROOVE_APP_HEADLESS" in source


def test_default_app_path_lives_in_the_user_applications_folder():
    assert DEFAULT_APP_PATH.name == "Chrono Groove.app"
    assert DEFAULT_APP_PATH.parent.name == "Applications"
