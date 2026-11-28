"""Shared-screen Streamlit interface for starting and playing a game."""

from base64 import b64encode
from html import escape
from io import BytesIO

import qrcode
import streamlit as st

from .cards import spotify_track_url
from .catalog import DEFAULT_TRACKLIST_ID, load_catalog
from .game import (
    MAX_SEATS,
    MAX_TARGET,
    GameState,
    advance_turn,
    change_target,
    create_game,
    end_game,
    reveal_card,
    restart_game,
    set_insertion_index,
)
from .timeline_placement import timeline_placement


GAME_STYLES = """
.game-heading { margin: 1.5rem 0 .3rem; font-family: 'Playfair Display', serif; color: #17221f; }
.game-summary { color: #52605a; font-weight: 700; }
.opponent-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: .65rem; margin: .5rem 0 1.5rem; }
.opponent-seat { min-width: 0; padding: .65rem .75rem; border-bottom: 2px solid #a5b49a; background: rgba(255, 253, 248, .6); }
.opponent-name { color: #52605a; font-size: .78rem; font-weight: 700; text-transform: uppercase; }
.opponent-score { color: #c95f3d; font-family: 'Playfair Display', serif; font-size: 1.5rem; }
.opponent-card { overflow: hidden; color: #52605a; font-size: .72rem; line-height: 1.3; text-overflow: ellipsis; white-space: nowrap; }
.opponent-card-composer { overflow: hidden; color: #66716b; font-size: .68rem; line-height: 1.3; text-overflow: ellipsis; white-space: nowrap; }
.result-wrong { padding: .8rem 1rem; color: #7b3024; background: #f5dfd9; border-left: 4px solid #b34a37; }
.result-correct { padding: .8rem 1rem; color: #29492f; background: #e4eadf; border-left: 4px solid #567958; }
"""


def render_game_view() -> None:
    st.markdown(f"<style>{GAME_STYLES}</style>", unsafe_allow_html=True)
    st.markdown(
        '<div class="hero"><div class="eyebrow">Shared-screen game</div><h1>Build the timeline</h1><p>Scan the track with a separate phone, place the hidden card, then reveal its year.</p></div>',
        unsafe_allow_html=True,
    )
    game: GameState | None = st.session_state.get("game_state")
    if game is None:
        _render_setup()
        return

    if game.phase in {"playing", "revealed"}:
        _render_target_selector(game)

    if game.phase == "playing":
        _render_active_turn(game)
    elif game.phase == "revealed":
        _render_revealed_turn(game)
    elif game.phase == "complete":
        _render_complete_game(game)
    else:
        _render_ended_game(game)

    _render_game_controls(game)


def _render_setup() -> None:
    st.subheader("Set up a game")
    seat_count = st.selectbox("Players or teams", range(1, MAX_SEATS + 1), index=1, key="setup_seat_count")
    with st.form("game_setup"):
        names = [st.text_input(f"Seat {index + 1}", value=f"Team {index + 1}", key=f"setup_name_{index}") for index in range(seat_count)]
        target = st.select_slider("Cards to win", options=range(1, MAX_TARGET + 1), value=8, key="setup_target")
        submitted = st.form_submit_button("Start game", type="primary")
    if submitted:
        tracklist_id = st.session_state.get("selected_tracklist_id", DEFAULT_TRACKLIST_ID)
        try:
            catalog = load_catalog(tracklist_id).iter_rows(named=True)
            game = create_game(list(catalog), names, target)
        except ValueError as error:
            st.error(str(error))
            return
        st.session_state.game_state = game
        st.session_state.game_tracklist_id = tracklist_id
        st.session_state.end_game_confirmation = False
        st.session_state.pop("live_target", None)
        st.rerun()


def _render_target_selector(game: GameState) -> None:
    highest_score = max(len(seat.cards) for seat in game.seats)
    minimum_target = max(1, highest_score + 1)
    options = tuple(range(minimum_target, MAX_TARGET + 1))
    st.markdown(f'<div class="game-summary">Target: {game.target} cards</div>', unsafe_allow_html=True)
    target = st.select_slider(
        "Cards to win",
        options=options,
        value=game.target,
        key="live_target",
    )
    if target != game.target:
        change_target(game, target)


