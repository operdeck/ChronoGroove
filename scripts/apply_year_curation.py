"""Apply source-backed composition or premiere years to a classical deck catalog."""

import argparse
import csv
from pathlib import Path


ROOT = Path(__file__).parents[1]
DEFAULT_DATA_PATH = ROOT / "data" / "npo_klassiek_top_400_2025" / "works.csv"
DEFAULT_CURATION_PATH = ROOT / "data" / "npo_klassiek_top_400_2025" / "year_curation.csv"
DEFAULT_BASES = ("composition", "premiere")
REQUIRED_FIELDS = ("id", "year", "year_basis", "source_url", "source_note")
MIN_YEAR = 1400
MAX_YEAR = 2100


def curated_years(
    curation_path: Path = DEFAULT_CURATION_PATH,
    allowed_bases: tuple[str, ...] = DEFAULT_BASES,
) -> dict[str, dict[str, str]]:
    """Read and validate a curation manifest against the deck's allowed year bases."""
    allowed = set(allowed_bases)
    with curation_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if tuple(reader.fieldnames or ()) != REQUIRED_FIELDS:
            raise ValueError(f"Expected curation fields: {', '.join(REQUIRED_FIELDS)}")
        entries = list(reader)
    years = {}
    for entry in entries:
        entry_id = entry["id"]
        if entry_id in years:
            raise ValueError(f"Duplicate curated work ID: {entry_id}")
        if not entry["year"].isdigit() or not MIN_YEAR <= int(entry["year"]) <= MAX_YEAR:
            raise ValueError(f"Invalid curated year for {entry_id}: {entry['year']}")
        if entry["year_basis"] not in allowed:
            raise ValueError(
                f"Invalid year basis for {entry_id}: {entry['year_basis']} "
                f"(expected one of {', '.join(allowed_bases)})"
            )
        if not entry["source_url"].startswith("https://") or not entry["source_note"]:
            raise ValueError(f"A source URL and note are required for {entry_id}")
        years[entry_id] = entry
    return years


def apply_curation(
    data_path: Path = DEFAULT_DATA_PATH,
    curation_path: Path = DEFAULT_CURATION_PATH,
    allowed_bases: tuple[str, ...] = DEFAULT_BASES,
) -> int:
    """Write curated years into a deck manifest and clear rows without a curation entry."""
    years = curated_years(curation_path, allowed_bases)
    with data_path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    catalog_ids = {row["id"] for row in rows}
    unknown_ids = sorted(set(years) - catalog_ids)
    if unknown_ids:
        raise ValueError(f"Curated IDs are not in the catalog: {', '.join(unknown_ids)}")

    for row in rows:
        entry = years.get(row["id"])
        if not entry:
            row["year"] = ""
            row["year_status"] = "pending"
            row["year_basis"] = ""
            row["year_source"] = ""
            row["year_note"] = ""
            continue
        row["year"] = entry["year"]
        row["year_status"] = "verified"
        row["year_basis"] = entry["year_basis"]
        row["year_source"] = entry["source_url"]
        row["year_note"] = entry["source_note"]

    fieldnames = [*rows[0].keys()]
    with data_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return len(years)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Apply curated composition or premiere years to a classical deck.")
    parser.add_argument("--data-path", type=Path, default=DEFAULT_DATA_PATH, help="works.csv to update")
    parser.add_argument("--curation-path", type=Path, default=DEFAULT_CURATION_PATH, help="curation manifest")
    parser.add_argument(
        "--allowed-bases",
        default=",".join(DEFAULT_BASES),
        help="comma-separated year bases this deck accepts (default: composition,premiere)",
    )
    args = parser.parse_args(argv)

    bases = tuple(part.strip() for part in args.allowed_bases.split(",") if part.strip())
    if not bases:
        parser.error("--allowed-bases needs at least one value")
    count = apply_curation(args.data_path, args.curation_path, bases)
    print(f"Applied {count} source-backed years ({', '.join(bases)}) to {args.data_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
