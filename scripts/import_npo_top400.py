"""Import the ranked NPO Klassiek Top 400 works list into the music manifest."""

import argparse
import html
import re
from pathlib import Path
from urllib.request import urlopen

if __package__:
    from .works_manifest import read_works_csv, write_works_csv
else:
    from works_manifest import read_works_csv, write_works_csv


ROOT = Path(__file__).parents[1]
TRACKLIST_DATA_DIR = ROOT / "data" / "npo_klassiek_top_400_2025"
DATA_PATH = TRACKLIST_DATA_DIR / "works.csv"
SOURCE_URL = "https://www.hitnoteringen.nl/hitlijsten/klassieke-top-400/2025"
EXPECTED_RANKS = 400

COMPOSER_PERIOD = {
    "Johann Sebastian Bach": "Baroque",
    "Georg Friedrich Händel": "Baroque",
    "George Frideric Handel": "Baroque",
    "Antonio Vivaldi": "Baroque",
    "Henry Purcell": "Baroque",
    "Domenico Scarlatti": "Baroque",
    "Claudio Monteverdi": "Baroque",
    "Wolfgang Amadeus Mozart": "Classical",
    "Joseph Haydn": "Classical",
    "Christoph Willibald von Gluck": "Classical",
    "Ludwig van Beethoven": "Classical/Romantic",
}

COMPOSER_YEAR = {
    "Johann Sebastian Bach": 1730,
    "Georg Friedrich Händel": 1735,
    "George Frideric Handel": 1735,
    "Antonio Vivaldi": 1715,
    "Henry Purcell": 1685,
    "Domenico Scarlatti": 1735,
    "Claudio Monteverdi": 1615,
    "Wolfgang Amadeus Mozart": 1785,
    "Joseph Haydn": 1785,
    "Christoph Willibald von Gluck": 1760,
    "Ludwig van Beethoven": 1810,
    "Frédéric Chopin": 1840,
    "Franz Schubert": 1825,
    "Johannes Brahms": 1875,
    "Pyotr Ilyich Tchaikovsky": 1885,
    "Pjotr Iljitsj Tsjaikovski": 1885,
    "Antonín Dvořák": 1890,
    "Claude Debussy": 1900,
    "Maurice Ravel": 1915,
    "Igor Stravinsky": 1915,
    "Gustav Mahler": 1900,
    "Arvo Pärt": 1980,
}


def clean(value: str) -> str:
    return html.unescape(re.sub(r"\s+", " ", value)).strip()


def genre_for(title: str) -> str:
    lowered = title.lower()
    for marker, genre in (
        ("soundtrack", "Film music"),
        ("film score", "Film music"),
        ("opera", "Opera"),
        ("requiem", "Sacred"),
        ("missa", "Sacred"),
        ("stabat", "Sacred"),
        ("cantate", "Sacred"),
        ("symfon", "Orchestral"),
        ("symph", "Orchestral"),
        ("concert", "Concerto"),
        ("piano", "Keyboard"),
        ("sonat", "Chamber"),
        ("kwartet", "Chamber"),
        ("quartet", "Chamber"),
        ("suite", "Orchestral"),
        ("ballet", "Ballet"),
    ):
        if marker in lowered:
            return genre
    return "Vocal/Orchestral"


def parse_ranked_works(page: str, expected_ranks: int = EXPECTED_RANKS) -> list[tuple[int, str, str]]:
    """Parse the ranked composer and work rows from the source page."""
    pattern = re.compile(
        r'<span class="position rounded">\s*(\d+)\s*</span>.*?'
        r'<span class="artiest[^>]*>\s*(.*?)\s*</span>.*?'
        r'<span class="titel[^>]*>\s*(.*?)\s*</span>',
        re.S,
    )
    rows = [(int(rank), clean(composer), clean(title)) for rank, composer, title in pattern.findall(page)]
    unique = {rank: (composer, title) for rank, composer, title in rows}
    if len(unique) != expected_ranks:
        raise RuntimeError(f"Expected {expected_ranks} unique ranks, found {len(unique)}")
    return [(rank, composer, title) for rank, (composer, title) in sorted(unique.items())]


def fetch_ranked_works(source_url: str = SOURCE_URL, expected_ranks: int = EXPECTED_RANKS) -> list[tuple[int, str, str]]:
    """Fetch and parse the ranked works list from the configured source."""
    page = urlopen(source_url).read().decode("utf-8")
    return parse_ranked_works(page, expected_ranks)


def build_rows(
    ranked: list[tuple[int, str, str]],
    previous_by_work: dict[tuple[str, str], dict],
) -> list[dict]:
    """Build manifest rows, keeping already curated metadata and flagging estimated years."""
    output = []
    for rank, composer, title in ranked:
        old = previous_by_work.get((composer, title))
        exact_year = old and old.get("year")
        year = int(exact_year) if exact_year else COMPOSER_YEAR.get(composer, 1900)
        output.append(
            {
                "id": f"{rank:03d}",
                "source_rank": rank,
                "composer": composer,
                "year": year,
                "year_status": "exact" if exact_year else "estimated",
                "title": title,
                "period": old["period"] if old else COMPOSER_PERIOD.get(composer, "Modern/Contemporary"),
                "genre": old["genre"] if old else genre_for(title),
                "fact": old["fact"] if old else f"Ranked #{rank} in the Dutch NPO Klassiek Top 400 (2025).",
            }
        )
    return output


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Import a ranked classical works list into a music deck manifest.")
    parser.add_argument("--source-url", default=SOURCE_URL, help="ranked list page to import")
    parser.add_argument("--data-path", type=Path, default=DATA_PATH, help="works.csv to write")
    parser.add_argument("--expected-ranks", type=int, default=EXPECTED_RANKS, help="number of unique ranks to require")
    args = parser.parse_args(argv)

    previous = read_works_csv(args.data_path)
    previous_by_work = {(row["composer"], row["title"]): row for row in previous}
    rows = build_rows(fetch_ranked_works(args.source_url, args.expected_ranks), previous_by_work)
    write_works_csv(rows, args.data_path)
    print(f"Imported {len(rows)} ranked works from {args.source_url} into {args.data_path}")
    print("Estimated years stay unplayable until year_curation.csv supplies source-backed years.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())