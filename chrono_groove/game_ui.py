"""Shared-screen Streamlit interface for starting and playing a game."""

from collections import Counter
from html import escape

import streamlit as st

from .artwork import artwork_payload, image_data_url
from .cards import qr_data_url, spotify_code_url, spotify_track_url
from .catalog import DECKS, DEFAULT_DECK_ID, load_deck
from .flags import append_flag, unflagged_cards
from .game import (
    MAX_SEATS,
    MAX_TARGET,
    GameState,
    advance_turn,
    create_game,
    end_game,
    restart_game,
    reveal_card,
    set_insertion_index,
    void_flagged_attempt,
)
from .timeline_placement import timeline_placement

GAME_STYLES = """

/* Per-deck palettes. A hidden marker (injected by render_game_view) selects the
   theme, so switching decks repaints the page without touching the widgets. */
[data-testid="stAppViewContainer"]:has(.theme-classical) {
  --ink: #17273f; --muted: #4b5f7a; --panel: rgba(255, 255, 255, .74); --panel-border: #c3d2e6;
  background: radial-gradient(130% 95% at 50% 0%, #eef4fc 0%, #dfe8f6 55%, #d3dff0 100%);
}
[data-testid="stAppViewContainer"]:has(.theme-news) {
  --ink: #3b3320; --muted: #7a6a44; --panel: rgba(255, 253, 244, .84); --panel-border: #e6d9b4;
  background: radial-gradient(130% 95% at 50% 0%, #fffdf3 0%, #fdf4d8 55%, #f7eabd 100%);
}
[data-testid="stAppViewContainer"]:has(.theme-popular) {
  --ink: #f4f1e8; --muted: #b9b2a4; --panel: rgba(255, 255, 255, .07); --panel-border: #3c3c42;
  background: radial-gradient(130% 95% at 50% 0%, #1e1e23 0%, #121215 55%, #07070a 100%);
}
[data-testid="stAppViewContainer"] {
  --ink: #17221f; --muted: #52605a; --panel: rgba(255, 253, 248, .72); --panel-border: #ded4c7;
}
/* Streamlit's default primary red carries white text at ~3.2:1; the app's deeper
   accent keeps primary buttons legible in every deck palette. */
[data-testid="stButton"] button[kind="primary"],
[data-testid="stFormSubmitButton"] button {
  background: #c9412f; border-color: #c9412f; color: #fffdf8;
}
[data-testid="stButton"] button[kind="primary"]:hover,
[data-testid="stFormSubmitButton"] button:hover { background: #a8331f; border-color: #a8331f; color: #fffdf8; }
/* Streamlit's own header is white by default; let the deck palette show through it. */
[data-testid="stHeader"] { background: transparent; }
/* The dark deck needs light text in the places Streamlit paints itself. */
[data-testid="stAppViewContainer"]:has(.theme-popular) h1,
[data-testid="stAppViewContainer"]:has(.theme-popular) h2,
[data-testid="stAppViewContainer"]:has(.theme-popular) h3,
[data-testid="stAppViewContainer"]:has(.theme-popular) h4,
[data-testid="stAppViewContainer"]:has(.theme-popular) [data-testid="stWidgetLabel"] p,
[data-testid="stAppViewContainer"]:has(.theme-popular) [data-testid="stCaptionContainer"] p { color: var(--ink); }
/* The dark deck needs its own button colours: Streamlit's hover state paints a
   translucent light tint, which leaves dark text invisible over the black page. */
[data-testid="stAppViewContainer"]:has(.theme-popular) button[kind="secondary"] {
  background: #f2eee1; color: #14141a; border-color: #d9d3c4;
}
[data-testid="stAppViewContainer"]:has(.theme-popular) button[kind="secondary"]:hover,
[data-testid="stAppViewContainer"]:has(.theme-popular) button[kind="secondary"]:focus:not(:active) {
  background: #e4ddc9; color: #14141a; border-color: #c95f3d;
}
[data-testid="stAppViewContainer"]:has(.theme-popular) button[kind="primary"],
[data-testid="stAppViewContainer"]:has(.theme-popular) button[kind="primary"]:hover { color: #fffdf8; }
[data-testid="stAppViewContainer"]:has(.theme-popular) [data-testid="stButtonGroup"] button { color: var(--ink); }
[data-testid="stAppViewContainer"]:has(.theme-popular) [data-testid="stButtonGroup"] button[aria-checked="true"] { color: #14141a; }
.st-key-game_view [data-testid="stVerticalBlock"] { gap: .4rem; }
[data-testid="stMainBlockContainer"]:has(.st-key-game_view) { padding-top: 4rem; padding-bottom: 2rem; }
[data-testid="stMainBlockContainer"]:has(.st-key-game_view) > [data-testid="stVerticalBlock"] { gap: .5rem; }
.st-key-game_view [data-testid="stButton"] button { min-height: 2.4rem; padding-top: .3rem; padding-bottom: .3rem; }
.game-hero { display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: .2rem 1.5rem; padding: .05rem 0 .45rem; border-bottom: 1px solid var(--panel-border); }
.game-hero .game-title { margin: .05rem 0 0; color: var(--ink); font-family: 'Playfair Display', serif; font-size: clamp(1.6rem, 2.6vw, 2rem); font-weight: 700; line-height: 1.05; }
.game-hero .eyebrow { font-size: .64rem; }
/* A single word space at this size reads as no gap next to bold text, so the
   "per deck" pun gets a little extra room. */
.game-hero .eyebrow strong,
.game-status strong,
.practice-tip strong { margin-left: .22em; }
.game-status { display: flex; align-items: center; min-height: 2.7rem; padding: .5rem .85rem; color: var(--muted); background: var(--panel); border-left: 4px solid #a5b49a; font-size: .92rem; font-weight: 700; line-height: 1.35; }
.game-status.correct { color: #29492f; background: #e4eadf; border-left-color: #567958; }
.game-status.wrong { color: #7b3024; background: #f5dfd9; border-left-color: #b34a37; }
.game-status.ended { color: #52605a; background: #eef1e6; border-left-color: #8a948d; }
/* The turn instruction ships in two lengths: the short one below 768px keeps the
   status bar on a single line, the full one fits from 768px up. */
.game-status .status-narrow { display: inline; }
.game-status .status-wide { display: none; }
.turn-heading { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: .1rem 1rem; margin: 0; }
.turn-heading .turn-title { color: var(--ink); font-family: 'Playfair Display', serif; font-size: clamp(1.3rem, 2vw, 1.55rem); font-weight: 700; line-height: 1.1; }
.turn-heading span { color: var(--muted); font-size: .78rem; font-weight: 700; }
/* Seat icons are inline so the turn heading and status bar keep their height. */
.seat-icon { margin-right: .4rem; font-size: 1.05em; line-height: 1; }
.game-status .seat-icon { margin-right: .55rem; font-size: 1.45rem; }
.score-name .seat-icon { margin-right: .3rem; font-size: 1.1em; }
.game-heading { margin: 1.5rem 0 .3rem; font-family: 'Playfair Display', serif; color: var(--ink); }
.scoreboard-heading { display: flex; flex-wrap: wrap; gap: .1rem .6rem; align-items: baseline; margin: .4rem 0 .25rem; color: var(--muted); font-size: .7rem; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; }
.scoreboard-heading span { color: #8a948d; font-size: .66rem; font-weight: 500; letter-spacing: 0; text-transform: none; }
.score-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: .4rem; margin-bottom: .4rem; }
.score-team { min-width: 0; padding: .42rem .6rem .18rem; background: var(--panel); border: 1px solid var(--panel-border); border-radius: 8px; }
.score-team.active { background: #fffaf3; border-color: #c95f3d; box-shadow: 0 0 0 1px rgba(201, 95, 61, .35); }
.score-team-header { display: flex; align-items: baseline; justify-content: space-between; gap: .5rem; }
.score-name { color: var(--ink); font-size: .8rem; font-weight: 700; }
.score-playing { margin-left: .35rem; padding: .06rem .3rem; border-radius: 999px; color: #fffdf8; background: #c95f3d; font-size: .56rem; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; vertical-align: .12rem; }
.score-count { color: #c95f3d; font-family: 'Playfair Display', serif; font-size: 1.12rem; line-height: 1; white-space: nowrap; }
.score-target { color: #8a948d; font-family: 'DM Sans', sans-serif; font-size: .66rem; font-weight: 500; }
.score-staff { display: block; width: 100%; max-width: 190px; height: auto; margin: .08rem auto 0; }
.score-card-lists { display: grid; gap: .25rem; max-height: 4.4rem; margin-top: .25rem; padding-right: .15rem; overflow-y: auto; }
.score-card-group { min-width: 0; }
.score-card-label { color: #8a948d; font-size: .54rem; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; }
.score-card-line { overflow: hidden; color: #52605a; font-size: .64rem; line-height: 1.3; text-overflow: ellipsis; white-space: nowrap; }
.score-card-line strong { color: #17221f; }
.score-card-line.lost { color: #8b4a3e; }
.score-card-line.lost strong { color: #b34a37; }
.score-staff line { stroke: #a5b49a; stroke-width: 1; }
.score-staff .score-ledger { stroke: #8a948d; }
.score-staff .score-stem { stroke: #52605a; stroke-width: 1.6; }
.score-staff .score-note { fill: #c95f3d; }
.score-staff .score-clef { fill: #52605a; font-family: 'Noto Music', 'Bravura', 'Apple Symbols', 'Arial Unicode MS', serif; font-size: 56px; }
.practice-tip { display: flex; gap: .45rem; align-items: flex-start; margin: .35rem 0 .8rem; padding: .6rem .8rem; color: #3e5143; background: #eef1e6; border-left: 4px solid #9cae91; font-weight: 700; }
.practice-note { color: #c95f3d; font-size: 1.1rem; line-height: 1.2; }
.result-section-label { margin: .9rem 0 .4rem; color: var(--muted); font-size: .72rem; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; }
.result-missed-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: .5rem; margin-bottom: .9rem; }
.result-missed-card { display: flex; gap: .7rem; align-items: flex-start; min-width: 0; padding: .55rem .7rem; background: #fbf1ee; border-left: 3px solid #b34a37; border-radius: 4px; }
.result-missed-year { color: #b34a37; font-family: 'Playfair Display', serif; font-size: 1.2rem; line-height: 1; }
.result-missed-title { color: #17221f; font-family: 'Playfair Display', serif; font-size: .92rem; font-weight: 700; line-height: 1.2; }
.result-missed-meta { margin-top: .15rem; overflow: hidden; color: #66716b; font-size: .72rem; line-height: 1.3; text-overflow: ellipsis; }
@media (max-height: 840px) {
  [data-testid="stMainBlockContainer"]:has(.st-key-game_view) { padding-top: 3.5rem; }
  .game-hero { padding-bottom: .2rem; }
  .game-hero .game-title { font-size: 1.45rem; }
  .game-hero .eyebrow { display: none; }
  .scoreboard-heading { margin-top: .05rem; }
  .score-staff { max-width: 125px; }
  .score-card-lists { display: grid; gap: .1rem; max-height: none; overflow: visible; }
  .score-card-group { display: flex; align-items: baseline; gap: .3rem; min-width: 0; overflow-x: auto; }
  .score-card-label { flex: 0 0 auto; }
  .score-card-line { flex: 0 0 auto; max-width: 12rem; }
  .score-team { padding-top: .35rem; padding-bottom: .08rem; }
  .st-key-game_view [data-testid="stButton"] { margin-top: -.4rem; }
}
@media (max-width: 600px) {
  .game-status { min-height: 4.6rem; align-items: flex-start; }
}
@media (max-width: 640px) {
  .st-key-turn_actions [data-testid="stHorizontalBlock"] { flex-wrap: nowrap; gap: .35rem; }
  .st-key-turn_actions [data-testid="stColumn"] { min-width: 0 !important; flex: 1 1 0; }
  .st-key-turn_actions [data-testid="stColumn"]:first-child { flex-grow: 1.6; }
  .st-key-turn_actions [data-testid="stButton"] button { font-size: .75rem; padding-left: .3rem; padding-right: .3rem; }
  .st-key-turn_actions [data-testid="stButton"] button * { white-space: normal !important; }
  .st-key-turn_actions [data-testid="stButton"] button,
  .st-key-reveal_action [data-testid="stButton"] button { min-height: 3.55rem; }
}
@media (min-width: 768px) {
  .game-status .status-narrow { display: none; }
  .game-status .status-wide { display: inline; }
}
/* Setup deck picker: every deck is one illustrated tile, and the whole tile is the
   click target (an invisible button is stretched over the artwork and copy). */
.deck-tile-label { margin: .1rem 0 .5rem; color: var(--ink); font-family: 'Playfair Display', serif; font-size: 1.05rem; font-weight: 700; }
.deck-tile { position: relative; display: flex; flex-direction: column; justify-content: flex-end; min-height: 172px; overflow: hidden; border: 1px solid #ded4c7; border-radius: 14px; background: linear-gradient(160deg, #e9dfd0, #d8cbbb); box-shadow: 0 6px 18px rgba(66, 48, 32, .12); }
.deck-tile > .deck-tile-art { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; object-position: center 30%; }
.deck-tile::after { content: ""; position: absolute; inset: 0; background: linear-gradient(180deg, rgba(23, 34, 31, .05) 0%, rgba(23, 34, 31, .55) 55%, rgba(23, 34, 31, .92) 100%); }
.deck-tile-body { position: relative; z-index: 1; padding: .7rem .8rem .75rem; color: #fffdf8; }
.deck-tile-kind { display: inline-block; margin-bottom: .3rem; padding: .1rem .38rem; border-radius: 999px; background: rgba(255, 253, 248, .22); font-size: .58rem; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; }
.deck-tile-name { font-family: 'Playfair Display', serif; font-size: 1.02rem; font-weight: 700; line-height: 1.15; }
.deck-tile-desc { margin-top: .2rem; color: rgba(255, 253, 248, .82); font-size: .68rem; line-height: 1.3; }
.deck-tile-selected { position: absolute; top: .5rem; right: .55rem; padding: .12rem .4rem; border-radius: 999px; background: #c95f3d; color: #fffdf8; font-size: .58rem; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; }
.deck-tile.selected { border-color: #c95f3d; box-shadow: 0 0 0 2px #c95f3d, 0 8px 22px rgba(201, 95, 61, .28); }
/* The theme marker is invisible; the palette rules key off its class. */
.deck-theme { display: none; }
.deck-tile.kind-news::after { background: linear-gradient(180deg, rgba(16, 42, 46, .1) 0%, rgba(16, 42, 46, .6) 55%, rgba(12, 32, 35, .94) 100%); }
.deck-tile.kind-popular::after { background: linear-gradient(180deg, rgba(40, 12, 14, .1) 0%, rgba(40, 12, 14, .6) 55%, rgba(28, 8, 10, .94) 100%); }
[class*="st-key-deck_tile_"] { position: relative; }
[class*="st-key-deck_tile_"] [data-testid="stElementContainer"]:has([data-testid="stButton"]) { position: absolute; inset: 0; z-index: 3; margin: 0; }
[class*="st-key-deck_tile_"] [data-testid="stButton"] { width: 100%; height: 100%; margin: 0; }
[class*="st-key-deck_tile_"] [data-testid="stButton"] button { width: 100%; height: 100%; min-height: 0; opacity: 0; cursor: pointer; }
[class*="st-key-deck_tile_"] [data-testid="stButton"] button:hover { opacity: 0; }
@media (max-width: 760px) {
  .st-key-deck_picker [data-testid="stHorizontalBlock"] { flex-wrap: wrap; }
  .st-key-deck_picker [data-testid="stColumn"] { flex: 1 1 100%; max-width: 100%; }
  .deck-tile { min-height: 148px; }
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


def _score_staff_svg(count: int, family: str = "classical") -> str:
    """Draw one fixed ascending C-major note per accepted card, C4 to C6."""
    shown = max(0, min(count, len(_C_MAJOR_NOTES)))
    width = 260
    staff_y = (24, 34, 44, 54, 64)
    x_start, x_end = 64, 242
    x_step = (x_end - x_start) / (len(_C_MAJOR_NOTES) - 1)
    note_label = "note" if shown == 1 else "notes"
    symbols = {
        "classical": (
            "treble clef",
            '<text class="score-clef" x="16" y="69" aria-hidden="true">\U0001D11E</text>',
        ),
        "popular": (
            "skull",
            '<g class="score-symbol" aria-hidden="true" transform="translate(15 25)">'
            '<path fill="#52605a" d="M18 0C8 0 2 6 2 15c0 6 3 10 7 12v5h18v-5c4-2 7-6 7-12C34 6 28 0 18 0Z"/>'
            '<circle cx="11" cy="16" r="3.3" fill="#fffaf3"/>'
            '<circle cx="25" cy="16" r="3.3" fill="#fffaf3"/>'
            '<path d="M18 19l-2 4h4zM12 28h12M15 27v5m6-5v5" fill="#fffaf3" stroke="#fffaf3" stroke-width="1.3"/>'
            '</g>',
        ),
        "news": (
            "megaphone",
            '<g class="score-symbol" aria-hidden="true" transform="translate(15 25)" '
            'stroke="#52605a" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M3 13h7L29 5v25L10 22H3z" fill="#52605a"/>'
            '<path d="M10 22l3 10h6l-3-8" fill="#52605a"/>'
            '<path d="M10 13v9" fill="none" stroke="#fffaf3"/>'
            '<path d="M34 10l3-3M35 17h4M34 24l3 3" fill="none"/>'
            '</g>',
        ),
    }
    symbol_label, symbol = symbols[family]
    parts = [
        f'<svg class="score-staff" viewBox="0 0 {width} 84" role="img" aria-label="{shown} {note_label} on a staff with {symbol_label}">',
        f"<title>{shown} of {len(_C_MAJOR_NOTES)} notes</title>",
    ]
    parts.extend(f'<line x1="14" y1="{y}" x2="246" y2="{y}" />' for y in staff_y)
    parts.append(symbol)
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


def card_title(card: dict) -> str:
    """Return the card's display title for either deck."""
    return str(card.get("event_title") or card.get("title") or "")


