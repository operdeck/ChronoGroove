# News deck: "Historische gebeurtenissen 1970–2026"

The news deck is one selectable source alongside the Spotify playlists. Its cards are Dutch; the application interface stays English.

- Candidate issues [#13](https://github.com/operdeck/ChronoGroove/issues/13) (items 1–50) and [#14](https://github.com/operdeck/ChronoGroove/issues/14) (items 51–202) form **one source**: the 202-item collection published under this deck.
- Each row keeps its issue number in `provenance`, so curation can trace every card back to its review issue.
- `data/historie_1970_2026/candidates.csv` is the staging dataset and `data/historie_1970_2026/events.csv` is the published, playable dataset.
- The app loads only the published file, never the network. It needs no credentials, news feed, model call, or scraping at runtime.

## Gameplay contract

- A card's front is the `question`; it contains no year and no answer title.
- Revealing shows `year`, `event_title`, `background`, the source reference, and the year basis.
- Placement uses only `year`; equal years may be placed before or after each other.
- No card carries Spotify fields, audio, or a pre-reveal QR. Revealed cards flip to a QR code for their primary source.
- One review gate per deck: only `verified` records become playable cards. `candidate`, `needs_review`, and `hold` records never reach a game.

## Card artwork

News cards may carry one optional illustration of the event from `data/historie_1970_2026/artwork.csv`, keyed by card id. It appears on the revealed face only: the question face and the source-QR flip stay unchanged. Because news cards carry less text than music cards and no Spotify Code, the image is drawn as a **full-width banner across the top of the revealed card** (2:1, up to 130px tall) rather than the small corner thumbnail that music cards use. The sidecar fields, asset location, and "missing file is a data error" rule are shared with the music decks; see [music decks](music-decks.md#card-artwork).

This deck is illustrated as far as free licences allow: 148 of the 202 events carry an image. Each one is the lead image of the Wikipedia article the card already cites, or of the best match for its title, taken only when the file sits on Wikimedia Commons with a public-domain, CC0, CC BY, or CC BY-SA licence; files with fair-use or GFDL-only terms, and solid-colour or logo-only files, are rejected. The remaining 54 events stay text-only because their subject has no freely licensed image on Commons (most twentieth-century press photography is non-free). Re-running the curation for those needs a hand-picked replacement, not another automatic pass.

Every entry records its Commons file page in `source_url` and its licence and author in `credit`, and the artwork is cropped to a 240×240 square before it is committed.

The deck declares `item_noun="events"`, `category_fields=("category", "region")`, and `display_fields=("region", "category")`. The results page shows region and category for each missed event, and practice advice uses the most common missed category, falling back to region.

## Record schema

Defined once in `chrono_groove/news.py` (`NEWS_COLUMNS`):

| Column | Meaning |
| --- | --- |
| `id` | Stable card identifier, e.g. `historie-001`. |
| `year` | Gameplay year, an integer from 1970 to 2026. |
| `date_basis` | Which calendar moment anchors the year, e.g. a signing or event date. |
| `event_title` | Answer title, hidden until reveal. |
| `question` | Dutch question shown before reveal. |
| `background` | Short Dutch context shown after reveal. |
| `region` | Proposed region for spread checks. |
| `category` | Proposed category for spread checks. |
| `source_url` | https link to the cited source. |
| `source_title` | Human-readable source name. |
| `source_kind` | Source type, e.g. encyclopaedia or institutional source. |
| `source_claim` | Which claim the source is expected to support. |
| `review_status` | `candidate`, `needs_review`, `verified`, or `hold`. |
| `review_notes` | Review trail and remarks. |
| `provenance` | Where the row came from, e.g. `github:operdeck/ChronoGroove#13`. |

## Workflow

```bash
# Stage candidates from the review issues through the GitHub CLI
uv run python scripts/import_news_candidates.py

# Validate the staging rows and publish the playable deck
uv run python scripts/publish_news_deck.py --accept-unreviewed
```

`import_news_candidates.py` parses both issue formats (numbered blocks and markdown tables) and proposes `region`, `category`, `source_kind`, and `date_basis` from the imported text. Those proposals are deliberately stored as editable columns: an editor can correct them in `candidates.csv` before publishing. Editorial and badge review remain human decisions.

`publish_news_deck.py` refuses to write when a row has a missing required field, a year outside 1970–2026, an unknown review status, a non-https source, or a duplicate or missing identifier. It also prints a per-decade, per-region, and per-category coverage report so spread can be judged instead of assumed.

Records with `hold` or `needs_review` are always dropped. Records that are still `candidate` are dropped unless `--accept-unreviewed` is passed, which marks them `verified` and appends a review note that names the open gate.

## Review gate

The published deck currently comes straight from the candidate issues. Issue #12 asks for source checking per card, human approval, and an independent model review by a different model than the one that drafted the batch; that gate is **not closed yet**. The current publication therefore records the deferral explicitly:

- `review_notes` states that no human source check or independent model review has been performed.
- The publish command uses `--accept-unreviewed` until the review closes.
- Once the gate closes, verify the staging rows, re-run `publish_news_deck.py` without the flag, and update this section.

An automated grooming round has already checked all 202 source links and years against the cited pages, cross-checked bot-blocked sources on Wikipedia, and fixed the broken links it found. That evidence is in `source_check.csv` and the fixes in `review_overrides.csv`, but it does not close the gate: a human still needs to read contested sources, and the independent model review has not happened.

Do not present these cards as source-verified until that work is done.

## Source and reveal-link check

`scripts/verify_news_deck.py` audits every published card against its cited source:

```bash
uv run python scripts/verify_news_deck.py
```

For each card it records the HTTP status, whether the link is `reachable`, `blocked`, or `broken`, whether the card's year appears on the page, and how many event-title terms appear there. Bot-protected sources such as Encyclopaedia Britannica return `403` to scripted requests; those are marked `blocked`, not broken, and the year is cross-checked on an English Wikipedia page derived from the source title. The result is written to `data/historie_1970_2026/source_check.csv` with one of these verdicts:

- `ok` — the year and event terms appear on the cited page;
- `cross_checked` — the cited page was blocked or inconclusive, but an independent page supports the year;
- anything else must be fixed before publishing.

The committed report is part of the deck: a test requires every card to have a report row with no `broken` link and an `ok` or `cross_checked` verdict. This is an automated audit, not a substitute for reading the source; the human review gate stays as described above.

## Editorial fixes

Do not hand-edit the generated `events.csv`. Corrections go in `data/historie_1970_2026/review_overrides.csv`, keyed by card id:

```csv
id,source_url,source_title,source_kind
historie-072,https://en.wikipedia.org/wiki/Star_Wars_(film),,
```

Any non-empty column replaces the imported value; empty cells keep it. Unknown ids fail publishing. `scripts/publish_news_deck.py` applies the overrides before validating and writing the published deck, so importer reruns stay repeatable and every correction is reviewable in version control.

## Reveal QR

The QR on a revealed news card encodes exactly the card's `source_url`. Tests assert that the card payload's QR image is generated from that URL, that the QR sits on the reveal side, and that published links are canonical: `https`, no whitespace, no query string or fragment, and balanced parentheses (a markdown parsing bug once truncated links such as `Star_Wars_(film)`).

## Adding cards

1. Add the candidate to the staging dataset (or extend the importer for a new documented source).
2. Fill in a specific `date_basis`, a neutral Dutch `question` without the year, a short `background`, and at least one https source.
3. Validate and publish; fix problems reported by the publish script instead of bypassing them.
4. Re-check the coverage report before claiming balance.
