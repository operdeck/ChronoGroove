"""Validate staged news candidates and publish the playable news deck."""

import argparse
import csv
import sys
from pathlib import Path


ROOT = Path(__file__).parents[1]
if str(ROOT) not in sys.path:  # keep `uv run python scripts/...` working
    sys.path.insert(0, str(ROOT))

from chrono_groove.news import (  # noqa: E402
    NEWS_COLUMNS,
    PLAYABLE_STATUS,
    read_news_records,
    spread_summary,
    validate_news_records,
    write_news_records,
)


NEWS_DATA_DIR = ROOT / "data" / "historie_1970_2026"
CANDIDATES_PATH = NEWS_DATA_DIR / "candidates.csv"
EVENTS_PATH = NEWS_DATA_DIR / "events.csv"
OVERRIDES_PATH = NEWS_DATA_DIR / "review_overrides.csv"
DROPPED_STATUSES = {"hold", "needs_review"}
OVERRIDABLE_FIELDS = tuple(column for column in NEWS_COLUMNS if column not in {"id", "provenance"})
DEFERRED_REVIEW_NOTE = (
    "Gepubliceerd zonder menselijke broncontrole of onafhankelijke modelreview; "
    "de reviewpoort uit #12 fase 4 staat nog open."
)


def read_overrides(path: Path = OVERRIDES_PATH) -> dict[str, dict]:
    """Read editorial corrections; empty cells leave the imported value unchanged."""
    if not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        unknown = set(reader.fieldnames or ()) - set(NEWS_COLUMNS)
        if unknown:
            raise ValueError(f"Unknown override columns: {', '.join(sorted(unknown))}")
        overrides: dict[str, dict] = {}
        for row in reader:
            record_id = (row.get("id") or "").strip()
            if not record_id:
                raise ValueError("Every review override needs an id")
            if record_id in overrides:
                raise ValueError(f"Duplicate review override for {record_id}")
            values = {
                column: str(value).strip()
                for column, value in row.items()
                if column in OVERRIDABLE_FIELDS and str(value or "").strip()
            }
            if values:
                overrides[record_id] = values
    return overrides


def apply_overrides(records: list[dict], overrides: dict[str, dict]) -> list[dict]:
    """Apply editorial corrections to staged records."""
    if not overrides:
        return list(records)
    known = {str(record.get("id")) for record in records}
    unknown = sorted(set(overrides) - known)
    if unknown:
        raise ValueError(f"Review overrides reference unknown cards: {', '.join(unknown)}")
    return [{**record, **overrides.get(str(record.get("id")), {})} for record in records]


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
    overrides_path: Path = OVERRIDES_PATH,
) -> list[dict]:
    """Publish eligible candidates, with editorial overrides applied, to the runtime deck."""
    records = read_news_records(candidates_path)
    if not records:
        raise ValueError(f"No candidate news records found in {candidates_path}")
    records = apply_overrides(records, read_overrides(overrides_path))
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
    parser.add_argument("--overrides", type=Path, default=OVERRIDES_PATH)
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
        overrides_path=args.overrides,
    )
    print(coverage_report(published))
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
