"""Shared-screen Streamlit interface for starting and playing a game."""

from base64 import b64encode
from collections import Counter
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
.st-key-game_view [data-testid="stVerticalBlock"] { gap: .4rem; }
[data-testid="stMainBlockContainer"]:has(.st-key-game_view) { padding-top: 1.25rem; padding-bottom: 2rem; }
[data-testid="stMainBlockContainer"]:has(.st-key-game_view) > [data-testid="stVerticalBlock"] { gap: .5rem; }
.st-key-game_view [data-testid="stButton"] button { min-height: 2.4rem; padding-top: .3rem; padding-bottom: .3rem; }
.game-hero { display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: .2rem 1.5rem; padding: .05rem 0 .45rem; border-bottom: 1px solid #d8cbbb; }
.game-hero .game-title { margin: .05rem 0 0; color: #17221f; font-family: 'Playfair Display', serif; font-size: clamp(1.6rem, 2.6vw, 2rem); font-weight: 700; line-height: 1.05; }
.game-hero p { max-width: 520px; margin: 0; color: #52605a; font-size: .82rem; line-height: 1.3; }
.game-hero .eyebrow { font-size: .64rem; }
.target-label { color: #52605a; font-size: .72rem; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; }
.turn-heading { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: .1rem 1rem; margin: 0; }
.turn-heading .turn-title { color: #17221f; font-family: 'Playfair Display', serif; font-size: clamp(1.3rem, 2vw, 1.55rem); font-weight: 700; line-height: 1.1; }
.turn-heading span { color: #52605a; font-size: .78rem; font-weight: 700; }
.game-heading { margin: 1.5rem 0 .3rem; font-family: 'Playfair Display', serif; color: #17221f; }
.opponent-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: .65rem; margin: .5rem 0 1.5rem; }
.opponent-seat { min-width: 0; padding: .65rem .75rem; border-bottom: 2px solid #a5b49a; background: rgba(255, 253, 248, .6); }
.opponent-name { color: #52605a; font-size: .78rem; font-weight: 700; text-transform: uppercase; }
.opponent-score { color: #c95f3d; font-family: 'Playfair Display', serif; font-size: 1.5rem; }
.opponent-card { overflow: hidden; color: #52605a; font-size: .72rem; line-height: 1.3; text-overflow: ellipsis; white-space: nowrap; }
.opponent-card-composer { overflow: hidden; color: #66716b; font-size: .68rem; line-height: 1.3; text-overflow: ellipsis; white-space: nowrap; }
.result-wrong { padding: .8rem 1rem; color: #7b3024; background: #f5dfd9; border-left: 4px solid #b34a37; }
.result-correct { padding: .8rem 1rem; color: #29492f; background: #e4eadf; border-left: 4px solid #567958; }
.scoreboard-heading { display: flex; flex-wrap: wrap; gap: .1rem .6rem; align-items: baseline; margin: .4rem 0 .25rem; color: #52605a; font-size: .7rem; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; }
.scoreboard-heading span { color: #8a948d; font-size: .66rem; font-weight: 500; letter-spacing: 0; text-transform: none; }
.score-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: .4rem; margin-bottom: .4rem; }
.score-team { min-width: 0; padding: .42rem .6rem .18rem; background: rgba(255, 253, 248, .72); border: 1px solid #ded4c7; border-radius: 8px; }
.score-team.active { background: #fffaf3; border-color: #c95f3d; box-shadow: 0 0 0 1px rgba(201, 95, 61, .35); }
.score-team-header { display: flex; align-items: baseline; justify-content: space-between; gap: .5rem; }
.score-name { color: #17221f; font-size: .8rem; font-weight: 700; }
.score-playing { margin-left: .35rem; padding: .06rem .3rem; border-radius: 999px; color: #fffdf8; background: #c95f3d; font-size: .56rem; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; vertical-align: .12rem; }
.score-count { color: #c95f3d; font-family: 'Playfair Display', serif; font-size: 1.12rem; line-height: 1; white-space: nowrap; }
.score-target { color: #8a948d; font-family: 'DM Sans', sans-serif; font-size: .66rem; font-weight: 500; }
.score-staff { display: block; width: 100%; max-width: 190px; height: auto; margin: .08rem auto 0; }
.score-staff line { stroke: #a5b49a; stroke-width: 1; }
.score-staff .score-ledger { stroke: #8a948d; }
.score-staff .score-stem { stroke: #52605a; stroke-width: 1.6; }
.score-staff .score-note { fill: #c95f3d; }
.score-staff .score-clef { fill: #52605a; font-family: 'Noto Music', 'Bravura', 'Apple Symbols', 'Arial Unicode MS', serif; font-size: 56px; }
.practice-tip { display: flex; gap: .45rem; align-items: flex-start; margin: .35rem 0 .8rem; padding: .6rem .8rem; color: #3e5143; background: #eef1e6; border-left: 4px solid #9cae91; font-weight: 700; }
.practice-note { color: #c95f3d; font-size: 1.1rem; line-height: 1.2; }
.result-section-label { margin: .9rem 0 .4rem; color: #52605a; font-size: .72rem; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; }
.result-missed-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: .5rem; margin-bottom: .9rem; }
.result-missed-card { display: flex; gap: .7rem; align-items: flex-start; min-width: 0; padding: .55rem .7rem; background: #fbf1ee; border-left: 3px solid #b34a37; border-radius: 4px; }
.result-missed-year { color: #b34a37; font-family: 'Playfair Display', serif; font-size: 1.2rem; line-height: 1; }
.result-missed-title { color: #17221f; font-family: 'Playfair Display', serif; font-size: .92rem; font-weight: 700; line-height: 1.2; }
.result-missed-meta { margin-top: .15rem; overflow: hidden; color: #66716b; font-size: .72rem; line-height: 1.3; text-overflow: ellipsis; }
@media (max-height: 840px) {
  [data-testid="stMainBlockContainer"]:has(.st-key-game_view) { padding-top: .25rem; }
  .game-hero { padding-bottom: .3rem; }
  .game-hero .game-title { font-size: 1.45rem; }
  .game-hero .eyebrow { font-size: .58rem; }
  .game-hero p { display: none; }
  .scoreboard-heading { margin-top: .15rem; }
  .score-staff { max-width: 140px; }
  .score-team { padding-bottom: .12rem; }
  .st-key-game_view [data-testid="stButton"] { margin-top: -.15rem; }
}
"""


_C_MAJOR_NOTES = (
    ("C4", 74),
    ("D4", 69),
    ("E4", 64),
    ("F4", 59),
    ("G4", 54),
    ("A4", 49),
    ("B4", 44),
    ("C5", 39),
    ("D5", 34),
    ("E5", 29),
    ("F5", 24),
    ("G5", 19),
    ("A5", 14),
    ("B5", 9),
    ("C6", 4),
)


def _score_staff_svg(count: int) -> str:
    """Draw one fixed ascending C-major note per accepted card, C4 to C6."""
    shown = max(0, min(count, len(_C_MAJOR_NOTES)))
    width = 260
    staff_y = (24, 34, 44, 54, 64)
    x_start, x_end = 64, 242
    x_step = (x_end - x_start) / (len(_C_MAJOR_NOTES) - 1)
    note_label = "note" if shown == 1 else "notes"
    parts = [
        f'<svg class="score-staff" viewBox="0 0 {width} 84" role="img" aria-label="{shown} {note_label} on a treble staff">',
        f"<title>{shown} of {len(_C_MAJOR_NOTES)} notes</title>",
    ]
    parts.extend(f'<line x1="14" y1="{y}" x2="246" y2="{y}" />' for y in staff_y)
    parts.append('<text class="score-clef" x="16" y="69" aria-hidden="true">\U0001D11E</text>')
    for index, (name, y) in enumerate(_C_MAJOR_NOTES[:shown]):
        x = x_start + index * x_step
        if name in {"C4", "C6"}:
            parts.append(f'<line class="score-ledger" x1="{x - 9:.1f}" y1="{y}" x2="{x + 9:.1f}" y2="{y}" />')
        stem_end = y - 25 if y >= 44 else y + 25
        parts.append(
            f'<line class="score-stem" x1="{x + 4.6:.1f}" y1="{y}" x2="{x + 4.6:.1f}" y2="{stem_end}" />'
        )
        parts.append(
            f'<ellipse class="score-note" cx="{x:.1f}" cy="{y}" rx="5.2" ry="3.6" transform="rotate(-20 {x:.1f} {y})" />'
        )
    parts.append("</svg>")
    return "".join(parts)


def render_team_scores(game: GameState) -> None:
    """Show every seat's accepted-card count as an ascending note sequence."""
    teams = []
    for index, seat in enumerate(game.seats):
        count = len(seat.cards)
        active = index == game.active_seat_index
        badge = '<span class="score-playing">Up now</span>' if active else ""
        teams.append(
            f'<div class="score-team{" active" if active else ""}">'
            f'<div class="score-team-header"><div class="score-name">{escape(seat.name)}{badge}</div>'
            f'<div class="score-count">{count} <span class="score-target">/ {game.target}</span></div></div>'
            f"{_score_staff_svg(count)}</div>"
        )
    st.markdown(
        '<div class="scoreboard"><div class="scoreboard-heading">Team scores '
        '<span>One note per accepted card · C4 to C6</span></div>'
        f'<div class="score-grid">{"".join(teams)}</div></div>',
        unsafe_allow_html=True,
    )


def _top_category(values) -> str | None:
    counts = Counter(value.strip() for value in values if value and value.strip())
    if not counts:
        return None
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[0][0]


def _period_label(period: str) -> str:
    lowered = period.lower()
    if "/" in period or lowered.endswith("era") or lowered.endswith("century"):
        return period
    return f"{period}-era"


def practice_suggestion(missed_cards: list[dict]) -> str:
    """Suggest practice from missed-card metadata, with a playful fallback."""
    if not missed_cards:
        return "No missed cards—keep the groove going!"
    period = _top_category(card.get("period") for card in missed_cards)
    if period:
        return f"Practice placing {_period_label(period)} tracks."
    genre = _top_category(card.get("genre") for card in missed_cards)
    if genre:
        return f"Practice placing {genre} tracks."
    return "Keep the beat: practice a few more timeline placements."


def _missed_cards_markup(cards: list[dict]) -> str:
    rows = []
    for card in cards:
        meta = " · ".join(
            value for value in (card.get("composer", ""), card.get("period", ""), card.get("genre", "")) if value
        )
        rows.append(
            f'<div class="result-missed-card"><div class="result-missed-year">{escape(str(card["year"]))}</div>'
            f'<div><div class="result-missed-title">{escape(card["title"])}</div>'
            f'<div class="result-missed-meta">{escape(meta)}</div></div></div>'
        )
    return f'<div class="result-missed-grid">{"".join(rows)}</div>'


def _render_results(game: GameState) -> None:
    st.markdown('<h2 class="game-heading">Results</h2>', unsafe_allow_html=True)
    for index, seat in enumerate(game.seats):
        attempts = [attempt for attempt in game.attempts if attempt.seat_index == index]
        missed = [attempt.card for attempt in attempts if not attempt.correct]
        card_label = "card" if len(seat.cards) == 1 else "cards"
        miss_label = "miss" if len(missed) == 1 else "misses"
        st.markdown(f'<h3 class="game-heading">{escape(seat.name)}</h3>', unsafe_allow_html=True)
        st.caption(f"{len(seat.cards)} correct {card_label} · {len(missed)} {miss_label}")
        st.markdown(
            f'<div class="practice-tip"><span class="practice-note" aria-hidden="true">♪</span> '
            f"{escape(practice_suggestion(missed))}</div>",
            unsafe_allow_html=True,
        )
        st.markdown('<div class="result-section-label">Correct cards</div>', unsafe_allow_html=True)
        if seat.cards:
            _render_read_only_timeline(
                seat.cards,
                key=f"final-seat-{index}",
                highlight_id=correct_reveal_highlight_id(game) if index == game.winner_index else None,
            )
        else:
            st.caption("No correct cards.")
        st.markdown('<div class="result-section-label">Missed cards</div>', unsafe_allow_html=True)
        if missed:
            st.markdown(_missed_cards_markup(missed), unsafe_allow_html=True)
        else:
            st.caption("No missed cards.")


def render_game_view() -> None:
    st.markdown(f"<style>{GAME_STYLES}</style>", unsafe_allow_html=True)
    with st.container(key="game_view", gap="small"):
        st.markdown(
            '<div class="game-hero"><div><div class="eyebrow">Shared-screen game</div>'
            '<div class="game-title" role="heading" aria-level="1">Build the timeline</div></div>'
            '<p>Scan the track with a separate phone, place the hidden card, then reveal its year.</p></div>',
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

        if game.phase in {"playing", "revealed"}:
            render_team_scores(game)
            _render_other_seats(game)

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
    label_column, slider_column = st.columns([1, 4], vertical_alignment="center")
    with label_column:
        st.markdown('<div class="target-label">Target</div>', unsafe_allow_html=True)
    with slider_column:
        target = st.select_slider(
            "Cards to win",
            options=options,
            value=game.target,
            key="live_target",
            label_visibility="collapsed",
        )
    if target != game.target:
        change_target(game, target)


def _render_active_turn(game: GameState) -> None:
    seat = game.active_seat
    st.markdown(
        f'<div class="turn-heading"><div class="turn-title" role="heading" aria-level="2">{escape(seat.name)}’s turn</div>'
        f"<span>{len(seat.cards)} / {game.target} cards</span></div>",
        unsafe_allow_html=True,
    )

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
    _render_results(game)


def _render_ended_game(game: GameState) -> None:
    if game.end_reason == "deck_exhausted":
        st.info("The draw pile is empty. The game ended without a winner.")
    else:
        st.info("Game ended by the players. No winner was declared.")
    _render_results(game)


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
