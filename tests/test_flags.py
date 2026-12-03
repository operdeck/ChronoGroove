"""Tests for player-reported card flags and their exclusion from games."""

from datetime import UTC, datetime

import pytest

from chrono_groove.flags import (
    append_flag,
    card_identity,
    clear_flag,
    open_flag_keys,
    read_flags,
    unflagged_cards,
)


CARD = {"id": "historie-001", "event_title": "Eerste Earth Day", "year": 1970}
NOW = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)


def test_flag_lifecycle_records_reason_and_excludes_until_cleared(tmp_path):
    path = tmp_path / "card_flags.csv"

    row = append_flag("historie_1970_2026", CARD, True, "Wrong year", path=path, now=NOW)

    assert row["status"] == "open"
    assert row["card_id"] == "historie-001"
    assert row["card_title"] == "Eerste Earth Day"
    assert row["year"] == "1970"
    assert row["outcome"] == "correct"
    assert row["flagged_at"] == "2026-01-02T03:04:05+00:00"
    assert open_flag_keys(path) == {("historie_1970_2026", "historie-001")}

    with pytest.raises(ValueError, match="already flagged"):
        append_flag("historie_1970_2026", CARD, True, "Again", path=path)

    assert clear_flag("historie_1970_2026", "historie-001", "Year fixed", path=path) is True

    rows = read_flags(path)
    assert rows[0]["status"] == "cleared"
    assert rows[0]["resolution"] == "Year fixed"
    assert rows[0]["cleared_at"]
    assert open_flag_keys(path) == set()
    assert clear_flag("historie_1970_2026", "historie-001", "Again", path=path) is False


def test_flag_requires_a_reason_and_identifiers(tmp_path):
    path = tmp_path / "card_flags.csv"

    with pytest.raises(ValueError, match="short reason"):
        append_flag("deck", CARD, False, "   ", path=path)
    with pytest.raises(ValueError, match="deck and a card id"):
        append_flag("", CARD, False, "Wrong", path=path)
    with pytest.raises(ValueError, match="resolution note"):
        clear_flag("deck", "1", "  ", path=path)


def test_unflagged_cards_drops_only_open_flags_for_that_deck(tmp_path):
    path = tmp_path / "card_flags.csv"
    cards = [
        {"id": "1", "title": "One"},
        {"id": "2", "title": "Two"},
        {"id": "3", "title": "Three"},
    ]
    append_flag("music-deck", cards[1], False, "Wrong date", path=path)

    remaining = unflagged_cards(cards, "music-deck", path=path)

    assert [card["id"] for card in remaining] == ["1", "3"]
    assert [card["id"] for card in unflagged_cards(cards, "other-deck", path=path)] == ["1", "2", "3"]


def test_numeric_card_ids_are_normalized_for_matching(tmp_path):
    path = tmp_path / "card_flags.csv"
    append_flag("music-deck", {"id": 1, "title": "One"}, True, "Wrong year", path=path)

    assert open_flag_keys(path) == {("music-deck", "1")}
    assert [card["id"] for card in unflagged_cards([{"id": "001"}, {"id": "2"}], "music-deck", path)] == [
        "2"
    ]
    assert clear_flag("music-deck", "001", "Fixed", path=path) is True


def test_card_identity_prefers_event_title():
    assert card_identity({"id": 7, "title": "A work"}) == ("7", "A work")
    assert card_identity({"id": "historie-001", "event_title": "An event", "title": "x"}) == (
        "historie-001",
        "An event",
    )
