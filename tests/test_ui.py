from functools import partial
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import chrono_groove.game_ui as game_ui
from chrono_groove.catalog import DECKS, DEFAULT_DECK_ID
from chrono_groove.flags import append_flag, read_flags

APP_PATH = Path(__file__).parents[1] / "app.py"


def _deck_tile(app: AppTest, deck_id: str):
    label = f"Play {DECKS[deck_id].label}"
    return next(button for button in app.button if button.label == label)


def _choose_deck(app: AppTest, deck_id: str) -> AppTest:
    """Click a deck tile, which is the whole click target on the setup page."""
    return _deck_tile(app, deck_id).click().run()


def test_app_opens_on_setup_with_a_tile_per_deck():
    app = AppTest.from_file(str(APP_PATH)).run()

    assert not app.exception
    assert [selectbox.label for selectbox in app.main.selectbox] == ["Teams"]
    assert [slider.label for slider in app.main.select_slider] == ["Cards to win"]
    assert not app.sidebar.selectbox
    assert not app.sidebar.select_slider
    assert [field.label for field in app.text_input] == ["Seat 1", "Seat 2"]
    assert [button.label for button in app.button if button.label.startswith("Play ")] == [
        "Play NPO Klassiek Top 400 (2025)",
        "Play Historische gebeurtenissen 1970–2026",
        "Play Death Metal Top 100",
    ]
    assert "Start game" in [button.label for button in app.button]
    assert not app.sidebar.button

    tiles = [markdown.value for markdown in app.markdown if 'class="deck-tile kind-' in markdown.value]
    assert len(tiles) == 3
    assert sum('class="deck-tile-art"' in tile for tile in tiles) == 3
    assert sum("deck-tile-selected" in tile for tile in tiles) == 1

    assert [group.label for group in app.main.button_group] == ["Seat 1 icon", "Seat 2 icon"]
    assert all(len(group.options) == 6 for group in app.main.button_group)


@pytest.mark.parametrize("family", ["classical", "news", "popular"])
def test_every_deck_family_has_a_palette(family):
    assert f":has(.theme-{family})" in game_ui.GAME_STYLES


def test_dark_palette_keeps_buttons_readable_on_hover():
    """Streamlit's hover tint turned dark text invisible on the black deck."""
    styles = game_ui.GAME_STYLES
    assert 'button[kind="secondary"]:hover' in styles
    assert 'button[kind="primary"]' in styles


def test_team_icon_choices_follow_the_deck_family():
    classical = game_ui.team_icons(DEFAULT_DECK_ID)
    popular = game_ui.team_icons("death_metal_top_100")
    news = game_ui.team_icons("historie_1970_2026")

    assert len(classical) == len(popular) == len(news) == 6
    assert len(set(classical) | set(popular) | set(news)) == 18
    assert classical[0].startswith("🎻")
    assert popular[0].startswith("🤘")
    assert news[0].startswith("📰")


def test_team_icons_reach_the_turn_heading_and_scoreboard():
    app = AppTest.from_file(str(APP_PATH)).run()
    next(button for button in app.button if button.label == "Start game").click().run()

    heading = next(markdown.value for markdown in app.markdown if 'class="turn-heading"' in markdown.value)
    scoreboard = next(markdown.value for markdown in app.markdown if 'class="scoreboard"' in markdown.value)
    status = next(markdown.value for markdown in app.markdown if '<div class="game-status' in markdown.value)

    assert 'class="seat-icon"' in heading
    assert scoreboard.count('class="seat-icon"') == 2
    assert 'class="seat-icon"' in status
    assert app.session_state["game_state"].active_seat.icon in status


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

    next(button for button in app.button if button.label == "Restart game").click().run()

    assert not app.exception
    restarted = app.session_state["game_state"]
    assert len(restarted.seats) == 3
    assert restarted.seats[0].name == "The first team"
    assert restarted.target == 10
    assert restarted.deck_id == game.deck_id


def test_turn_instruction_ships_a_wide_and_a_narrow_variant():
    app = AppTest.from_file(str(APP_PATH)).run()
    next(button for button in app.button if button.label == "Start game").click().run()

    instruction = next(
        markdown.value
        for markdown in app.markdown
        if '<div class="game-status' in markdown.value and "status-wide" in markdown.value
    )

    assert '<span class="status-wide">' in instruction
    assert '<span class="status-narrow">' in instruction
    assert "Scan the track with a separate phone, place the hidden card, then reveal its year" in instruction
    assert "one timeline <strong>per deck</strong>." in instruction


