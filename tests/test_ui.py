from pathlib import Path

from streamlit.testing.v1 import AppTest


APP_PATH = Path(__file__).parents[1] / "app.py"


def test_app_opens_on_game_setup_with_sidebar_controls():
    app = AppTest.from_file(str(APP_PATH)).run()

    assert [(radio.label, radio.value) for radio in app.radio] == [("View", "Game")]
    assert [selectbox.label for selectbox in app.sidebar.selectbox] == ["Teams"]
    assert [slider.label for slider in app.sidebar.select_slider] == ["Cards to win"]
    assert [field.label for field in app.text_input] == ["Seat 1", "Seat 2"]
    assert [button.label for button in app.sidebar.button] == ["Open playlist management"]
    assert "Start game" in [button.label for button in app.button]


def test_setup_sidebar_controls_team_count_and_target():
    app = AppTest.from_file(str(APP_PATH)).run()
    app.sidebar.selectbox[0].set_value(3).run()
    app.sidebar.select_slider[0].set_value(10).run()

    assert [field.label for field in app.text_input] == ["Seat 1", "Seat 2", "Seat 3"]
    assert any("3 teams · target 10 cards" in caption.value for caption in app.caption)
