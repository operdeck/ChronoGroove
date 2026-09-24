"""Deprecated: automatic year inference is no longer part of the catalog workflow."""

import csv
import json
import re
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen


ROOT = Path(__file__).parents[1]
TRACKLIST_DATA_DIR = ROOT / "data" / "npo_klassiek_top_400_2025"
DATA_PATH = TRACKLIST_DATA_DIR / "works.csv"
CACHE_PATH = TRACKLIST_DATA_DIR / "wikidata_year_cache.json"
API_URL = "https://www.wikidata.org/w/api.php"
WIKIPEDIA_API_URL = "https://en.wikipedia.org/w/api.php"


def api(params: dict) -> dict:
    query = urlencode({**params, "format": "json"})
    request = Request(f"{API_URL}?{query}", headers={"User-Agent": "chrono-groove/0.1"})
    for attempt in range(5):
        try:
            with urlopen(request, timeout=20) as response:
                return json.load(response)
        except Exception as error:
            if getattr(error, "code", None) != 429 or attempt == 4:
                raise
            time.sleep(5 * (attempt + 1))


def wikipedia_work_candidates(title: str, composer: str) -> list[dict]:
    query = urlencode(
        {
            "action": "query",
            "list": "search",
            "srsearch": f"{title} {composer}",
            "format": "json",
            "srlimit": 5,
        }
    )
    request = Request(f"{WIKIPEDIA_API_URL}?{query}", headers={"User-Agent": "chrono-groove/0.1"})
    with urlopen(request, timeout=20) as response:
        search_results = json.load(response).get("query", {}).get("search", [])
    page_ids = "|".join(str(result["pageid"]) for result in search_results)
    if not page_ids:
        return []
    query = urlencode({"action": "query", "pageids": page_ids, "prop": "pageprops", "format": "json"})
    request = Request(f"{WIKIPEDIA_API_URL}?{query}", headers={"User-Agent": "chrono-groove/0.1"})
    with urlopen(request, timeout=20) as response:
        pages = json.load(response).get("query", {}).get("pages", {}).values()
    return [
        {"id": page.get("pageprops", {}).get("wikibase_item"), "label": page.get("title", "")}
        for page in pages
        if page.get("pageprops", {}).get("wikibase_item")
    ]


def entity_claims(entity_id: str) -> dict:
    with urlopen(
        Request(
            f"https://www.wikidata.org/wiki/Special:EntityData/{entity_id}.json",
            headers={"User-Agent": "chrono-groove/0.1"},
        ),
        timeout=20,
    ) as response:
        return json.load(response).get("entities", {}).get(entity_id, {}).get("claims", {})


def year_from_claims(claims: dict) -> int | None:
    for property_id in ("P571", "P577"):
        for claim in claims.get(property_id, []):
            value = claim.get("mainsnak", {}).get("datavalue", {}).get("value", {})
            match = re.match(r"\+(\d{4})-", value.get("time", "") if isinstance(value, dict) else "")
            if match:
                return int(match.group(1))
    return None


def search_candidates(title: str) -> list[dict]:
    simplified = re.sub(r"\([^)]*\)|[’‘“”]", " ", title)
    simplified = re.sub(r"\s+", " ", simplified).strip()
    terms = [simplified]
    replacements = {
        "symfonie": "symphony",
        "pianoconcert": "piano concerto",
        "vioolconcert": "violin concerto",
        "celloconcert": "cello concerto",
        "strijkkwartet": "string quartet",
        "pianosonate": "piano sonata",
        "de notenkraker": "the nutcracker",
        "het zwanenmeer": "swan lake",
        "de vuurvogel": "the firebird",
        "schilderijen van een tentoonstelling": "pictures at an exhibition",
    }
    lowered = simplified.lower()
    for source, target in replacements.items():
        if source in lowered:
            terms.append(re.sub(source, target, lowered, flags=re.IGNORECASE))
    candidates = []
    seen = set()
    for term in terms:
        for result in api({"action": "wbsearchentities", "search": term, "language": "en", "limit": 8}).get("search", []):
            if result["id"] not in seen:
                seen.add(result["id"])
                candidates.append(result)
        time.sleep(0.25)
    return candidates


def resolve_year(title: str, composer: str, cache: dict) -> dict | None:
    cache_key = f"{composer}|{title}"
    if cache_key in cache:
        return cache[cache_key]

    candidates = wikipedia_work_candidates(title, composer)
    for candidate in candidates:
        entity_id = candidate["id"]
        claims = entity_claims(entity_id)
        year = year_from_claims(claims)
        if year:
            result = {"year": year, "wikidata_id": entity_id, "wikidata_label": candidate.get("label", "")}
            cache[cache_key] = result
            return result
    cache[cache_key] = None
    return None


def main() -> None:
    cache = json.loads(CACHE_PATH.read_text()) if CACHE_PATH.exists() else {}
    with DATA_PATH.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    verified = 0
    pending = 0
    for index, row in enumerate(rows, start=1):
        result = resolve_year(row["title"], row["composer"], cache)
        if result:
            row["year"] = str(result["year"])
            row["year_status"] = "verified"
            row["year_source"] = f"Wikidata:{result['wikidata_id']}"
            verified += 1
        else:
            row["year"] = ""
            row["year_status"] = "pending"
            row["year_source"] = ""
            pending += 1
        if index % 25 == 0:
            print(f"Processed {index}/{len(rows)} works")
            CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False, indent=2) + "\n")

    CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False, indent=2) + "\n")
    with DATA_PATH.open("w", newline="", encoding="utf-8") as handle:
        fieldnames = [*rows[0].keys()]
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"Verified {verified} work-level dates; left {pending} dates pending")


if __name__ == "__main__":
    raise SystemExit(
        "Automatic Wikidata lookup is disabled. Curate source-backed dates in "
        "data/npo_klassiek_top_400_2025/year_curation.csv "
        "and run scripts/apply_year_curation.py instead."
    )