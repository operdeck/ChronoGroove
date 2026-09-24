"""Apply design-time, source-backed composition or premiere years to the catalog."""

import csv
from pathlib import Path


ROOT = Path(__file__).parents[1]
TRACKLIST_DATA_DIR = ROOT / "data" / "npo_klassiek_top_400_2025"
DATA_PATH = TRACKLIST_DATA_DIR / "works.csv"
CURATION_PATH = TRACKLIST_DATA_DIR / "year_curation.csv"
REQUIRED_FIELDS = ("id", "year", "year_basis", "source_url", "source_note")
VALID_BASES = {"composition", "premiere"}


def curated_years(curation_path: Path = CURATION_PATH) -> dict[str, dict[str, str]]:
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
        if not entry["year"].isdigit() or not 1400 <= int(entry["year"]) <= 2100:
            raise ValueError(f"Invalid curated year for {entry_id}: {entry['year']}")
        if entry["year_basis"] not in VALID_BASES:
            raise ValueError(f"Invalid year basis for {entry_id}: {entry['year_basis']}")
        if not entry["source_url"].startswith("https://") or not entry["source_note"]:
            raise ValueError(f"A source URL and note are required for {entry_id}")
        years[entry_id] = entry
    return years


def apply_curation(data_path: Path = DATA_PATH, curation_path: Path = CURATION_PATH) -> int:
    years = curated_years(curation_path)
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


if __name__ == "__main__":
    count = apply_curation()
    print(f"Applied {count} source-backed composition or premiere years")