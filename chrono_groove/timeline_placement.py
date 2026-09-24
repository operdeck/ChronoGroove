"""Streamlit bridge for the React timeline-placement interaction."""

from pathlib import Path

import streamlit.components.v1 as components


COMPONENT_BUILD = Path(__file__).parent / "timeline_component" / "build"
_timeline_component = components.declare_component(
    "chronogroove_timeline_placement",
    path=str(COMPONENT_BUILD),
)


def timeline_placement(
    cards: list[dict],
    new_card: dict,
    selected_index: int,
    key: str,
    qr_code: str | None = None,
) -> int | None:
    """Render a fixed timeline and return the selected drop position."""
    return _timeline_component(
        cards=cards,
        new_card=new_card,
        selected_index=selected_index,
        qr_code=qr_code,
        default=selected_index,
        key=key,
    )