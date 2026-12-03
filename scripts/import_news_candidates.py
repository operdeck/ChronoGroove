"""Import candidate news cards from the review issues into a staging CSV."""

import argparse
import re
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).parents[1]
if str(ROOT) not in sys.path:  # keep `uv run python scripts/...` working
    sys.path.insert(0, str(ROOT))

from chrono_groove.news import write_news_records  # noqa: E402

if __package__:
    from .news_classification import classify_category, classify_region, source_kind_for
else:
    from news_classification import classify_category, classify_region, source_kind_for


NEWS_DATA_DIR = ROOT / "data" / "historie_1970_2026"
CANDIDATES_PATH = NEWS_DATA_DIR / "candidates.csv"
DEFAULT_ISSUES = (13, 14)

QUESTION_TEXT = re.compile(r"^\s*(?P<number>\d+)\.\s+\*\*Vraagzijde:\*\*\s+(?P<question>.+?)\s*$")
NUMBERED_REVEAL = re.compile(
    r"^\s*\*\*Bij omdraaien:\*\*\s+\*\*(?P<year>\d{4})\s+—\s+(?P<title>.*?)\*\*\s*(?P<background>.*?)\s*$"
)
NUMBERED_SOURCE = re.compile(r"^\s*\*\*Bron:\*\*\s+\[(?P<title>.+?)\]\((?P<url>https?://.+)\)\s*$")
REVEAL_TEXT = re.compile(r"^\*\*(?P<year>\d{4})\s+—\s+(?P<title>.*?)\*\*\s*(?P<background>.*)$")
SOURCE_LINK = re.compile(r"\[(?P<title>.+?)\]\((?P<url>https?://.+)\)")
DUTCH_DATE = re.compile(
    r"\b(?P<day>\d{1,2})\s+(?P<month>januari|februari|maart|april|mei|juni|juli|augustus|"
    r"september|oktober|november|december)(?:\s+(?P<year>\d{4}))?"
)


def parse_numbered_records(markdown: str, issue: int) -> list[dict]:
    """Parse the numbered question/reveal/source blocks used in the pilot issue."""
    records = []
    current = None
    for line in markdown.splitlines():
        question_match = QUESTION_TEXT.match(line)
        if question_match:
            current = {
                "number": int(question_match["number"]),
                "question": question_match["question"],
            }
            continue
        if current is None:
            continue
        reveal_match = NUMBERED_REVEAL.match(line)
        if reveal_match:
            current |= {
                "year": reveal_match["year"],
                "title": reveal_match["title"],
                "background": reveal_match["background"],
            }
            continue
        source_match = NUMBERED_SOURCE.match(line)
        if source_match and {"year", "title", "background"} <= current.keys():
            records.append(
                record_from_parts(
                    current["number"],
                    current["question"],
                    current["year"],
                    current["title"],
                    current["background"],
                    source_match["title"],
                    source_match["url"],
                    issue,
                )
            )
            current = None
    return records


def parse_table_records(markdown: str, issue: int) -> list[dict]:
    """Parse the markdown table rows used in the follow-up candidate issue."""
    records = []
    for line in markdown.splitlines():
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != 4 or not cells[0].isdigit():
            continue
        number, question, reveal, source = cells
        reveal_match = REVEAL_TEXT.match(reveal)
        source_match = SOURCE_LINK.search(source)
        if not reveal_match or not source_match:
            raise ValueError(f"Could not parse issue #{issue} item {number}")
        records.append(
            record_from_parts(
                int(number),
                question,
                reveal_match["year"],
                reveal_match["title"],
                reveal_match["background"],
                source_match["title"],
                source_match["url"],
                issue,
            )
        )
    return records


def parse_issue_body(body: str, issue: int) -> list[dict]:
    """Parse one issue body, supporting both candidate formats."""
    records = parse_numbered_records(body, issue) + parse_table_records(body, issue)
    return sorted(records, key=lambda record: record["id"])


def fetch_issue_body(issue: int) -> str:
    """Read an issue body through the GitHub CLI."""
    result = subprocess.run(
        ["gh", "issue", "view", str(issue), "--json", "body", "-q", ".body"],
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout


def collect_records(issues: tuple[int, ...] = DEFAULT_ISSUES) -> list[dict]:
    """Harvest every candidate from the given issues and reject duplicate numbers."""
    records = []
    for issue in issues:
        records.extend(parse_issue_body(fetch_issue_body(issue), issue))
    numbers = [record["id"] for record in records]
    if len(numbers) != len(set(numbers)):
        raise ValueError("The issues contain duplicate candidate numbers")
    return sorted(records, key=lambda record: record["id"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Stage candidate news cards from the review issues.")
    parser.add_argument(
        "--issue",
        action="append",
        dest="issues",
        type=int,
        help="issue number to import; repeat to import several (default: 13 and 14)",
    )
    parser.add_argument("--output", type=Path, default=CANDIDATES_PATH)
    args = parser.parse_args(argv)

    issues = tuple(args.issues) if args.issues else DEFAULT_ISSUES
    records = collect_records(issues)
    count = write_news_records(records, args.output)
    years = [record["year"] for record in records]
    print(f"Staged {count} candidate news cards from {', '.join(f'#{issue}' for issue in issues)} in {args.output}")
    print(f"Years {min(years)}-{max(years)}. Statuses stay 'candidate' until review publishing.")
    return 0


def date_basis_for(background: str, year: int) -> str:
    """Describe the calendar anchor a card's year is based on."""
    match = DUTCH_DATE.search(background)
    if not match:
        return f"Jaar waarin de gebeurtenis plaatsvond ({year})"
    day, month, found_year = match.group("day"), match.group("month"), match.group("year")
    return f"Gebeurtenis op {day} {month} {found_year or year}"


def record_from_parts(
    number: int,
    question: str,
    year: str | int,
    title: str,
    background: str,
    source_title: str,
    source_url: str,
    issue: int,
) -> dict:
    """Build one staging record from parsed issue text."""
    year_value = int(year)
    clean_title = re.sub(r"\s+", " ", title).strip().rstrip(".").strip()
    clean_question = re.sub(r"\s+", " ", question).strip()
    clean_background = re.sub(r"\s+", " ", background).strip()
    return {
        "id": f"historie-{number:03d}",
        "year": year_value,
        "date_basis": date_basis_for(clean_background, year_value),
        "event_title": clean_title,
        "question": clean_question,
        "background": clean_background,
        "region": classify_region(clean_title, clean_question, clean_background),
        "category": classify_category(clean_title, clean_question, clean_background),
        "source_url": source_url.strip(),
        "source_title": re.sub(r"\s+", " ", source_title).strip(),
        "source_kind": source_kind_for(source_url),
        "source_claim": "Onderbouwt de gebeurtenis en het jaartal; claim- en broncontrole volgt in de reviewfase.",
        "review_status": "candidate",
        "review_notes": f"Geïmporteerd uit issue #{issue}; geen menselijke broncontrole of onafhankelijke modelreview uitgevoerd.",
        "provenance": f"github:operdeck/ChronoGroove#{issue}",
    }


if __name__ == "__main__":
    raise SystemExit(main())