def _render_active_turn(game: GameState) -> None:
    seat = game.active_seat
    st.markdown(f'<h2 class="game-heading">{escape(seat.name)}\'s turn</h2>', unsafe_allow_html=True)
    st.caption(f"Collection: {len(seat.cards)} / {game.target}")

    qr_data_url = _qr_data_url(game.active_card)

    timeline_cards = [
        {**timeline_card_payload(card), "id": f"{game.turn_number}-{card['id']}"}
        for card in seat.cards
    ]
    proposed_index = timeline_placement(
        timeline_cards,
        {"id": str(game.active_card["id"])},
        game.insertion_index,
        key=f"timeline-placement-{game.turn_number}",
        qr_code=qr_data_url,
    )
    if isinstance(proposed_index, int) and not isinstance(proposed_index, bool):
        set_insertion_index(game, proposed_index)

    if st.button("Reveal card", type="primary", use_container_width=True):
        reveal_card(game)
        st.rerun()

    _render_other_seats(game)


def _render_revealed_turn(game: GameState) -> None:
    seat = game.active_seat
    if game.last_correct:
        st.markdown(
            f'<div class="result-correct">Correct. {escape(seat.name)} collected the card.</div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            '<div class="result-wrong">Not quite. The card is revealed but was not added to the collection.</div>',
            unsafe_allow_html=True,
        )
        st.markdown('<h3 class="game-heading">Revealed card</h3>', unsafe_allow_html=True)
        _render_read_only_timeline(
            [game.active_card],
            key=f"wrong-card-{game.turn_number}",
            highlight_id=incorrect_reveal_highlight_id(game),
            highlight_status="incorrect",
        )

    _render_full_timeline(
        seat.name,
        seat.cards,
        key=f"revealed-seat-{game.active_seat_index}",
        highlight_id=correct_reveal_highlight_id(game),
    )
    _render_other_seats(game)
    if len(game.seats) == 1:
        if st.button("Next turn", type="primary"):
            advance_turn(game)
            st.rerun()
        return

    same_team_column, next_team_column = st.columns(2)
    if same_team_column.button("Same team plays again"):
        advance_turn(game, same_seat=True)
        st.rerun()
    if next_team_column.button("Next team", type="primary"):
        advance_turn(game)
        st.rerun()


def correct_reveal_highlight_id(game: GameState) -> str | None:
    """Return the card just added by a correct reveal while it should stand out."""
    if game.phase == "complete" or (game.phase == "revealed" and game.last_correct):
        return str(game.active_card["id"])
    return None


def incorrect_reveal_highlight_id(game: GameState) -> str | None:
    """Return the rejected card while its incorrect reveal is still showing."""
    if game.phase == "revealed" and game.last_correct is False:
        return str(game.active_card["id"])
    return None


def _render_complete_game(game: GameState) -> None:
    winner = game.seats[game.winner_index]
    card_label = "card" if len(winner.cards) == 1 else "cards"
    st.success(f"{winner.name} wins with {len(winner.cards)} {card_label}!")
    _render_all_timelines(game, highlight_id=correct_reveal_highlight_id(game))


def _render_ended_game(game: GameState) -> None:
    st.info("Game ended. No winner was declared.")
    _render_all_timelines(game)


def _render_full_timeline(
    name: str,
    cards: list[dict],
    *,
    key: str,
    highlight_id: str | None = None,
) -> None:
    st.markdown(
        f'<h3 class="game-heading">{escape(name)}\'s timeline</h3>',
        unsafe_allow_html=True,
    )
    _render_read_only_timeline(cards, key=key, highlight_id=highlight_id)


def _render_read_only_timeline(
    cards: list[dict],
    *,
    key: str,
    highlight_id: str | None = None,
    highlight_status: str | None = None,
) -> None:
    if not cards:
        return
    timeline_placement(
        [timeline_card_payload(card) for card in cards],
        None,
        0,
        key=f"read-only-{key}",
        read_only=True,
        highlight_id=highlight_id,
        highlight_status=highlight_status,
    )


