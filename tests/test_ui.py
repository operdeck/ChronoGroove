from pathlib import Path

from streamlit.testing.v1 import AppTest


APP_PATH = Path(__file__).parents[1] / "app.py"


def _source_selectbox(app: AppTest):
    return next(selectbox for selectbox in app.selectbox if selectbox.label == "Source")


def test_app_opens_on_game_setup_with_source_selection():
    app = AppTest.from_file(str(APP_PATH)).run()

    assert not app.exception
    assert [selectbox.label for selectbox in app.main.selectbox] == ["Source", "Teams"]
    assert [slider.label for slider in app.main.select_slider] == ["Cards to win"]
    assert not app.sidebar.selectbox
    assert not app.sidebar.select_slider
    assert [field.label for field in app.text_input] == ["Seat 1", "Seat 2"]
    assert "Start game" in [button.label for button in app.button]
    assert not app.sidebar.button

    source = _source_selectbox(app)
    assert list(source.options) == [
        "NPO Klassiek Top 400 (2025)",
        "Historische gebeurtenissen 1970–2026",
        "Death Metal Top 100",
    ]


def test_setup_controls_team_count_and_target():
    app = AppTest.from_file(str(APP_PATH)).run()
    app.selectbox(key="setup_seat_count").set_value(3).run()
    app.select_slider(key="setup_target").set_value(10).run()

    assert [field.label for field in app.text_input] == ["Seat 1", "Seat 2", "Seat 3"]
    app.text_input[0].set_value("The first team")
    next(button for button in app.button if button.label == "Start game").click().run()

    assert not app.exception
    game = app.session_state["game_state"]
    assert len(game.seats) == 3
    assert game.seats[0].name == "The first team"
    assert game.target == 10
    assert not app.selectbox
    assert not app.select_slider

    next(button for button in app.button if button.label == "Restart Game").click().run()
    next(button for button in app.button if button.label == "Confirm restart").click().run()

    assert not app.exception
    restarted = app.session_state["game_state"]
    assert len(restarted.seats) == 3
    assert restarted.seats[0].name == "The first team"
    assert restarted.target == 10
    assert restarted.deck_id == game.deck_id


def test_news_game_starts_reveals_and_offers_a_flag_dialog():
    app = AppTest.from_file(str(APP_PATH)).run()
    _source_selectbox(app).set_value("historie_1970_2026").run()
    next(button for button in app.button if button.label == "Start game").click().run()

    game = app.session_state["game_state"]
    assert game.deck_id == "historie_1970_2026"
    assert game.active_card["kind"] == "news"
    assert any("Read the question" in markdown.value for markdown in app.markdown)

    next(button for button in app.button if button.label == "Reveal card").click().run()

    assert app.session_state["game_state"].phase == "revealed"
    assert any("Correct." in markdown.value for markdown in app.markdown)
    assert "Flag this card" in [button.label for button in app.button]

    next(button for button in app.button if button.label == "Flag this card").click().run()

    assert any("What is wrong with this card?" in area.label for area in app.text_area)


def test_death_metal_game_starts_with_track_qr_cards():
    app = AppTest.from_file(str(APP_PATH)).run()
    _source_selectbox(app).set_value("death_metal_top_100").run()
    next(button for button in app.button if button.label == "Start game").click().run()

    game = app.session_state["game_state"]
    assert game.deck_id == "death_metal_top_100"
    assert game.active_card["kind"] == "music"
    assert game.active_card["spotify_track_id"]
    assert any("Scan the track" in markdown.value for markdown in app.markdown)
