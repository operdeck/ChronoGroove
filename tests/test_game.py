from random import Random

import pytest

from chrono_groove.game import (
    GameAttempt,
    GameSeat,
    GameState,
    advance_turn,
    create_game,
    end_game,
    placement_is_correct,
    reveal_card,
    restart_game,
    set_insertion_index,
)
from chrono_groove.game_ui import (
    _qr_data_url,
    _qr_image_bytes,
    _score_card_lists,
    _score_staff_svg,
    correct_reveal_highlight_id,
    incorrect_reveal_highlight_id,
    practice_suggestion,
    revealed_timeline_cards,
    timeline_card_payload,
)


def card(card_id: str, year: int, *, year_status: str = "verified") -> dict:
    return {
        "id": card_id,
        "year": year,
        "year_status": year_status,
        "spotify_track_id": f"track-{card_id}",
    }


def game_with(seats: list[GameSeat], *, target: int = 8) -> GameState:
    return GameState(seats, target, [card("next", 1800)], 0, card("current", 1800))


def test_create_game_randomizes_start_and_draws_only_verified_playable_cards():
    game = create_game(
        [card("one", 1700), card("pending", 1800, year_status="pending"), {**card("no-track", 1900), "spotify_track_id": ""}],
        ["A", "B", "C"],
        rng=Random(3),
    )

    assert 0 <= game.active_seat_index < 3
    assert game.active_card["id"] == "one"
    assert game.draw_pile == []
    assert all(seat.cards == [] for seat in game.seats)
    assert game.attempts == []


def test_create_game_validates_seats_target_and_names():
    catalog = [card("one", 1700)]

    with pytest.raises(ValueError):
        create_game(catalog, [], rng=Random(1))
    with pytest.raises(ValueError):
        create_game(catalog, [" ", "B"], rng=Random(1))
    with pytest.raises(ValueError):
        create_game(catalog, ["A"], target=16, rng=Random(1))


def test_game_qr_helpers_create_scan_code_only_for_linked_cards():
    linked_card = {
        **card("linked", 1700),
        "title": "A work",
        "composer": "A composer",
        "year_note": "A fact",
    }
    qr_image = _qr_image_bytes(linked_card)

    assert qr_image.startswith(b"\x89PNG\r\n\x1a\n")
    assert _qr_data_url(linked_card).startswith("data:image/png;base64,")
    assert timeline_card_payload(linked_card)["qr_code"].startswith("data:image/png;base64,")
    assert _qr_image_bytes({}) is None
    assert _qr_data_url({}) is None


@pytest.mark.parametrize(
    ("timeline", "new_card", "index", "expected"),
    [
        ([], card("new", 1700), 0, True),
        ([card("left", 1600), card("right", 1800)], card("new", 1700), 1, True),
        ([card("left", 1700), card("right", 1700)], card("new", 1700), 1, True),
        ([card("left", 1600)], card("new", 1500), 1, False),
        ([card("right", 1600)], card("new", 1700), 0, False),
    ],
)
def test_placement_uses_neighbor_years(timeline, new_card, index, expected):
    assert placement_is_correct(timeline, new_card, index) is expected


def test_wrong_reveal_keeps_timeline_and_correct_reveal_can_win():
    seats = [GameSeat("A", [card("left", 1600), card("right", 1800)]), GameSeat("B")]
    game = game_with(seats)
    game.active_card = card("wrong", 1900)
    game.insertion_index = 1

    assert reveal_card(game) is False
    assert [item["id"] for item in game.active_seat.cards] == ["left", "right"]
    assert [item["id"] for item in revealed_timeline_cards(game)] == ["left", "wrong", "right"]
    assert game.phase == "revealed"
    advance_turn(game)
    assert game.active_seat.name == "B"
    assert game.active_card["id"] == "next"
    assert game.phase == "playing"
    assert [item["id"] for item in revealed_timeline_cards(game)] == []

    game.target = 1
    game.active_card = card("winner", 1700)
    game.insertion_index = 0
    assert reveal_card(game) is True
    assert game.phase == "complete"
    assert game.winner_index == 1


def test_correct_reveal_highlights_the_placed_card_until_the_next_turn():
    game = game_with([GameSeat("A"), GameSeat("B")])
    game.active_card = card("correct", 1700)
    game.insertion_index = 0

    assert reveal_card(game) is True
    assert game.phase == "revealed"
    assert correct_reveal_highlight_id(game) == "correct"
    assert incorrect_reveal_highlight_id(game) is None

    advance_turn(game)

    assert game.phase == "playing"
    assert correct_reveal_highlight_id(game) is None


def test_wrong_reveal_marks_the_rejected_card_until_the_next_turn():
    game = game_with([GameSeat("A", [card("left", 1600)])])
    game.active_card = card("wrong", 1500)
    game.insertion_index = 1

    assert reveal_card(game) is False
    assert correct_reveal_highlight_id(game) is None
    assert incorrect_reveal_highlight_id(game) == "wrong"

    advance_turn(game)

    assert game.phase == "playing"
    assert incorrect_reveal_highlight_id(game) is None


