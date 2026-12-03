"""Focused tests for the news deck schema, import pipeline, and catalog."""

import re

import polars as pl
import pytest

from chrono_groove import catalog
from chrono_groove.news import (
    NEWS_COLUMNS,
    PLAYABLE_STATUS,
    decade_label,
    read_news_records,
    spread_summary,
    validate_news_record,
    validate_news_records,
    write_news_records,
)
from scripts.import_news_candidates import parse_issue_body
from scripts.news_classification import classify_category, classify_region, source_kind_for
from scripts.publish_news_deck import publishable_records


NEWS_DATA_PATH = catalog.NEWS_DATA_PATH


def news_record(**overrides) -> dict:
    record = {
        "id": "historie-999",
        "year": 1980,
        "date_basis": "Gebeurtenis op 1 januari 1980",
        "event_title": "Een gebeurtenis",
        "question": "Wanneer gebeurde dit?",
        "background": "Korte achtergrond.",
        "region": "Nederland",
        "category": "Politiek en bestuur",
        "source_url": "https://example.org/bron",
        "source_title": "Voorbeeldbron",
        "source_kind": "Organisatie",
        "source_claim": "Onderbouwt de gebeurtenis.",
        "review_status": "verified",
        "review_notes": "",
        "provenance": "github:operdeck/ChronoGroove#13",
    }
    record.update(overrides)
    return record


def test_published_news_deck_has_the_typed_schema_and_unique_ids():
    frame = pl.read_csv(NEWS_DATA_PATH)

    assert frame.columns == NEWS_COLUMNS
    assert frame.height == 202
    assert frame.get_column("id").n_unique() == frame.height
    assert frame.get_column("year").is_between(1970, 2026).all()
    assert frame.get_column("review_status").unique().to_list() == [PLAYABLE_STATUS]


def test_published_news_cards_carry_questions_answers_and_sources():
    records = read_news_records(NEWS_DATA_PATH)

    for record in records:
        assert record["question"].strip().endswith("?")
        assert record["event_title"].strip()
        assert record["background"].strip()
        assert record["date_basis"].strip()
        assert record["source_url"].startswith("https://")
        assert record["source_title"].strip()
        assert record["provenance"].startswith("github:operdeck/ChronoGroove#")
        assert re.search(r"\b(19|20)\d{2}\b", record["question"]) is None, record["id"]


def test_news_deck_loader_keeps_only_verified_playable_cards(monkeypatch, tmp_path):
    data_path = tmp_path / "events.csv"
    write_news_records(
        [
            news_record(id="good", year=1984),
            news_record(id="candidate", review_status="candidate"),
            news_record(id="held", review_status="hold"),
            news_record(id="bad-year", year=1950),
        ],
        data_path,
    )
    monkeypatch.setitem(
        catalog.DECKS,
        "news-alternate",
        catalog.Deck("Alternate news", catalog.NEWS_KIND, data_path),
    )

    events = catalog.load_deck("news-alternate")

    assert events.get_column("id").to_list() == ["good"]
    assert events.get_column("kind").to_list() == ["news"]
    assert events.get_column("playable").to_list() == [True]
    assert events.get_column("decade").to_list() == ["1980–1989"]
    assert "spotify_track_id" not in events.columns


def test_news_record_validation_reports_missing_fields_and_bad_values():
    assert validate_news_record(news_record()) == []

    problems = validate_news_record(
        news_record(question="", date_basis="", year=1800, source_url="http://insecure.example")
    )

    assert "missing question" in problems
    assert "missing date_basis" in problems
    assert "missing source_url" not in problems
    assert "source_url must be an https link" in problems
    assert any("outside 1970-2026" in problem for problem in problems)
    assert "unknown review status 'pending'" in validate_news_record(news_record(review_status="pending"))


def test_news_record_validation_reports_duplicate_and_missing_ids():
    problems = validate_news_records([news_record(), news_record(), news_record(id="")])

    assert "duplicate id" in problems["historie-999"]
    assert "missing id" in problems["row-3"]


def test_publishing_requires_verification_unless_explicitly_accepted():
    records = [
        news_record(id="verified"),
        news_record(id="candidate", review_status="candidate"),
        news_record(id="held", review_status="hold"),
    ]

    assert [record["id"] for record in publishable_records(records)] == ["verified"]

    accepted = publishable_records(records, accept_unreviewed=True)

    assert [record["id"] for record in accepted] == ["verified", "candidate"]
    assert all(record["review_status"] == PLAYABLE_STATUS for record in accepted)
    assert "reviewpoort" in accepted[1]["review_notes"]

    with pytest.raises(ValueError, match="failed validation"):
        publishable_records([news_record(source_url="")])


