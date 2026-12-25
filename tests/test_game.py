from random import Random

import pytest

from chrono_groove.cards import qr_data_url, qr_image_bytes, spotify_code_url
from chrono_groove.catalog import DEATH_METAL_DECK_ID, DEFAULT_DECK_ID, NEWS_DECK_ID
from chrono_groove.game import (
    GameAttempt,
    GameSeat,
    GameState,
    advance_turn,
    card_is_playable,
    create_game,
    end_game,
    placement_is_correct,
    restart_game,
    reveal_card,
    void_flagged_attempt,
)
from chrono_groove.game_ui import (
    _missed_cards_markup,
    _score_card_lists,
    _score_staff_svg,
    active_timeline_key,
    correct_reveal_highlight_id,
    incorrect_reveal_highlight_id,
    practice_suggestion,
    revealed_timeline_cards,
    timeline_card_payload,
)


def card(card_id: str, year: int, *, year_status: str = "verified", kind: str = "music") -> dict:
    return {
        "id": card_id,
        "kind": kind,
        "year": year,
        "year_status": year_status,
        "playable": year_status == "verified",
        "spotify_track_id": f"track-{card_id}",
    }


def news_card(card_id: str, year: int) -> dict:
    return {
        "id": card_id,
        "kind": "news",
        "year": year,
        "playable": True,
        "event_title": f"Event {card_id}",
        "question": f"When was event {card_id}?",
        "background": f"Background for {card_id}.",
        "region": "Nederland",
        "category": "Politiek en bestuur",
        "source_url": "https://example.org/source",
        "source_title": "Example source",
    }


def game_with(seats: list[GameSeat], *, target: int = 8) -> GameState:
    return GameState(seats, target, [card("next", 1800)], 0, card("current", 1800))


def test_create_game_stores_seat_icons_and_restart_keeps_them():
    game = create_game([card("one", 1700), card("two", 1800)], ["A", "B"], seat_icons=["🎺", "🎼"], rng=Random(1))

    assert [seat.icon for seat in game.seats] == ["🎺", "🎼"]

    restarted = restart_game(game, [card("three", 1900)])

    assert [seat.icon for seat in restarted.seats] == ["🎺", "🎼"]
    assert restarted.deck_id == game.deck_id


def test_create_game_rejects_a_mismatched_icon_count():
    with pytest.raises(ValueError, match="exactly one icon"):
        create_game([card("one", 1700)], ["A", "B"], seat_icons=["🎺"])


def test_new_turn_starts_with_the_card_in_the_leftmost_position():
    game = game_with([GameSeat("A", [card("left", 1600)]), GameSeat("B")])
    game.active_card = card("first", 1500)
    game.insertion_index = 1

    reveal_card(game)
    advance_turn(game, same_seat=True)

    assert game.insertion_index == 0


def test_each_turn_and_game_uses_its_own_timeline_component_key():
    game = game_with([GameSeat("A", [card("left", 1600)]), GameSeat("B")])
    first_key = active_timeline_key(game)

    # Stable within a turn, so reruns keep the picked position...
    assert active_timeline_key(game) == first_key
    reveal_card(game)
    # ...and the revealed view shares the key, so the component stays in place.
    assert active_timeline_key(game) == first_key

    advance_turn(game, same_seat=True)

    # Streamlit replays the last value for a key, so a fresh key per turn is what
    # stops the previous choice from being read as this turn's position.
    assert active_timeline_key(game) != first_key
    assert active_timeline_key(restart_game(game, [card("other", 1700)])) != first_key


def test_create_game_randomizes_start_and_draws_only_playable_cards():
    game = create_game(
        [
            card("one", 1700),
            card("pending", 1800, year_status="pending"),
            {**card("unplayable", 1900), "playable": False},
        ],
        ["A", "B", "C"],
        rng=Random(3),
    )

    assert 0 <= game.active_seat_index < 3
    assert game.active_card["id"] == "one"
    assert game.draw_pile == []
    assert all(seat.cards == [] for seat in game.seats)
    assert game.attempts == []


