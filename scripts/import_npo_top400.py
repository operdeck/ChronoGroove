"""Import the 2025 Dutch NPO Klassiek Top 400 into the card catalog."""

import csv
import html
import re
from pathlib import Path
from urllib.request import urlopen


ROOT = Path(__file__).parents[1]
TRACKLIST_DATA_DIR = ROOT / "data" / "npo_klassiek_top_400_2025"
DATA_PATH = TRACKLIST_DATA_DIR / "works.csv"
SOURCE_URL = "https://www.hitnoteringen.nl/hitlijsten/klassieke-top-400/2025"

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


def fetch_ranked_works() -> list[tuple[int, str, str]]:
    page = urlopen(SOURCE_URL).read().decode("utf-8")
    pattern = re.compile(
        r'<span class="position rounded">\s*(\d+)\s*</span>.*?'
        r'<span class="artiest[^>]*>\s*(.*?)\s*</span>.*?'
        r'<span class="titel[^>]*>\s*(.*?)\s*</span>',
        re.S,
    )
    rows = [(int(rank), clean(composer), clean(title)) for rank, composer, title in pattern.findall(page)]
    unique = {rank: (composer, title) for rank, composer, title in rows}
    if len(unique) != 400:
        raise RuntimeError(f"Expected 400 unique ranks, found {len(unique)}")
    return [(rank, composer, title) for rank, (composer, title) in sorted(unique.items())]


def main() -> None:
    with DATA_PATH.open(newline="", encoding="utf-8") as handle:
        previous = {(row["composer"], row["title"]): row for row in csv.DictReader(handle)}

    output = []
    for rank, composer, title in fetch_ranked_works():
        old = previous.get((composer, title))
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

    with DATA_PATH.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=output[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(output)
    print(f"Imported {len(output)} titles from {SOURCE_URL}")


if __name__ == "__main__":
    main()