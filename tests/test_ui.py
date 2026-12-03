from pathlib import Path

from streamlit.testing.v1 import AppTest


APP_PATH = Path(__file__).parents[1] / "app.py"


def test_app_opens_on_game_setup_with_sidebar_controls():
    app = AppTest.from_file(str(APP_PATH)).run()

    assert not app.radio
    assert app.session_state["app_view"] == "Game"
    assert [selectbox.label for selectbox in app.sidebar.selectbox] == ["Teams"]
    assert [slider.label for slider in app.sidebar.select_slider] == ["Cards to win"]
    assert [field.label for field in app.text_input] == ["Seat 1", "Seat 2"]
    assert [button.label for button in app.sidebar.button] == ["Browse the decks"]
    assert "Start game" in [button.label for button in app.button]


def test_setup_sidebar_controls_team_count_and_target():
    app = AppTest.from_file(str(APP_PATH)).run()
    app.sidebar.selectbox[0].set_value(3).run()
    app.sidebar.select_slider[0].set_value(10).run()

    assert [field.label for field in app.text_input] == ["Seat 1", "Seat 2", "Seat 3"]
    assert any(
        "3 teams · target 10 cards · deck: NPO Klassiek Top 400 (2025)" in caption.value
        for caption in app.caption
    )


def test_deck_picker_offers_the_playlist_and_the_news_collection():
    app = AppTest.from_file(str(APP_PATH)).run()
    app.sidebar.button[0].click().run()

    picker = app.sidebar.selectbox[0]
    assert picker.label == "Deck"
    assert list(picker.options) == [
        "NPO Klassiek Top 400 (2025)",
        "Historische gebeurtenissen 1970–2026",
        "Death Metal Top 100",
    ]
    assert app.session_state["selected_deck_id"] == "npo_klassiek_top_400_2025"
    assert "QRSong handoff" in [subheader.value for subheader in app.subheader]


def test_a_news_game_starts_reveals_and_restarts_on_the_news_deck():
    app = AppTest.from_file(str(APP_PATH)).run()
    app.sidebar.button[0].click().run()
    app.sidebar.selectbox[0].set_value("historie_1970_2026").run()
    app.sidebar.button[0].click().run()

    next(button for button in app.button if button.label == "Start game").click().run()

    game = app.session_state["game_state"]
    assert game.deck_id == "historie_1970_2026"
    assert game.active_card["kind"] == "news"
    assert any("Read the question" in markdown.value for markdown in app.markdown)

    next(button for button in app.button if button.label == "Reveal card").click().run()

    assert app.session_state["game_state"].phase == "revealed"
    assert any("Correct." in markdown.value for markdown in app.markdown)

    next(button for button in app.button if button.label == "Restart Game").click().run()
    next(button for button in app.button if button.label == "Confirm restart").click().run()

    restarted = app.session_state["game_state"]
    assert restarted.deck_id == "historie_1970_2026"
    assert restarted.attempts == []


def test_a_death_metal_game_starts_with_track_qr_cards():
    app = AppTest.from_file(str(APP_PATH)).run()
    app.sidebar.button[0].click().run()
    app.sidebar.selectbox[0].set_value("death_metal_top_100").run()

    assert app.session_state["selected_deck_id"] == "death_metal_top_100"
    assert any("Showing 100 of 100 works" in caption.value for caption in app.caption)
    assert "QRSong handoff" in [subheader.value for subheader in app.subheader]

    app.sidebar.button[0].click().run()
    next(button for button in app.button if button.label == "Start game").click().run()

    game = app.session_state["game_state"]
    assert game.deck_id == "death_metal_top_100"
    assert game.active_card["kind"] == "music"
    assert game.active_card["spotify_track_id"]
    assert any("Scan the track" in markdown.value for markdown in app.markdown)


def test_selecting_the_news_deck_renders_events_without_the_qrsong_export():
    app = AppTest.from_file(str(APP_PATH)).run()
    app.sidebar.button[0].click().run()
    app.sidebar.selectbox[0].set_value("historie_1970_2026").run()

    assert app.session_state["selected_deck_id"] == "historie_1970_2026"
    assert any("Showing 202 of 202 events" in caption.value for caption in app.caption)
    assert "QRSong handoff" not in [subheader.value for subheader in app.subheader]
    link_labels = {str(link.proto.label) for link in app.get("link_button")}
    assert link_labels == {"Primary source"}
    assert any("Verified events" in metric.label for metric in app.metric)

