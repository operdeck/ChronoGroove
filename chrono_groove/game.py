"""Authoritative game state and rules for the shared-screen timeline game."""

from dataclasses import dataclass, field
from random import Random, SystemRandom
from uuid import uuid4

MIN_TARGET = 1
MAX_TARGET = 15
MAX_SEATS = 5
ACTIVE_PHASES = {"playing", "revealed"}


@dataclass
class GameSeat:
    name: str
    cards: list[dict] = field(default_factory=list)
    icon: str = ""


@dataclass
class GameAttempt:
    seat_index: int
    card: dict
    correct: bool
    turn_number: int


@dataclass
class GameState:
    seats: list[GameSeat]
    target: int
    draw_pile: list[dict]
    active_seat_index: int
    active_card: dict
    insertion_index: int = 0
    phase: str = "playing"
    last_correct: bool | None = None
    last_flagged: bool = False
    winner_index: int | None = None
    end_reason: str | None = None
    turn_number: int = 1
    attempts: list[GameAttempt] = field(default_factory=list)
    deck_id: str | None = None
    # Identifies this game instance so UI component keys (and anything else that
    # must reset per game) never collide with a finished or restarted game.
    instance_id: str = field(default_factory=lambda: uuid4().hex)

    @property
    def active_seat(self) -> GameSeat:
        return self.seats[self.active_seat_index]


def card_is_playable(row: dict) -> bool:
    """A card may enter a game when its deck marked it playable and its year is an integer."""
    if not row.get("playable"):
        return False
    try:
        int(row["year"])
    except (KeyError, TypeError, ValueError):
        return False
    return True


def create_game(
    catalog: list[dict],
    seat_names: list[str],
    target: int = 8,
    rng: Random | SystemRandom | None = None,
    deck_id: str | None = None,
    seat_icons: list[str] | None = None,
) -> GameState:
    if not 1 <= len(seat_names) <= MAX_SEATS:
        raise ValueError(f"A game requires 1 to {MAX_SEATS} seats")
    if not MIN_TARGET <= target <= MAX_TARGET:
        raise ValueError(f"The target must be between {MIN_TARGET} and {MAX_TARGET}")

    normalized_names = [name.strip() for name in seat_names]
    if any(not name for name in normalized_names):
        raise ValueError("Every seat must have a name")
    icons = list(seat_icons or [""] * len(normalized_names))
    if len(icons) != len(normalized_names):
        raise ValueError("Every seat needs exactly one icon entry")

    draw_pile = [dict(row) for row in catalog if card_is_playable(row)]
    if not draw_pile:
        raise ValueError("The deck has no verified playable cards")

    randomizer = rng or SystemRandom()
    randomizer.shuffle(draw_pile)
    seats = [GameSeat(name, icon=icon) for name, icon in zip(normalized_names, icons, strict=True)]
    active_seat_index = randomizer.randrange(len(seats))
    active_card = draw_pile.pop()
    return GameState(seats, target, draw_pile, active_seat_index, active_card, deck_id=deck_id)


def restart_game(
    game: GameState,
    catalog: list[dict],
    rng: Random | SystemRandom | None = None,
) -> GameState:
    """Start a fresh shuffled game while retaining seats, target, and deck."""
    return create_game(
        catalog,
        [seat.name for seat in game.seats],
        target=game.target,
        rng=rng,
        deck_id=game.deck_id,
        seat_icons=[seat.icon for seat in game.seats],
    )


def set_insertion_index(game: GameState, index: int) -> None:
    if game.phase != "playing":
        raise ValueError("A card can only be positioned during an active turn")
    if not 0 <= index <= len(game.active_seat.cards):
        raise ValueError("The insertion position is outside the active timeline")
    game.insertion_index = index


def placement_is_correct(timeline: list[dict], card: dict, index: int) -> bool:
    if not 0 <= index <= len(timeline):
        raise ValueError("The insertion position is outside the timeline")

    year = int(card["year"])
    previous_year = int(timeline[index - 1]["year"]) if index > 0 else None
    next_year = int(timeline[index]["year"]) if index < len(timeline) else None
    return (previous_year is None or previous_year <= year) and (next_year is None or year <= next_year)


def reveal_card(game: GameState) -> bool:
    if game.phase != "playing":
        raise ValueError("There is no unrevealed card to check")

    is_correct = placement_is_correct(game.active_seat.cards, game.active_card, game.insertion_index)
    game.last_correct = is_correct
    game.attempts.append(
        GameAttempt(
            seat_index=game.active_seat_index,
            card=dict(game.active_card),
            correct=is_correct,
            turn_number=game.turn_number,
        )
    )
    if is_correct:
        game.active_seat.cards.insert(game.insertion_index, game.active_card)
        if len(game.active_seat.cards) >= game.target:
            game.phase = "complete"
            game.winner_index = game.active_seat_index
            return True
    game.phase = "revealed"
    return is_correct


def void_flagged_attempt(game: GameState) -> None:
    """Remove the current revealed attempt and undo its effect on the game."""
    if game.phase not in {"revealed", "complete"} or game.last_flagged or game.last_correct is None:
        raise ValueError("Only the current revealed card can be flagged")
    if (
        not game.attempts
        or game.attempts[-1].turn_number != game.turn_number
        or game.attempts[-1].seat_index != game.active_seat_index
        or game.attempts[-1].card != game.active_card
        or game.attempts[-1].correct != game.last_correct
    ):
        raise ValueError("The current reveal has no matching attempt")
    if game.last_correct:
        if (
            not 0 <= game.insertion_index < len(game.active_seat.cards)
            or game.active_seat.cards[game.insertion_index] != game.active_card
        ):
            raise ValueError("The current card is missing from the timeline")
        game.active_seat.cards.pop(game.insertion_index)
    game.attempts.pop()
    game.last_flagged = True
    game.last_correct = None
    game.winner_index = None
    game.phase = "revealed"


def advance_turn(game: GameState, *, same_seat: bool = False) -> None:
    if game.phase != "revealed":
        raise ValueError("The current card must be revealed before advancing")
    if not game.draw_pile:
        game.phase = "ended"
        game.end_reason = "deck_exhausted"
        return

    if not same_seat:
        game.active_seat_index = (game.active_seat_index + 1) % len(game.seats)
    game.active_card = game.draw_pile.pop()
    game.insertion_index = 0
    game.last_correct = None
    game.last_flagged = False
    game.turn_number += 1
    game.phase = "playing"


def end_game(game: GameState) -> None:
    if game.phase not in ACTIVE_PHASES:
        raise ValueError("Only an active game can be ended")
    game.phase = "ended"
    game.end_reason = "ended_by_players"