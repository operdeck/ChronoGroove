"""Tests for the macOS app builder's platform-independent parts."""

from pathlib import Path

from scripts.install_macos_app import DEFAULT_APP_PATH, applescript_source


def test_applescript_starts_the_server_in_background_and_stops_it_on_quit():
    repo = Path("/Users/example/Chrono Groove")

    source = applescript_source(repo)

    assert 'set repoPath to "/Users/example/Chrono Groove"' in source
    assert 'quoted form of repoPath' in source
    assert "exec .venv/bin/python -m streamlit run app.py" in source
    assert "exec uv run streamlit run app.py" in source
    assert "& echo $!" in source
    assert "on quit" in source
    assert 'do shell script "kill " & serverPID' in source
    assert "CHRONO_GROOVE_APP_PORT" in source
    assert "CHRONO_GROOVE_APP_HEADLESS" in source


def test_default_app_path_lives_in_the_user_applications_folder():
    assert DEFAULT_APP_PATH.name == "Chrono Groove.app"
    assert DEFAULT_APP_PATH.parent.name == "Applications"