def test_news_cards_are_playable_without_spotify_and_keep_their_deck():
    game = create_game(
        [news_card("news-one", 1970), news_card("news-two", 1980)],
        ["A", "B"],
        target=5,
        rng=Random(4),
        deck_id="historie_1970_2026",
    )

    assert game.active_card["kind"] == "news"
    assert "spotify_track_id" not in game.active_card
    assert game.deck_id == "historie_1970_2026"

    restarted = restart_game(game, [news_card("news-three", 1990)], rng=Random(5))

    assert restarted.deck_id == "historie_1970_2026"
    assert restarted.active_card["kind"] == "news"


def test_card_is_playable_requires_the_deck_flag_and_an_integer_year():
    assert card_is_playable({"playable": True, "year": 1970})
    assert not card_is_playable({"playable": False, "year": 1970})
    assert not card_is_playable({"playable": True, "year": ""})
    assert not card_is_playable({"playable": True})
    assert not card_is_playable({})


def test_create_game_validates_seats_target_and_names():
    catalog = [card("one", 1700)]

    with pytest.raises(ValueError):
        create_game(catalog, [], rng=Random(1))
    with pytest.raises(ValueError):
        create_game(catalog, [" ", "B"], rng=Random(1))
    with pytest.raises(ValueError):
        create_game(catalog, ["A"], target=16, rng=Random(1))


def test_create_game_requires_a_playable_card():
    with pytest.raises(ValueError, match="no verified playable cards"):
        create_game([], ["A"], rng=Random(1))
    with pytest.raises(ValueError, match="no verified playable cards"):
        create_game([{"id": "pending", "playable": False, "year": 1800}], ["A"], rng=Random(1))


def test_qr_helpers_render_a_code_only_for_a_link():
    assert qr_image_bytes("https://example.org/source").startswith(b"\x89PNG\r\n\x1a\n")
    assert qr_data_url("https://example.org/source").startswith("data:image/png;base64,")
    assert qr_image_bytes(None) is None
    assert qr_data_url("") is None


def test_music_payload_scans_on_the_question_side_and_news_payload_on_reveal():
    music = {
        **card("linked", 1700),
        "title": "A work",
        "composer": "A composer",
        "year_note": "A fact",
        "period": "Baroque",
        "genre": "Orchestral",
    }
    music_payload = timeline_card_payload(music)

    assert music_payload["kind"] == "music"
    assert music_payload["qr_face"] == "question"
    assert music_payload["qr_code"].startswith("data:image/png;base64,")
    assert music_payload["meta"] == "Baroque · Orchestral"
    assert music_payload["note"] == "A fact"
    assert music_payload["spotify_code"] == spotify_code_url(music)
    assert music_payload["spotify_code"].startswith("https://scannables.scdn.co/")
    assert spotify_code_url({}) is None

    news_payload = timeline_card_payload(news_card("event", 1980))

    assert news_payload["kind"] == "news"
    assert news_payload["question"] == "When was event event?"
    assert news_payload["qr_face"] == "reveal"
    assert news_payload["qr_code"].startswith("data:image/png;base64,")
    assert news_payload["spotify_code"] is None
    assert news_payload["title"] == "Event event"
    assert news_payload["note"] == "Background for event."
    assert news_payload["meta"] == "Nederland · Politiek en bestuur"
    assert news_payload["qr_label"] == "Example source"


