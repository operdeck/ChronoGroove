"""Audit the news deck's sources, year mentions, and reveal links.

For every published card this fetches the cited source, records the HTTP result,
the final URL, whether the card's year appears on the page, and how many event
title terms appear near that year. The report is a reproducible snapshot that
flags cards needing editorial attention; it is not a substitute for reading the
source.
"""

import argparse
import csv
import html
import json
import re
import ssl
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urlencode, urlparse
from urllib.request import Request, urlopen

try:  # macOS Python often lacks the system CA bundle that curl uses
    import certifi

    SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())
except ImportError:  # pragma: no cover - certifi ships with the runtime dependencies
    SSL_CONTEXT = ssl.create_default_context()


ROOT = Path(__file__).parents[1]
NEWS_DATA_DIR = ROOT / "data" / "historie_1970_2026"
EVENTS_PATH = NEWS_DATA_DIR / "events.csv"
REPORT_PATH = NEWS_DATA_DIR / "source_check.csv"
REPORT_COLUMNS = [
    "id",
    "http_status",
    "link_status",
    "final_url",
    "content_type",
    "year_found",
    "event_terms_found",
    "event_terms_total",
    "verdict",
    "cross_check_url",
    "cross_check_year",
    "page_title",
    "year_context",
    "notes",
]
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)
WIKIMEDIA_USER_AGENT = "ChronoGroove/0.1 (https://github.com/operdeck/ChronoGroove)"
STOPWORDS = {
    "aan", "als", "bij", "dat", "deze", "door", "een", "eerst", "eerste", "het", "hun",
    "naar", "niet", "onder", "over", "tijdens", "voor", "vooral", "waar", "waren", "werd",
    "werden", "wordt", "zijn", "with", "from", "that", "this", "their", "were", "when",
    "which", "after", "before", "into", "over", "under", "during",
}
TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.S | re.I)
SCRIPT_STYLE = re.compile(r"<(script|style|noscript)[^>]*>.*?</\1>", re.S | re.I)
TAG = re.compile(r"<[^>]+>")


def fetch(url: str, timeout: int = 25, attempts: int = 2) -> tuple[int, str, str, str]:
    """Return status, final URL, content type, and decoded body, retrying transient failures."""
    agent = WIKIMEDIA_USER_AGENT if "wikipedia.org" in urlparse(url).netloc else USER_AGENT
    request = Request(
        url,
        headers={
            "User-Agent": agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "nl,en;q=0.8",
        },
    )
    last_error: Exception | None = None
    for attempt in range(attempts):
        try:
            with urlopen(request, timeout=timeout, context=SSL_CONTEXT) as response:
                content_type = response.headers.get_content_type()
                charset = response.headers.get_content_charset() or "utf-8"
                body = response.read(3_000_000)
                return response.status, response.geturl(), content_type, body.decode(charset, "replace")
        except HTTPError as error:
            if error.code in {429, 500, 502, 503, 504} and attempt + 1 < attempts:
                last_error = error
                time.sleep(1 + attempt)
                continue
            raise
        except (URLError, TimeoutError, OSError) as error:
            last_error = error
            if attempt + 1 < attempts:
                time.sleep(1 + attempt)
                continue
            raise
    raise RuntimeError(f"Could not fetch {url}: {last_error}")


def page_text(page: str) -> str:
    """Reduce an HTML page to collapsed visible text."""
    without_scripts = SCRIPT_STYLE.sub(" ", page)
    return re.sub(r"\s+", " ", html.unescape(TAG.sub(" ", without_scripts))).strip()


def event_terms(title: str) -> list[str]:
    """Pick distinctive words from an event title for overlap checks."""
    words = re.findall(r"[a-zA-ZÀ-ÿ0-9]{4,}", title.lower())
    return [word for word in dict.fromkeys(words) if word not in STOPWORDS][:6]


def search_phrase(record: dict) -> str:
    """Derive a Wikipedia search phrase from the source title or URL slug."""
    source_title = record.get("source_title", "")
    if " — " in source_title:
        phrase = source_title.split(" — ", 1)[1]
    elif source_title and source_title.lower() not in {"wikipedia", "wikipedia (en)", "wikipedia (nl)"}:
        phrase = source_title
    else:
        slug = unquote(urlparse(record["source_url"]).path).rstrip("/").rsplit("/", 1)[-1]
        phrase = slug.replace("_", " ")
    return re.sub(r"\s+", " ", phrase).strip()


def _wiki_api(params: dict, timeout: int) -> dict:
    params = params | {"format": "json", "formatversion": "2"}
    url = "https://en.wikipedia.org/w/api.php?" + urlencode(params)
    request = Request(url, headers={"User-Agent": WIKIMEDIA_USER_AGENT, "Accept": "application/json"})
    with urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def cross_check_year(record: dict, timeout: int = 25) -> tuple[str, bool]:
    """Look up the event on Wikipedia and report whether the year appears there."""
    phrase = search_phrase(record)
    if not phrase:
        return "", False
    try:
        search = _wiki_api(
            {"action": "query", "list": "search", "srsearch": phrase, "srlimit": "3"},
            timeout,
        )
        results = search.get("query", {}).get("search", [])
        if not results:
            return "", False
        title = results[0]["title"]
        extract = _wiki_api(
            {"action": "query", "prop": "extracts", "explaintext": "1", "redirects": "1", "titles": title},
            timeout,
        )
        pages = extract.get("query", {}).get("pages", [])
        text = pages[0].get("extract", "") if pages else ""
    except (HTTPError, URLError, TimeoutError, ValueError, KeyError, json.JSONDecodeError):
        return "", False
    page_url = "https://en.wikipedia.org/wiki/" + unquote(title).replace(" ", "_")
    phrase_terms = event_terms(phrase)
    terms_found = [term for term in phrase_terms if term in text.lower()]
    return page_url, str(record["year"]) in text and bool(terms_found or not phrase_terms)