def _score_card_lines(cards: list[dict], *, lost: bool = False) -> str:
    class_name = "score-card-line lost" if lost else "score-card-line"
    return "".join(
        f'<div class="{class_name}" title="{escape(card_title(card))}">'
        f'<strong>{escape(str(card["year"]))}</strong> {escape(card_title(card))}</div>'
        for card in cards
    )


def _score_card_lists(game: GameState, seat_index: int) -> str:
    won = game.seats[seat_index].cards
    lost = [
        attempt.card
        for attempt in game.attempts
        if attempt.seat_index == seat_index and not attempt.correct
    ]
    groups = []
    if won:
        groups.append(
            f'<div class="score-card-group"><div class="score-card-label">Won</div>{_score_card_lines(won)}</div>'
        )
    if lost:
        groups.append(
            f'<div class="score-card-group"><div class="score-card-label">Lost</div>{_score_card_lines(lost, lost=True)}</div>'
        )
    return f'<div class="score-card-lists">{"".join(groups)}</div>' if groups else ""


FAMILY_ICONS = {
    "classical": ("🎻", "🎹", "🎺", "🥁", "🎼", "🎷"),
    "popular": ("🤘", "💀", "⚰️", "🦇", "🎸", "🔥"),
    "news": ("📰", "📺", "🎙️", "📻", "🗞️", "📡"),
}
FALLBACK_ICONS = ("🎵", "🎶", "⭐", "🔔", "🎯", "🎲")