def test_winning_card_keeps_its_highlight_on_the_completion_screen():
    game = game_with([GameSeat("A")], target=1)
    game.active_card = card("winner", 1700)
    game.insertion_index = 0

    assert reveal_card(game) is True
    assert game.phase == "complete"
    assert correct_reveal_highlight_id(game) == "winner"
    assert incorrect_reveal_highlight_id(game) is None


def test_restart_clears_attempt_history_and_scores():
    game = game_with([GameSeat("A")], target=5)
    game.active_card = card("placed", 1700)
    game.insertion_index = 0
    assert reveal_card(game) is True
    assert len(game.attempts) == 1

    restarted = restart_game(game, [card("fresh", 1800)], rng=Random(1))

    assert restarted.attempts == []
    assert restarted.seats[0].cards == []


def test_reveal_records_correct_and_incorrect_attempts_for_results():
    game = game_with([GameSeat("A"), GameSeat("B")])
    game.active_card = card("good", 1700)
    game.insertion_index = 0

    assert reveal_card(game) is True
    assert len(game.attempts) == 1
    first = game.attempts[0]
    assert isinstance(first, GameAttempt)
    assert first.seat_index == 0
    assert first.card["id"] == "good"
    assert first.correct is True
    assert first.turn_number == 1

    advance_turn(game, same_seat=True)
    game.active_card = card("bad", 1600)
    game.insertion_index = 1
    assert reveal_card(game) is False
    assert len(game.attempts) == 2
    second = game.attempts[1]
    assert second.seat_index == 0
    assert second.card["id"] == "bad"
    assert second.correct is False
    assert second.turn_number == 2


def test_score_staff_draws_one_note_per_accepted_card_up_to_15():
    assert _score_staff_svg(0).count("<ellipse") == 0
    assert _score_staff_svg(1).count("<ellipse") == 1
    assert _score_staff_svg(15).count("<ellipse") == 15
    assert _score_staff_svg(99).count("<ellipse") == 15


def test_practice_suggestions_use_missed_card_metadata_with_fallbacks():
    romantic = {"period": "Romantic", "genre": "Orchestral"}
    modern = {"period": "Modern/Contemporary", "genre": "Chamber"}

    assert practice_suggestion([]) == "No missed cards—keep the groove going!"
    assert practice_suggestion([romantic, romantic, modern]) == "Practice placing Romantic-era tracks."
    assert practice_suggestion([modern]) == "Practice placing Modern/Contemporary tracks."
    assert practice_suggestion([{"period": "", "genre": "Chamber"}, {"genre": "Chamber"}]) == (
        "Practice placing Chamber tracks."
    )
    assert practice_suggestion([{"period": "", "genre": ""}, {}]) == (
        "Keep the beat: practice a few more timeline placements."
    )


def test_score_card_lists_show_won_and_lost_cards_without_repeating_counts():
    game = game_with([GameSeat("A", [{**card("won", 1700), "title": "Won work"}])])
    game.attempts = [GameAttempt(0, {**card("lost", 1600), "title": "Lost work"}, False, 1)]

    markup = _score_card_lists(game, 0)

    assert "Won" in markup and "1700" in markup and "Won work" in markup
    assert "Lost" in markup and "1600" in markup and "Lost work" in markup
    assert "1 card" not in markup and "0 cards" not in markup


def test_end_game_has_no_winner_and_cannot_be_ended_twice():
    game = game_with([GameSeat("A"), GameSeat("B")])

    end_game(game)

    assert game.phase == "ended"
    assert game.end_reason == "ended_by_players"
    assert game.winner_index is None
    with pytest.raises(ValueError):
        end_game(game)


def test_same_team_replay_keeps_seat_and_draws_next_card():
    game = game_with([GameSeat("A"), GameSeat("B")])
    game.phase = "revealed"
    game.last_correct = False

    advance_turn(game, same_seat=True)

    assert game.active_seat.name == "A"
    assert game.active_card["id"] == "next"
    assert game.turn_number == 2
    assert game.phase == "playing"


def test_restart_keeps_seats_and_target_but_resets_game_progress():
    seats = [GameSeat("A", [card("owned", 1700)]), GameSeat("B", [card("also-owned", 1800)])]
    game = game_with(seats, target=5)
    game.phase = "complete"
    game.winner_index = 0
    game.last_correct = True
    catalog = [card("fresh-one", 1600), card("fresh-two", 1900)]

    restarted = restart_game(game, catalog, rng=Random(5))

    assert [seat.name for seat in restarted.seats] == ["A", "B"]
    assert all(seat.cards == [] for seat in restarted.seats)
    assert restarted.target == 5
    assert restarted.phase == "playing"
    assert restarted.winner_index is None
    assert restarted.last_correct is None
    assert restarted.turn_number == 1
    assert restarted.active_card["id"] in {"fresh-one", "fresh-two"}
    assert restarted.active_card["id"] not in {card["id"] for card in restarted.draw_pile}