def _direct_check(record: dict, timeout: int = 25) -> dict:
    """Check one card's cited source and build its report row."""
    source_url = record["source_url"].strip()
    year = str(record["year"]).strip()
    terms = event_terms(record["event_title"])
    row = {
        "id": record["id"],
        "http_status": "",
        "link_status": "",
        "final_url": "",
        "content_type": "",
        "year_found": "",
        "event_terms_found": "",
        "event_terms_total": len(terms),
        "verdict": "",
        "cross_check_url": "",
        "cross_check_year": "",
        "page_title": "",
        "year_context": "",
        "notes": "",
    }
    try:
        status, final_url, content_type, body = fetch(source_url, timeout)
    except HTTPError as error:
        verdict = "blocked" if error.code in {401, 403, 406, 429, 500, 502, 503, 504} else "unreachable"
        row |= {"http_status": error.code, "link_status": verdict,
                "final_url": error.geturl() or source_url,
                "verdict": verdict, "notes": f"HTTP {error.code} {error.reason}"}
        return row
    except TimeoutError as error:
        row |= {"http_status": 0, "link_status": "blocked", "final_url": source_url,
                "verdict": "blocked", "notes": f"Timeout: {error}"}
        return row
    except (URLError, OSError) as error:
        timed_out = isinstance(getattr(error, "reason", None), TimeoutError) or "timed out" in str(error).lower()
        row |= {
            "http_status": 0,
            "link_status": "blocked" if timed_out else "broken",
            "final_url": source_url,
            "verdict": "blocked" if timed_out else "unreachable",
            "notes": f"{'Timeout' if timed_out else type(error).__name__}: {error}",
        }
        return row

    title_match = TITLE.search(body)
    page_title = re.sub(r"\s+", " ", html.unescape(title_match.group(1))).strip() if title_match else ""
    row |= {"http_status": status, "final_url": final_url, "content_type": content_type,
            "page_title": page_title[:200]}
    if final_url.rstrip("/") != source_url.rstrip("/"):
        row["notes"] = f"redirects to {final_url}"

    row["link_status"] = (
        "reachable" if status < 400 else "blocked" if status in {401, 403, 406, 429, 500, 502, 503, 504} else "broken"
    )
    if status >= 400:
        row["verdict"] = "blocked" if status in {401, 403, 406, 429, 500, 502, 503, 504} else "unreachable"
        return row
    if content_type not in {"text/html", "application/xhtml+xml"}:
        row["verdict"] = "non_html"
        return row

    text = page_text(body)
    year_match = re.search(rf"\b{year}\b", text)
    row["year_found"] = bool(year_match)
    found_terms = [term for term in terms if term in text.lower()]
    row["event_terms_found"] = len(found_terms)

    if year_match:
        start = max(0, year_match.start() - 180)
        row["year_context"] = text[start:year_match.end() + 180][:400]

    if not year_match:
        row["verdict"] = "no_year"
    elif terms and not found_terms:
        row["verdict"] = "weak_terms"
    else:
        row["verdict"] = "ok"
    return row


def check_record(record: dict, timeout: int = 25) -> dict:
    """Check the cited source, then cross-check the year when that is inconclusive."""
    row = _direct_check(record, timeout)
    if row["verdict"] != "ok":
        page_url, year_found = cross_check_year(record, timeout)
        row["cross_check_url"] = page_url
        row["cross_check_year"] = year_found
        if year_found:
            row["verdict"] = "cross_checked"
    return row


def load_records(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def write_report(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=REPORT_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)



def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit news deck sources and reveal links.")
    parser.add_argument("--events", type=Path, default=EVENTS_PATH)
    parser.add_argument("--output", type=Path, default=REPORT_PATH)
    parser.add_argument("--delay", type=float, default=0.25, help="seconds between requests")
    parser.add_argument("--limit", type=int, help="check only the first N records")
    parser.add_argument("--id", action="append", dest="ids", help="check only these card ids")
    parser.add_argument("--merge", action="store_true", help="merge checked rows into an existing report")
    args = parser.parse_args(argv)

    records = load_records(args.events)
    if args.ids:
        wanted = set(args.ids)
        records = [record for record in records if record["id"] in wanted]
    if args.limit:
        records = records[: args.limit]

    rows = []
    for index, record in enumerate(records):
        if index and args.delay:
            time.sleep(args.delay)
        row = check_record(record)
        rows.append(row)
        if row["verdict"] != "ok":
            print(f"{record['id']} [{row['verdict']}] {record['source_url']}")
            if row["notes"]:
                print(f"    {row['notes']}")
            if row["year_context"]:
                print(f"    year context: {row['year_context'][:220]}")

    if args.merge and args.output.exists():
        merged = {row["id"]: row for row in load_records(args.output)}
        for row in rows:
            merged[row["id"]] = row
        rows = [merged[key] for key in sorted(merged)]
    write_report(rows, args.output)
    summary: dict[str, int] = {}
    links: dict[str, int] = {}
    for row in rows:
        summary[row["verdict"]] = summary.get(row["verdict"], 0) + 1
        links[row["link_status"]] = links.get(row["link_status"], 0) + 1
    print(f"Checked {len(rows)} cards: " + ", ".join(f"{key} {value}" for key, value in sorted(summary.items())))
    print("Links: " + ", ".join(f"{key} {value}" for key, value in sorted(links.items())))
    broken = [f"{row['id']} ({row['http_status']})" for row in rows if row["link_status"] == "broken"]
    if broken:
        print("Broken source links: " + ", ".join(broken))
    print(f"Report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