def timeline_card_payload(card: dict) -> dict:
    return {
        "id": str(card["id"]),
        "year": card["year"],
        "title": card["title"],
        "composer": card["composer"],
        "year_note": card["year_note"],
        "period": card.get("period", ""),
        "genre": card.get("genre", ""),
        "recording": card.get("spotify_recording", ""),
        "qr_code": _qr_data_url(card),
    }


def _qr_image_bytes(card: dict) -> bytes | None:
    track_url = spotify_track_url(card)
    if not track_url:
        return None
    qr_image = BytesIO()
    qrcode.make(track_url).save(qr_image, format="PNG")
    return qr_image.getvalue()


def _qr_data_url(card: dict) -> str | None:
    qr_image = _qr_image_bytes(card)
    if qr_image is None:
        return None
    return f"data:image/png;base64,{b64encode(qr_image).decode('ascii')}"


def _render_all_timelines(game: GameState, *, highlight_id: str | None = None) -> None:
    for index, seat in enumerate(game.seats):
        card_label = "card" if len(seat.cards) == 1 else "cards"
        st.markdown(f"### {seat.name}: {len(seat.cards)} {card_label}")
        _render_full_timeline(seat.name, seat.cards, key=f"final-seat-{index}", highlight_id=highlight_id)


def _render_other_seats(game: GameState) -> None:
    other_seats = [seat for index, seat in enumerate(game.seats) if index != game.active_seat_index]
    if not other_seats:
        return

    summaries = []
    for seat in other_seats:
        card_label = "card" if len(seat.cards) == 1 else "cards"
        cards = "".join(
            f'<div class="opponent-card"><strong>{escape(str(card["year"]))}</strong> {escape(card["title"])}</div>'
            f'<div class="opponent-card-composer">{escape(card["composer"])}</div>'
            for card in seat.cards
        )
        summaries.append(
            f'<div class="opponent-seat"><div class="opponent-name">{escape(seat.name)}</div>'
            f'<div class="opponent-score">{len(seat.cards)} {card_label}</div>{cards}</div>'
        )
    st.markdown("".join(summaries), unsafe_allow_html=True)


def _render_game_controls(game: GameState) -> None:
    confirmation = st.session_state.get("game_confirmation")
    if confirmation == "end":
        st.warning("End this game now? No winner will be declared.")
        confirm, cancel = st.columns(2)
        if confirm.button("Confirm end", type="primary"):
            end_game(game)
            st.session_state.pop("game_confirmation", None)
            st.rerun()
        if cancel.button("Keep playing"):
            st.session_state.pop("game_confirmation", None)
            st.rerun()
        return

    if confirmation == "restart":
        st.warning("Restart this game? Collections will be cleared; seats and target will stay the same.")
        confirm, cancel = st.columns(2)
        if confirm.button("Confirm restart", type="primary"):
            tracklist_id = st.session_state.get("game_tracklist_id", DEFAULT_TRACKLIST_ID)
            st.session_state.game_state = restart_game(
                game,
                list(load_catalog(tracklist_id).iter_rows(named=True)),
            )
            st.session_state.pop("game_confirmation", None)
            st.session_state.pop("live_target", None)
            st.rerun()
        if cancel.button("Keep playing"):
            st.session_state.pop("game_confirmation", None)
            st.rerun()
        return

    if game.phase in {"playing", "revealed"}:
        end_column, restart_column = st.columns(2)
        if end_column.button("End Game"):
            st.session_state.game_confirmation = "end"
            st.rerun()
        if restart_column.button("Restart Game"):
            st.session_state.game_confirmation = "restart"
            st.rerun()
        return

    restart_column, new_game_column = st.columns(2)
    if restart_column.button("Restart Game"):
        st.session_state.game_confirmation = "restart"
        st.rerun()
    if new_game_column.button("New game", type="primary"):
        st.session_state.game_state = None
        st.session_state.pop("game_tracklist_id", None)
        st.session_state.pop("game_confirmation", None)
        st.session_state.pop("live_target", None)
        st.session_state.pop("setup_target", None)
        st.rerun()