def team_icons(deck_id: str) -> tuple[str, ...]:
    """Return the icon choices that fit the deck's family."""
    family = DECKS[deck_id].family if deck_id in DECKS else ""
    return FAMILY_ICONS.get(family, FALLBACK_ICONS)


def _seat_badge(seat) -> str:
    """Return the markup for a seat's icon, empty when it has none."""
    icon = getattr(seat, "icon", "") or ""
    return f'<span class="seat-icon" aria-hidden="true">{escape(icon)}</span>' if icon else ""


def render_team_scores(game: GameState) -> None:
    """Show every seat's accepted-card count as an ascending note sequence."""
    teams = []
    family = DECKS[game.deck_id or DEFAULT_DECK_ID].family
    for index, seat in enumerate(game.seats):
        count = len(seat.cards)
        active = index == game.active_seat_index
        badge = '<span class="score-playing">Up now</span>' if active else ""
        teams.append(
            f'<div class="score-team{" active" if active else ""}">'
            f'<div class="score-team-header"><div class="score-name">{_seat_badge(seat)}{escape(seat.name)}{badge}</div>'
            f'<div class="score-count">{count} <span class="score-target">/ {game.target}</span></div></div>'
            f"{_score_staff_svg(count, family)}{_score_card_lists(game, index)}</div>"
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


def _practice_line(field: str, value: str, item_noun: str) -> str:
    """Turn a deck's category value into one practice sentence."""
    if field == "period":
        return f"Practice placing {_period_label(value)} {item_noun}."
    if field == "category":
        return f"Practice placing {value.lower()} {item_noun}."
    return f"Practice placing {value} {item_noun}."


def _deck_category(missed_cards: list[dict], deck) -> tuple[str, str] | None:
    """Pick the first declared category field that has a most-common value."""
    for field in deck.category_fields:
        value = _top_category(card.get(field) for card in missed_cards)
        if value:
            return field, value
    return None


def practice_suggestion(missed_cards: list[dict], deck_id: str | None = None) -> str:
    """Suggest practice from the deck's own categories, with a playful fallback."""
    if not missed_cards:
        return "No missed cards—one clean groove per deck!"

    deck = DECKS.get(deck_id) if deck_id else None
    if deck is not None:
        match = _deck_category(missed_cards, deck)
        if match is not None:
            return _practice_line(*match, deck.item_noun)

    period = _top_category(card.get("period") for card in missed_cards)
    if period:
        return f"Practice placing {_period_label(period)} tracks."
    category = _top_category(card.get("category") for card in missed_cards)
    if category:
        return f"Practice placing {category.lower()} events."
    genre = _top_category(card.get("genre") for card in missed_cards)
    if genre:
        return f"Practice placing {genre} tracks."
    return "Keep the beat: practice a few more timeline placements."


def _missed_cards_markup(cards: list[dict], deck_id: str | None = None) -> str:
    deck = DECKS.get(deck_id) if deck_id else None
    fields = deck.display_fields if deck is not None and deck.display_fields else (
        "composer",
        "period",
        "genre",
        "region",
        "category",
    )
    rows = []
    for card in cards:
        meta = " · ".join(
            str(card.get(field) or "").strip() for field in fields if str(card.get(field) or "").strip()
        )
        rows.append(
            f'<div class="result-missed-card"><div class="result-missed-year">{escape(str(card["year"]))}</div>'
            f'<div><div class="result-missed-title">{escape(card_title(card))}</div>'
            f'<div class="result-missed-meta">{escape(meta)}</div></div></div>'
        )
    return f'<div class="result-missed-grid">{"".join(rows)}</div>'


def _render_results(game: GameState) -> None:
    st.markdown('<h2 class="game-heading">Results</h2>', unsafe_allow_html=True)
    st.caption("One timeline **per deck**, one practice tip per seat.")
    for index, seat in enumerate(game.seats):
        attempts = [attempt for attempt in game.attempts if attempt.seat_index == index]
        missed = [attempt.card for attempt in attempts if not attempt.correct]
        card_label = "card" if len(seat.cards) == 1 else "cards"
        miss_label = "miss" if len(missed) == 1 else "misses"
        st.markdown(f'<h3 class="game-heading">{escape(seat.name)}</h3>', unsafe_allow_html=True)
        st.caption(f"{len(seat.cards)} correct {card_label} · {len(missed)} {miss_label}")
        st.markdown(
            f'<div class="practice-tip"><span class="practice-note" aria-hidden="true">♪</span> '
            f'{escape(practice_suggestion(missed, game.deck_id)).replace("per deck", "<strong>per deck</strong>")}</div>',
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
            st.markdown(_missed_cards_markup(missed, game.deck_id), unsafe_allow_html=True)
        else:
            st.caption("No missed cards.")


INSTRUCTION_WIDE = {
    "news": "Read the question, place the hidden card, then reveal its year — one timeline per deck.",
    "music": "Scan the track with a separate phone, place the hidden card, then reveal its year — one timeline per deck.",
}
INSTRUCTION_NARROW = {
    "news": "Read the question — one timeline per deck.",
    "music": "Scan the track — one timeline per deck.",
}


def _render_game_status(game: GameState | None) -> None:
    """Render the persistent instruction/result line above the active timeline."""
    narrow = None
    if game is None:
        text, tone = "Choose your source, teams, and target, then start the game. One groove per deck.", ""
    elif game.phase == "revealed" and game.last_flagged:
        text, tone = "Card flagged and removed. The same team can play again.", ""
    elif game.phase == "playing":
        family = "news" if game.active_card.get("kind") == "news" else "music"
        text = INSTRUCTION_WIDE[family]
        narrow = INSTRUCTION_NARROW[family]
        tone = ""
    elif game.phase == "revealed":
        if game.last_correct:
            text, tone = f"Correct. {game.active_seat.name} collected the card.", " correct"
        else:
            text, tone = "Not quite. The card stays in the timeline with a red cross until the next turn.", " wrong"
    elif game.phase == "complete":
        winner = game.seats[game.winner_index]
        card_label = "card" if len(winner.cards) == 1 else "cards"
        text, tone = f"{winner.name} wins with {len(winner.cards)} {card_label}!", " correct"
    else:
        if game.end_reason == "deck_exhausted":
            text = "The draw pile is empty. The game ended without a winner."
        else:
            text = "Game ended by the players. No winner was declared."
        tone = " ended"
    if narrow is None:
        body = escape(text).replace("per deck", "<strong>per deck</strong>")
    else:
        wide = escape(text).replace("per deck", "<strong>per deck</strong>")
        short = escape(narrow).replace("per deck", "<strong>per deck</strong>")
        body = f'<span class="status-wide">{wide}</span><span class="status-narrow">{short}</span>'
    badge = _seat_badge(game.active_seat) if game is not None and game.phase in {"playing", "revealed"} else ""
    st.markdown(f'<div class="game-status{tone}">{badge}{body}</div>', unsafe_allow_html=True)


def _render_theme_marker() -> None:
    """Mark the page with the active deck's family so the palette can follow it."""
    game = st.session_state.get("game_state")
    deck_id = (getattr(game, "deck_id", None) or st.session_state.get("selected_deck_id") or DEFAULT_DECK_ID)
    family = DECKS[deck_id].family if deck_id in DECKS else DECKS[DEFAULT_DECK_ID].family
    st.markdown(f'<div class="deck-theme theme-{family}" aria-hidden="true"></div>', unsafe_allow_html=True)


def render_game_view() -> None:
    st.markdown(f"<style>{GAME_STYLES}</style>", unsafe_allow_html=True)
    _render_theme_marker()
    with st.container(key="game_view", gap="small"):
        st.markdown(
            '<div class="game-hero"><div><div class="eyebrow">Shared-screen game · one groove <strong>per deck</strong></div>'
            '<div class="game-title" role="heading" aria-level="1">Timeline Game</div></div></div>',
            unsafe_allow_html=True,
        )
        game: GameState | None = st.session_state.get("game_state")
        _render_game_status(game)
        notice = st.session_state.pop("flag_notice", None)
        if notice:
            st.info(notice)
        if game is None:
            _render_setup()
            return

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

        _render_game_controls(game)


def _deck_tile_markup(deck_id: str, selected: bool) -> str:
    """Return the presentational markup for one selectable deck tile."""
    deck = DECKS[deck_id]
    art = ""
    if deck.tile_image:
        asset = deck.path.parent / deck.tile_image
        if not asset.is_file():
            raise ValueError(f"Deck '{deck.label}' is missing its tile image: {asset}")
        art = f'<img class="deck-tile-art" src="{image_data_url(asset)}" alt="" aria-hidden="true">'
    badge = f'<div class="deck-tile-kind">{escape(deck.family)}</div>' if deck.family else ""
    chip = '<div class="deck-tile-selected">Selected</div>' if selected else ""
    return (
        f'<div class="deck-tile kind-{escape(deck.family)}{" selected" if selected else ""}">'
        f"{art}"
        f'<div class="deck-tile-body">{badge}{chip}'
        f'<div class="deck-tile-name">{escape(deck.label)}</div>'
        f'<div class="deck-tile-desc">{escape(deck.description)}</div>'
        f"</div></div>"
    )


def _render_deck_picker(deck_id: str) -> str:
    """Show every deck at once as a clickable tile and return the chosen deck."""
    deck_ids = tuple(DECKS)
    chosen = st.session_state.get("selected_deck_id", DEFAULT_DECK_ID)
    if chosen not in DECKS:
        chosen = DEFAULT_DECK_ID
    st.markdown('<div class="deck-tile-label">Per Deck:</div>', unsafe_allow_html=True)
    with st.container(key="deck_picker"):
        columns = st.columns(len(deck_ids))
        for column, candidate in zip(columns, deck_ids, strict=True):
            with column:
                with st.container(key=f"deck_tile_{candidate}"):
                    st.markdown(_deck_tile_markup(candidate, candidate == chosen), unsafe_allow_html=True)
                    if st.button(
                        f"Play {DECKS[candidate].label}",
                        key=f"deck_choice_{candidate}",
                        use_container_width=True,
                    ):
                        st.session_state.selected_deck_id = candidate
                        st.rerun()
    return chosen


def _render_setup() -> None:
    deck_id = _render_deck_picker(st.session_state.get("selected_deck_id", DEFAULT_DECK_ID))
    st.caption("One deck per game, **one timeline per deck** — name the seats and start the groove.")
    teams_column, target_column = st.columns(2)
    with teams_column:
        seat_count = st.selectbox(
            "Teams",
            range(1, MAX_SEATS + 1),
            index=1,
            key="setup_seat_count",
        )
    with target_column:
        target = st.select_slider(
            "Cards to win",
            options=range(1, MAX_TARGET + 1),
            value=8,
            key="setup_target",
        )
    icons = team_icons(deck_id)
    with st.form("game_setup"):
        st.subheader("Team names and icons")
        names: list[str] = []
        chosen_icons: list[str] = []
        for index in range(seat_count):
            name_column, icon_column = st.columns([2, 3])
            with name_column:
                names.append(
                    st.text_input(f"Seat {index + 1}", value=f"Team {index + 1}", key=f"setup_name_{index}")
                )
            with icon_column:
                chosen_icons.append(
                    st.pills(
                        f"Seat {index + 1} icon",
                        icons,
                        default=icons[index % len(icons)],
                        key=f"setup_icon_{index}",
                        label_visibility="collapsed",
                    )
                    or ""
                )
        submitted = st.form_submit_button("Start game", type="primary")
    if submitted:
        try:
            catalog = unflagged_cards(list(load_deck(deck_id).iter_rows(named=True)), deck_id)
            game = create_game(catalog, names, target, deck_id=deck_id, seat_icons=chosen_icons)
        except ValueError as error:
            st.error(str(error))
            return
        st.session_state.selected_deck_id = deck_id
        st.session_state.game_state = game
        st.session_state.pop("flag_dialog_open", None)
        st.rerun()


def _render_turn_heading(game: GameState) -> None:
    seat = game.active_seat
    st.markdown(
        f'<div class="turn-heading"><div class="turn-title" role="heading" aria-level="2">'
        f'{_seat_badge(seat)}{escape(seat.name)}’s turn</div>'
        f"<span>{len(seat.cards)} / {game.target} cards</span></div>",
        unsafe_allow_html=True,
    )


def active_timeline_key(game: GameState) -> str:
    """Return a component key that is unique to this game and turn.

    Streamlit replays a custom component's last value for the same key on every
    rerun, so one fixed key let the previous turn's chosen slot overwrite the
    fresh ``insertion_index = 0`` from ``advance_turn`` and made new cards start
    somewhere other than the left-most slot. Keying on the game instance and the
    turn keeps a new card at the left-most position while still remembering the
    position the players pick during that turn, and playing and revealed share
    the key so the component stays in place when the card is revealed.
    """
    card_id = (game.active_card or {}).get("id", "")
    return f"timeline-{game.instance_id}-{game.turn_number}-{card_id}"


def _render_active_turn(game: GameState) -> None:
    _render_turn_heading(game)
    seat = game.active_seat

    timeline_cards = [
        {**timeline_card_payload(card), "id": f"{game.turn_number}-{card['id']}"}
        for card in seat.cards
    ]
    proposed_index = timeline_placement(
        timeline_cards,
        timeline_card_payload(game.active_card),
        game.insertion_index,
        key=active_timeline_key(game),
    )
    if isinstance(proposed_index, int) and not isinstance(proposed_index, bool):
        set_insertion_index(game, proposed_index)

    with st.container(key="reveal_action"):
        if st.button("Reveal card", type="primary", use_container_width=True):
            reveal_card(game)
            st.rerun()


def _render_revealed_turn(game: GameState) -> None:
    _render_turn_heading(game)
    highlight_status = None if game.last_correct else "incorrect"

    _render_full_timeline(
        revealed_timeline_cards(game),
        key=active_timeline_key(game),
        highlight_id=correct_reveal_highlight_id(game) or incorrect_reveal_highlight_id(game),
        highlight_status=highlight_status,
    )
    with st.container(key="turn_actions"):
        if len(game.seats) == 1:
            next_turn_column, flag_column = st.columns(2)
            if next_turn_column.button("Next turn", type="primary"):
                st.session_state.pop("flag_dialog_open", None)
                advance_turn(game)
                st.rerun()
        else:
            same_team_column, next_team_column, flag_column = st.columns(3)
            if same_team_column.button("Same team plays again", type="primary" if game.last_flagged else "secondary"):
                st.session_state.pop("flag_dialog_open", None)
                advance_turn(game, same_seat=True)
                st.rerun()
            if next_team_column.button("Next team", type="secondary" if game.last_flagged else "primary"):
                st.session_state.pop("flag_dialog_open", None)
                advance_turn(game)
                st.rerun()
        if not game.last_flagged and flag_column.button("Flag this card"):
            st.session_state.flag_dialog_open = True
            st.rerun()
    _render_flag_dialog(game)


def _render_flag_dialog(game: GameState) -> None:
    """Ask for a short reason when a player disagrees with a revealed card."""
    if not st.session_state.get("flag_dialog_open"):
        return

    @st.dialog("Flag this card")
    def dialog() -> None:
        card = game.active_card
        st.caption(f"{card_title(card)} · {card.get('year', '')}")
        with st.form("flag_card_form"):
            reason = st.text_area(
                "What is wrong with this card?",
                placeholder="For example: wrong year, wrong event, unclear question, bad source…",
            )
            save = st.form_submit_button("Save flag", type="primary")
            cancel = st.form_submit_button("Cancel")
        if cancel:
            st.session_state.pop("flag_dialog_open", None)
            st.rerun()
        if save:
            try:
                append_flag(
                    game.deck_id or DEFAULT_DECK_ID,
                    card,
                    bool(game.last_correct),
                    reason,
                )
            except ValueError as error:
                st.error(str(error))
                return
            void_flagged_attempt(game)
            st.session_state.pop("flag_dialog_open", None)
            st.session_state["flag_notice"] = (
                f"Flagged “{card_title(card)}” and removed its attempt. "
                "It will not appear in future games until it is groomed."
            )
            st.rerun()

    dialog()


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


def revealed_timeline_cards(game: GameState) -> list[dict]:
    """Return the accepted timeline, plus the attempted card at its position after a miss."""
    if game.phase != "revealed" or game.last_correct is not False:
        return game.active_seat.cards
    cards = list(game.active_seat.cards)
    cards.insert(game.insertion_index, game.active_card)
    return cards


def _render_complete_game(game: GameState) -> None:
    if st.button("Flag this card", type="secondary"):
        st.session_state.flag_dialog_open = True
        st.rerun()
    _render_flag_dialog(game)
    _render_results(game)


def _render_ended_game(game: GameState) -> None:
    _render_results(game)


def _render_full_timeline(
    cards: list[dict],
    *,
    key: str,
    highlight_id: str | None = None,
    highlight_status: str | None = None,
) -> None:
    _render_read_only_timeline(
        cards, key=key, highlight_id=highlight_id, highlight_status=highlight_status, keep_empty=True
    )


def _render_read_only_timeline(
    cards: list[dict],
    *,
    key: str,
    highlight_id: str | None = None,
    highlight_status: str | None = None,
    keep_empty: bool = False,
) -> None:
    if not cards and not keep_empty:
        return
    timeline_placement(
        [timeline_card_payload(card) for card in cards],
        None,
        0,
        key=key,
        read_only=True,
        highlight_id=highlight_id,
        highlight_status=highlight_status,
    )


def timeline_card_payload(card: dict) -> dict:
    """Return the neutral card payload consumed by the timeline component."""
    artwork = artwork_payload(card)
    if card.get("kind") == "news":
        return {
            "id": str(card["id"]),
            "kind": "news",
            "year": card["year"],
            "title": card["event_title"],
            "question": card["question"],
            "meta": " · ".join(value for value in (card.get("region"), card.get("category")) if value),
            "composer": "",
            "note": card.get("background", ""),
            "recording": "",
            "qr_code": qr_data_url(card.get("source_url")),
            "qr_face": "reveal",
            "qr_label": card.get("source_title", ""),
            "spotify_code": None,
            "artwork": artwork,
        }
    return {
        "id": str(card["id"]),
        "kind": "music",
        "year": card["year"],
        "title": card["title"],
        "question": "",
        "meta": " · ".join(value for value in (card.get("period"), card.get("genre")) if value),
        "composer": card.get("composer", ""),
        "note": card.get("year_note", ""),
        "recording": card.get("spotify_recording", ""),
        "qr_code": qr_data_url(spotify_track_url(card)),
        "qr_face": "question",
        "qr_label": card.get("title", ""),
        "spotify_code": spotify_code_url(card),
        "artwork": artwork,
    }


def _render_game_controls(game: GameState) -> None:
    """Show the game actions; ending a game goes straight to its results."""
    if game.phase in {"playing", "revealed"}:
        end_column, restart_column = st.columns(2)
        if end_column.button("End game"):
            end_game(game)
            st.rerun()
        if restart_column.button("Restart game"):
            _restart(game)
            st.rerun()
        return

    restart_column, new_game_column = st.columns(2)
    if restart_column.button("Restart same game with same teams"):
        _restart(game)
        st.rerun()
    if new_game_column.button("New setup", type="primary"):
        st.session_state.game_state = None
        st.session_state.pop("setup_target", None)
        st.rerun()


def _restart(game: GameState) -> None:
    """Restart the current game with the same deck, seats, icons, and target."""
    deck_id = game.deck_id or DEFAULT_DECK_ID
    st.session_state.game_state = restart_game(
        game,
        unflagged_cards(list(load_deck(deck_id).iter_rows(named=True)), deck_id),
    )