@pytest.mark.parametrize(
    ("timeline", "new_card", "index", "expected"),
    [
        ([], card("new", 1700), 0, True),
        ([card("left", 1600), card("right", 1800)], card("new", 1700), 1, True),
        ([card("left", 1700), card("right", 1700)], card("new", 1700), 1, True),
        ([card("left", 1700), card("right", 1700)], card("new", 1700), 0, True),
        ([card("left", 1700), card("right", 1700)], card("new", 1700), 2, True),
        ([card("only", 1700)], card("new", 1700), 0, True),
        ([card("only", 1700)], card("new", 1700), 1, True),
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


@pytest.mark.parametrize(("correct", "winning"), [(True, False), (False, False), (True, True)])
def test_flagging_voids_the_attempt_and_its_timeline_and_score(correct, winning):
    existing = card("existing", 1700)
    game = game_with([GameSeat("A", [existing]), GameSeat("B")], target=2 if winning else 8)
    game.active_card = card("flagged", 1800 if correct else 1600)
    game.insertion_index = 1
    game.attempts.append(GameAttempt(1, card("previous", 1600), False, 0))
    assert reveal_card(game) is correct

    void_flagged_attempt(game)

    assert game.phase == "revealed"
    assert game.winner_index is None
    assert game.last_correct is None
    assert game.last_flagged
    assert game.active_seat.cards == [existing]
    assert revealed_timeline_cards(game) == [existing]
    assert [attempt.card["id"] for attempt in game.attempts] == ["previous"]
    assert correct_reveal_highlight_id(game) is None
    assert incorrect_reveal_highlight_id(game) is None
    with pytest.raises(ValueError):
        void_flagged_attempt(game)

    advance_turn(game, same_seat=True)
    assert game.active_seat_index == 0
    assert game.active_card["id"] == "next"
    assert not game.last_flagged


def test_flagged_last_card_ends_without_winner_on_advance():
    game = game_with([GameSeat("A")], target=1)
    game.draw_pile.clear()
    reveal_card(game)
    void_flagged_attempt(game)

    advance_turn(game, same_seat=True)

    assert game.phase == "ended"
    assert game.end_reason == "deck_exhausted"
    assert game.winner_index is None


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

    assert practice_suggestion([]) == "No missed cards—one clean groove per deck!"
    assert practice_suggestion([romantic, romantic, modern]) == "Practice placing Romantic-era tracks."
    assert practice_suggestion([modern]) == "Practice placing Modern/Contemporary tracks."
    assert practice_suggestion([{"period": "", "genre": "Chamber"}, {"genre": "Chamber"}]) == (
        "Practice placing Chamber tracks."
    )
    assert practice_suggestion([{"period": "", "genre": ""}, {}]) == (
        "Keep the beat: practice a few more timeline placements."
    )
    assert practice_suggestion(
        [{"category": "Ramp en ongeval"}, {"category": "Ramp en ongeval", "region": "Nederland"}]
    ) == "Practice placing ramp en ongeval events."


def test_practice_suggestions_use_the_deck_categories_and_noun():
    classical = [{"period": "Baroque", "genre": "Orchestral"}]
    metal = [{"period": "1990s", "genre": "Death metal"}]
    news = [{"category": "Politiek en bestuur", "region": "Nederland"}]

    assert practice_suggestion(classical, deck_id=DEFAULT_DECK_ID) == (
        "Practice placing Baroque-era tracks."
    )
    assert practice_suggestion(metal, deck_id=DEATH_METAL_DECK_ID) == (
        "Practice placing 1990s-era tracks."
    )
    assert practice_suggestion(news, deck_id=NEWS_DECK_ID) == (
        "Practice placing politiek en bestuur events."
    )
    assert practice_suggestion([], deck_id=NEWS_DECK_ID) == "No missed cards—one clean groove per deck!"


def test_missed_card_markup_uses_the_deck_display_fields():
    news_markup = _missed_cards_markup([news_card("event", 1980)], NEWS_DECK_ID)
    assert "Nederland · Politiek en bestuur" in news_markup

    music = {
        **card("work", 1700),
        "title": "A work",
        "composer": "A composer",
        "period": "Baroque",
        "genre": "Orchestral",
    }
    music_markup = _missed_cards_markup([music], DEFAULT_DECK_ID)
    assert "A composer · Baroque · Orchestral" in music_markup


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