def test_ending_a_game_goes_straight_to_results():
    app = AppTest.from_file(str(APP_PATH)).run()
    next(button for button in app.button if button.label == "Start game").click().run()

    next(button for button in app.button if button.label == "End game").click().run()

    assert not app.exception
    assert app.session_state["game_state"].phase == "ended"
    labels = [button.label for button in app.button]
    assert not [label for label in labels if "Confirm" in label or "Keep playing" in label]
    assert "Restart same game with same teams" in labels
    assert "New setup" in labels
    assert any("Results" in markdown.value for markdown in app.markdown)


def test_new_setup_returns_to_the_deck_tiles():
    app = AppTest.from_file(str(APP_PATH)).run()
    next(button for button in app.button if button.label == "Start game").click().run()
    next(button for button in app.button if button.label == "End game").click().run()
    next(button for button in app.button if button.label == "New setup").click().run()

    assert app.session_state["game_state"] is None
    assert [button.label for button in app.button if button.label.startswith("Play ")] == [
        "Play NPO Klassiek Top 400 (2025)",
        "Play Historische gebeurtenissen 1970–2026",
        "Play Death Metal Top 100",
    ]


    app = AppTest.from_file(str(APP_PATH)).run()
    _choose_deck(app, "historie_1970_2026")
    next(button for button in app.button if button.label == "Start game").click().run()

    game = app.session_state["game_state"]
    assert game.deck_id == "historie_1970_2026"
    assert game.active_card["kind"] == "news"
    assert any("Read the question" in markdown.value for markdown in app.markdown)

    next(button for button in app.button if button.label == "Reveal card").click().run()

    assert app.session_state["game_state"].phase == "revealed"
    assert any("Correct." in markdown.value for markdown in app.markdown)
    assert [[button.label for button in column.button] for column in app.get("column")[:3]] == [
        ["Same team plays again"],
        ["Next team"],
        ["Flag this card"],
    ]

    next(button for button in app.button if button.label == "Flag this card").click().run()

    assert any("What is wrong with this card?" in area.label for area in app.text_area)


def _reveal_and_advance(app: AppTest) -> None:
    next(button for button in app.button if button.label == "Reveal card").click().run()
    for label in ("Next turn", "Next team"):
        if any(button.label == label for button in app.button):
            next(button for button in app.button if button.label == label).click().run()
            return
    raise AssertionError("The revealed turn offers no way to advance")


def test_a_new_card_starts_at_the_leftmost_slot_after_a_placed_card(monkeypatch):
    """A stored position must not move the next turn's card.

    Streamlit returns a custom component's last value for the same key on every
    rerun, and the frontend never reports the reset it is handed, so Python can
    read a previous turn's slot back. ``browser_like_placement`` reproduces that
    contract here; with one fixed component key this test fails.
    """
    stored: dict[str, int] = {}

    def browser_like_placement(cards, new_card, selected_index, key, **_kwargs):
        return stored.setdefault(key, selected_index)

    monkeypatch.setattr(game_ui, "timeline_placement", browser_like_placement)

    app = AppTest.from_file(str(APP_PATH)).run()
    app.selectbox(key="setup_seat_count").set_value(1).run()
    next(button for button in app.button if button.label == "Start game").click().run()

    # Turn 1 places the first card, leaving one card on the timeline.
    _reveal_and_advance(app)
    game = app.session_state["game_state"]
    assert game.turn_number == 2
    assert len(game.active_seat.cards) == 1

    # The player drops the card on the second slot.
    stored[game_ui.active_timeline_key(game)] = 1
    app.run()
    assert app.session_state["game_state"].insertion_index == 1

    _reveal_and_advance(app)

    # The previous turn's slot must not become the new card's start position.
    assert app.session_state["game_state"].turn_number == 3
    assert app.session_state["game_state"].insertion_index == 0


