"""Player-reported card flags that exclude a card until it is groomed."""

import csv
from datetime import UTC, datetime
from pathlib import Path


FLAGS_PATH = Path(__file__).parents[1] / "data" / "card_flags.csv"
FLAG_COLUMNS = [
    "deck_id",
    "card_id",
    "card_title",
    "year",
    "outcome",
    "reason",
    "status",
    "flagged_at",
    "cleared_at",
    "resolution",
]
OPEN_STATUS = "open"
CLEARED_STATUS = "cleared"


def _timestamp(now: datetime | None) -> str:
    return (now or datetime.now(UTC)).isoformat(timespec="seconds")


def normalize_card_id(value) -> str:
    """Canonical card id: numeric ids lose padding, others stay as-is."""
    text = str(value).strip()
    return str(int(text)) if text.isdigit() else text


def read_flags(path: Path = FLAGS_PATH) -> list[dict]:
    """Read all flag rows, including cleared ones."""
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def open_flag_keys(path: Path = FLAGS_PATH) -> set[tuple[str, str]]:
    """Return (deck_id, card_id) pairs whose flag is still open."""
    return {
        (str(row.get("deck_id", "")), normalize_card_id(row.get("card_id", "")))
        for row in read_flags(path)
        if row.get("status") == OPEN_STATUS
    }


def card_identity(card: dict) -> tuple[str, str]:
    """Return the stable id and a readable title for a card row."""
    title = card.get("event_title") or card.get("title") or ""
    return normalize_card_id(card.get("id", "")), str(title)


def append_flag(
    deck_id: str,
    card: dict,
    outcome: bool,
    reason: str,
    *,
    path: Path = FLAGS_PATH,
    now: datetime | None = None,
) -> dict:
    """Record a player's disagreement with a revealed card."""
    reason = reason.strip()
    if not reason:
        raise ValueError("A card flag needs a short reason")
    card_id, title = card_identity(card)
    if not deck_id or not card_id:
        raise ValueError("A card flag needs a deck and a card id")
    if (deck_id, card_id) in open_flag_keys(path):
        raise ValueError("This card is already flagged")

    row = {
        "deck_id": deck_id,
        "card_id": card_id,
        "card_title": title,
        "year": str(card.get("year", "")),
        "outcome": "correct" if outcome else "incorrect",
        "reason": reason,
        "status": OPEN_STATUS,
        "flagged_at": _timestamp(now),
        "cleared_at": "",
        "resolution": "",
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FLAG_COLUMNS, lineterminator="\n")
        if write_header:
            writer.writeheader()
        writer.writerow(row)
    return row


def clear_flag(
    deck_id: str,
    card_id: str,
    resolution: str,
    *,
    path: Path = FLAGS_PATH,
    now: datetime | None = None,
) -> bool:
    """Clear an open flag after grooming; returns whether a row changed."""
    resolution = resolution.strip()
    if not resolution:
        raise ValueError("Clearing a flag needs a resolution note")
    rows = read_flags(path)
    changed = False
    for row in rows:
        if (
            row.get("deck_id") == deck_id
            and normalize_card_id(row.get("card_id", "")) == normalize_card_id(card_id)
            and row.get("status") == OPEN_STATUS
        ):
            row["status"] = CLEARED_STATUS
            row["cleared_at"] = _timestamp(now)
            row["resolution"] = resolution
            changed = True
    if changed:
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=FLAG_COLUMNS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    return changed


def unflagged_cards(cards, deck_id: str, path: Path = FLAGS_PATH) -> list[dict]:
    """Drop cards whose flag is still open for this deck."""
    flagged = open_flag_keys(path)
    return [
        card
        for card in cards
        if (deck_id, normalize_card_id(card.get("id", ""))) not in flagged
    ]
