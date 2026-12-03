"""Validate staged news candidates and publish the playable news deck."""

import argparse
import sys
from pathlib import Path


ROOT = Path(__file__).parents[1]
if str(ROOT) not in sys.path:  # keep `uv run python scripts/...` working
    sys.path.insert(0, str(ROOT))

from chrono_groove.news import (  # noqa: E402
    PLAYABLE_STATUS,
    read_news_records,
    spread_summary,
    validate_news_records,
    write_news_records,
)


NEWS_DATA_DIR = ROOT / "data" / "historie_1970_2026"
CANDIDATES_PATH = NEWS_DATA_DIR / "candidates.csv"
EVENTS_PATH = NEWS_DATA_DIR / "events.csv"
DROPPED_STATUSES = {"hold", "needs_review"}
DEFERRED_REVIEW_NOTE = (
    "Gepubliceerd zonder menselijke broncontrole of onafhankelijke modelreview; "
    "de reviewpoort uit #12 fase 4 staat nog open."
)


def publishable_records(records: list[dict], *, accept_unreviewed: bool = False) -> list[dict]:
    """Return records that may enter the playable deck, or raise on invalid staging data."""
    problems = validate_news_records(records)
    if problems:
        details = "; ".join(f"{record_id}: {', '.join(items)}" for record_id, items in problems.items())
        raise ValueError(f"News candidates failed validation: {details}")

    published = []
    for record in records:
        status = record.get("review_status")
        if status in DROPPED_STATUSES:
            continue
        if status != PLAYABLE_STATUS:
            if not accept_unreviewed:
                continue
            note = str(record.get("review_notes") or "").strip()
            record = {
                **record,
                "review_status": PLAYABLE_STATUS,
                "review_notes": f"{note} {DEFERRED_REVIEW_NOTE}".strip(),
            }
        published.append(record)
    return published


def publish(
    candidates_path: Path = CANDIDATES_PATH,
    output_path: Path = EVENTS_PATH,
    *,
    accept_unreviewed: bool = False,
) -> list[dict]:
    """Publish eligible candidates to the runtime news deck."""
    records = read_news_records(candidates_path)
    if not records:
        raise ValueError(f"No candidate news records found in {candidates_path}")
    published = publishable_records(records, accept_unreviewed=accept_unreviewed)
    write_news_records(published, output_path)
    return published


def coverage_report(records: list[dict]) -> str:
    """Summarize publication coverage per decade, region, and category."""
    summary = spread_summary(records)
    lines = [f"{len(records)} playable news cards"]
    for label in ("decade", "region", "category"):
        counts = " · ".join(f"{key} {value}" for key, value in sorted(summary[label].items()))
        lines.append(f"{label}: {counts}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Publish the playable news timeline deck.")
    parser.add_argument("--candidates", type=Path, default=CANDIDATES_PATH)
    parser.add_argument("--output", type=Path, default=EVENTS_PATH)
    parser.add_argument(
        "--accept-unreviewed",
        action="store_true",
        help="publish valid candidates while the editorial review gate is still open",
    )
    args = parser.parse_args(argv)

    published = publish(
        args.candidates,
        args.output,
        accept_unreviewed=args.accept_unreviewed,
    )
    print(coverage_report(published))
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