def test_issue_import_parses_numbered_and_table_candidates():
    numbered = (
        "1. **Vraagzijde:** Wanneer vond de eerste Earth Day plaats?\n"
        "   **Bij omdraaien:** **1970 — Eerste Earth Day.** De eerste Earth Day vond plaats op 22 april 1970.\n"
        "   **Bron:** [EarthDay.org — History of Earth Day](https://www.earthday.org/history/)\n"
    )
    table = (
        "| # | Vraagzijde | Bij omdraaien: jaar, titel en achtergrond | Bron-startpunt |\n"
        "|---:|---|---|---|\n"
        "| 51 | Wanneer schoot de Nationale Garde? | **1970 — Kent State-schietpartij.** Vier studenten kwamen om. "
        "| [Wikipedia](https://en.wikipedia.org/wiki/Kent_State_shootings) |\n"
    )

    records = parse_issue_body(numbered, 13) + parse_issue_body(table, 14)

    assert [record["id"] for record in records] == ["historie-001", "historie-051"]

    earth_day = records[0]
    assert earth_day["year"] == 1970
    assert earth_day["event_title"] == "Eerste Earth Day"
    assert earth_day["date_basis"] == "Gebeurtenis op 22 april 1970"
    assert earth_day["category"] == "Milieu en klimaat"
    assert earth_day["review_status"] == "candidate"
    assert earth_day["provenance"] == "github:operdeck/ChronoGroove#13"

    kent_state = records[1]
    assert kent_state["event_title"] == "Kent State-schietpartij"
    assert kent_state["region"] == "Verenigde Staten"
    assert kent_state["category"] == "Conflict en geweld"
    assert kent_state["source_kind"] == "Encyclopedie"
    assert "issue #14" in kent_state["review_notes"]


def test_classification_and_source_kind_helpers():
    assert classify_region("Vuurwerkramp in Enschede") == "Nederland"
    assert classify_region("Aardbeving in Haïti") == "Latijns-Amerika"
    assert classify_region("Onbekende gebeurtenis") == "Internationaal"
    assert classify_category("Vuurwerkramp") == "Ramp en ongeval"
    assert classify_category("Onbekende gebeurtenis") == "Maatschappij"
    assert source_kind_for("https://en.wikipedia.org/wiki/Apollo_13") == "Encyclopedie"
    assert source_kind_for("https://www.cdc.gov/mmwr/example") == "Institutionele bron"
    assert source_kind_for("https://www.earthday.org/history/") == "Organisatie"
    assert source_kind_for("https://openai.com/index/chatgpt/") == "Overige bron"


def test_decades_and_spread_summary_cover_every_published_card():
    assert decade_label(1970) == "1970–1979"
    assert decade_label(2026) == "2020–2029"

    records = read_news_records(NEWS_DATA_PATH)
    summary = spread_summary(records)

    assert sum(summary["decade"].values()) == len(records) == 202
    assert {"Nederland", "Internationaal"} <= set(summary["region"])
    assert {"Ramp en ongeval", "Politiek en bestuur"} <= set(summary["category"])


def test_news_catalog_filters_by_decade_region_category_and_search():
    events = catalog.load_deck(catalog.NEWS_DECK_ID)

    by_decade = catalog.filter_news_catalog(events, decades=["1980–1989"], sort_order="Title")
    assert by_decade.height > 0
    assert set(by_decade.get_column("decade").unique()) == {"1980–1989"}
    assert by_decade.get_column("event_title").to_list() == sorted(
        by_decade.get_column("event_title").to_list()
    )

    by_region = catalog.filter_news_catalog(events, regions=["Nederland"])
    assert set(by_region.get_column("region").unique()) == {"Nederland"}

    by_category = catalog.filter_news_catalog(events, categories=["Ramp en ongeval"])
    assert set(by_category.get_column("category").unique()) == {"Ramp en ongeval"}

    searched = catalog.filter_news_catalog(events, search="enschede")
    assert searched.height >= 1
    assert all(
        "enschede" in row["event_title"].lower() or "enschede" in row["background"].lower()
        for row in searched.iter_rows(named=True)
    )