def test_solo_turn_and_flag_share_the_action_row():
    app = AppTest.from_file(str(APP_PATH)).run()
    app.selectbox(key="setup_seat_count").set_value(1).run()
    next(button for button in app.button if button.label == "Start game").click().run()
    next(button for button in app.button if button.label == "Reveal card").click().run()

    assert not app.exception
    assert [[button.label for button in column.button] for column in app.get("column")[:2]] == [
        ["Next turn"],
        ["Flag this card"],
    ]


@pytest.mark.parametrize(("target", "next_action"), [(1, "Same team plays again"), (8, "Next team")])
def test_flagging_card_voids_attempt_and_prioritizes_same_team(tmp_path, monkeypatch, target, next_action):
    flags_path = tmp_path / "flags.csv"
    monkeypatch.setattr(game_ui, "append_flag", partial(append_flag, path=flags_path))
    app = AppTest.from_file(str(APP_PATH)).run()
    app.select_slider(key="setup_target").set_value(target).run()
    next(button for button in app.button if button.label == "Start game").click().run()
    game = app.session_state["game_state"]
    seat = game.active_seat_index
    flagged_id = game.active_card["id"]
    next(button for button in app.button if button.label == "Reveal card").click().run()
    assert game.phase == ("complete" if target == 1 else "revealed")
    next(button for button in app.button if button.label == "Flag this card").click().run()

    app.text_area[0].set_value("Incorrect year")
    next(button for button in app.button if button.label == "Save flag").click().run()

    assert not app.exception
    assert game.phase == "revealed"
    assert game.winner_index is None
    assert not game.active_seat.cards
    assert not game.attempts
    assert read_flags(flags_path)[0]["outcome"] == "correct"
    assert any("Card flagged and removed" in item.value for item in app.markdown)
    assert app.get("component_instance")
    assert not any(button.label == "Flag this card" for button in app.button)
    same = next(button for button in app.button if button.label == "Same team plays again")
    next_team = next(button for button in app.button if button.label == "Next team")
    assert same.proto.type == "primary"
    assert next_team.proto.type == "secondary"

    next(button for button in app.button if button.label == next_action).click().run()
    assert not app.exception
    assert game.active_seat_index == (seat if target == 1 else (seat + 1) % len(game.seats))
    assert game.active_card["id"] != flagged_id
    assert game.phase == "playing"


def test_failed_flag_save_keeps_game_unchanged(tmp_path, monkeypatch):
    flags_path = tmp_path / "flags.csv"
    monkeypatch.setattr(game_ui, "append_flag", partial(append_flag, path=flags_path))
    app = AppTest.from_file(str(APP_PATH)).run()
    next(button for button in app.button if button.label == "Start game").click().run()
    next(button for button in app.button if button.label == "Reveal card").click().run()
    game = app.session_state["game_state"]
    next(button for button in app.button if button.label == "Flag this card").click().run()
    next(button for button in app.button if button.label == "Save flag").click().run()

    assert not app.exception
    assert app.error
    assert game.phase == "revealed"
    assert len(game.active_seat.cards) == 1
    assert len(game.attempts) == 1
    assert not flags_path.exists()


@pytest.mark.parametrize(
    ("deck_id", "symbol"),
    [
        ("npo_klassiek_top_400_2025", "treble clef"),
        ("death_metal_top_100", "skull"),
        ("historie_1970_2026", "megaphone"),
    ],
)
def test_score_staff_uses_deck_family_symbol_and_keeps_notes(deck_id, symbol):
    app = AppTest.from_file(str(APP_PATH)).run()
    _choose_deck(app, deck_id)
    next(button for button in app.button if button.label == "Start game").click().run()
    next(button for button in app.button if button.label == "Reveal card").click().run()

    assert not app.exception
    score = next(item.value for item in app.markdown if 'class="scoreboard"' in item.value)
    assert f'aria-label="1 note on a staff with {symbol}"' in score
    assert f'aria-label="0 notes on a staff with {symbol}"' in score
    assert score.count('class="score-note"') == 1


def test_death_metal_game_starts_with_track_qr_cards():
    app = AppTest.from_file(str(APP_PATH)).run()
    _choose_deck(app, "death_metal_top_100")
    next(button for button in app.button if button.label == "Start game").click().run()

    game = app.session_state["game_state"]
    assert game.deck_id == "death_metal_top_100"
    assert game.active_card["kind"] == "music"
    assert game.active_card["spotify_track_id"]
    assert any("Scan the track" in markdown.value for markdown in app.markdown)
