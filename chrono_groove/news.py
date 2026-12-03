"""Typed schema, validation, and coverage helpers for the news timeline deck."""

from collections import Counter
from pathlib import Path

import polars as pl


NEWS_COLUMNS = [
    "id",
    "year",
    "date_basis",
    "event_title",
    "question",
    "background",
    "region",
    "category",
    "source_url",
    "source_title",
    "source_kind",
    "source_claim",
    "review_status",
    "review_notes",
    "provenance",
]
REQUIRED_TEXT_COLUMNS = tuple(column for column in NEWS_COLUMNS if column not in {"year", "review_notes"})
REVIEW_STATUSES = ("candidate", "needs_review", "verified", "hold")
PLAYABLE_STATUS = "verified"
MIN_YEAR = 1970
MAX_YEAR = 2026


def read_news_records(path: Path) -> list[dict]:
    """Read typed news records without filtering; a missing file yields no records."""
    if not path.exists():
        return []
    frame = pl.read_csv(path, schema_overrides={"year": pl.Int64})
    return frame.to_dicts()


def validate_news_record(record: dict) -> list[str]:
    """Return the publication problems for one news record."""
    problems = []
    for column in REQUIRED_TEXT_COLUMNS:
        if not str(record.get(column) or "").strip():
            problems.append(f"missing {column}")

    try:
        year = int(record["year"])
    except (KeyError, TypeError, ValueError):
        problems.append("year is not an integer")
    else:
        if not MIN_YEAR <= year <= MAX_YEAR:
            problems.append(f"year {year} is outside {MIN_YEAR}-{MAX_YEAR}")

    status = str(record.get("review_status") or "").strip()
    if status and status not in REVIEW_STATUSES:
        problems.append(f"unknown review status {status!r}")

    source_url = str(record.get("source_url") or "").strip()
    if source_url and not source_url.startswith("https://"):
        problems.append("source_url must be an https link")
    return problems


def validate_news_records(records: list[dict]) -> dict[str, list[str]]:
    """Return record-keyed problems, including duplicate and missing identifiers."""
    problems: dict[str, list[str]] = {}
    counts = Counter(str(record.get("id") or "").strip() for record in records)
    for index, record in enumerate(records):
        record_id = str(record.get("id") or "").strip() or f"row-{index + 1}"
        record_problems = validate_news_record(record)
        if counts[record_id] > 1:
            record_problems.append("duplicate id")
        if record_problems:
            problems[record_id] = record_problems
    return problems


def playable_news_records(records: list[dict]) -> list[dict]:
    """Keep only valid, verified records with unique identifiers."""
    playable = []
    seen: set[str] = set()
    for record in records:
        record_id = str(record.get("id") or "").strip()
        if not record_id or record_id in seen:
            continue
        if record.get("review_status") != PLAYABLE_STATUS:
            continue
        if validate_news_record(record):
            continue
        seen.add(record_id)
        playable.append({**record, "id": record_id, "year": int(record["year"])})
    return playable


def write_news_records(records: list[dict], path: Path) -> int:
    """Write typed news records in the published column order."""
    rows = [{column: record.get(column, "") for column in NEWS_COLUMNS} for record in records]
    schema = {column: pl.String for column in NEWS_COLUMNS} | {"year": pl.Int64}
    path.parent.mkdir(parents=True, exist_ok=True)
    pl.DataFrame(rows, schema=schema, orient="row").write_csv(path)
    return len(rows)


def decade_label(year: int) -> str:
    """Return the decade label used for spread checks and catalog filters."""
    start = int(year) // 10 * 10
    return f"{start}–{start + 9}"


def spread_summary(records: list[dict]) -> dict[str, Counter]:
    """Count published cards per decade, region, and category."""
    return {
        "decade": Counter(decade_label(int(record["year"])) for record in records),
        "region": Counter(str(record.get("region") or "Onbekend") for record in records),
        "category": Counter(str(record.get("category") or "Onbekend") for record in records),
    }
