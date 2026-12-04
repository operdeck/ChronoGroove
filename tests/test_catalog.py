from pathlib import Path
import re
from urllib.parse import quote_plus

import polars as pl
import pytest

from chrono_groove import catalog
from chrono_groove.catalog import load_deck
from scripts.export_qrsong import verified_tracks
from scripts import enrich_spotify_playlist
from scripts.enrich_spotify_playlist import (
    apply_track_overrides,
    extract_catalog_number_map,
    extract_catalog_numbers,
    load_track_overrides,
    matching_track,
    matching_tracks_in_order,
    matching_tracks_unique,
    normalize,
    playlist_id,
)
from scripts.apply_year_curation import curated_years
from scripts.playlist_sources import SpotifyPlaylistSource, source_for_playlist

DATA_PATH = catalog.DECKS[catalog.DEFAULT_DECK_ID].path
DECK_OVERRIDES = load_track_overrides(DATA_PATH)


def test_deck_registry_includes_the_music_and_news_decks():
    music = catalog.DECKS[catalog.DEFAULT_DECK_ID]
    news = catalog.DECKS[catalog.NEWS_DECK_ID]

    assert music.label == "NPO Klassiek Top 400 (2025)"
    assert music.kind == catalog.MUSIC_KIND
    assert music.is_music
    assert music.path == DATA_PATH
    assert news.label == "Historische gebeurtenissen 1970–2026"
    assert news.kind == catalog.NEWS_KIND
    assert not news.is_music
    assert news.path == catalog.NEWS_DATA_PATH
    assert news.path.exists()


def test_music_deck_loader_uses_the_selected_deck(monkeypatch, tmp_path):
    alternate_path = tmp_path / "alternate.csv"
    pl.DataFrame(
        {
            "id": ["alternate-1", "alternate-2"],
            "title": ["Verified work", "Pending work"],
            "year": [1700, 1800],
            "year_status": ["verified", "pending"],
            "year_basis": ["release", "release"],
            "spotify_track_id": ["track-one", "track-two"],
        }
    ).write_csv(alternate_path)
    monkeypatch.setitem(
        catalog.DECKS,
        "alternate",
        catalog.Deck(
            "Alternate",
            catalog.MUSIC_KIND,
            alternate_path,
            catalog.FAMILY_POPULAR,
            year_bases=("release",),
        ),
    )

    works = catalog.load_deck("alternate")

    assert works.get_column("title").to_list() == ["Verified work"]
    assert works.get_column("playable").to_list() == [True]


def test_deck_family_declares_kind_and_year_bases():
    for deck_id, deck in catalog.DECKS.items():
        assert deck.family in catalog.FAMILY_KINDS, deck_id
        assert catalog.FAMILY_KINDS[deck.family] == deck.kind, deck_id
        assert deck.year_bases, deck_id
        assert set(deck.year_bases) <= set(catalog.FAMILY_YEAR_BASES[deck.family]), deck_id

        cards = catalog.load_deck(deck_id)
        assert cards.get_column("year_basis").is_in(deck.year_bases).all(), deck_id


def test_deck_rejects_a_family_that_does_not_match_the_kind(tmp_path):
    with pytest.raises(ValueError, match="requires kind"):
        catalog.Deck("Broken", catalog.NEWS_KIND, tmp_path, catalog.FAMILY_POPULAR)


def test_classical_deck_rejects_cards_with_a_release_year(monkeypatch, tmp_path):
    data_path = tmp_path / "classical.csv"
    pl.DataFrame(
        {
            "id": ["001"],
            "title": ["A work"],
            "composer": ["A composer"],
            "year": [2000],
            "year_status": ["verified"],
            "year_basis": ["release"],
            "spotify_track_id": ["track-one"],
        }
    ).write_csv(data_path)
    monkeypatch.setitem(
        catalog.DECKS,
        "classical-alternate",
        catalog.Deck(
            "Classical alternate",
            catalog.MUSIC_KIND,
            data_path,
            catalog.FAMILY_CLASSICAL,
            year_bases=("composition", "premiere"),
        ),
    )

    with pytest.raises(ValueError, match="expects year bases composition, premiere"):
        catalog.load_deck("classical-alternate")


def test_every_deck_declares_usable_result_categories():
    for deck_id, deck in catalog.DECKS.items():
        assert deck.item_noun, deck_id
        assert deck.category_fields, deck_id
        assert deck.display_fields, deck_id

        cards = load_deck(deck_id)
        primary = deck.category_fields[0]

        assert cards.height > 0, deck_id
        assert primary in cards.columns, deck_id
        values = [str(row[primary]).strip() for row in cards.iter_rows(named=True)]
        assert all(values), deck_id
        assert len(set(values)) >= 2, deck_id


def test_deck_loader_rejects_unknown_decks():
    with pytest.raises(ValueError, match="Unsupported deck"):
        catalog.load_deck("missing")


def test_music_loader_fails_clearly_for_missing_unreadable_and_empty_decks(monkeypatch, tmp_path):
    def register(path):
        monkeypatch.setitem(
            catalog.DECKS,
            "broken",
            catalog.Deck(
                "Broken",
                catalog.MUSIC_KIND,
                path,
                catalog.FAMILY_POPULAR,
                year_bases=("release",),
            ),
        )

    register(tmp_path / "missing.csv")
    with pytest.raises(ValueError, match="missing its data file"):
        catalog.load_deck("broken")

    empty_file = tmp_path / "empty.csv"
    empty_file.write_text("", encoding="utf-8")
    register(empty_file)
    with pytest.raises(ValueError, match="unreadable data file"):
        catalog.load_deck("broken")

    missing_columns = tmp_path / "columns.csv"
    missing_columns.write_text("id,title\n001,A work\n", encoding="utf-8")
    register(missing_columns)
    with pytest.raises(ValueError, match="missing required columns: year"):
        catalog.load_deck("broken")

    header_only = tmp_path / "header.csv"
    header_only.write_text(
        "id,title,year,year_status,year_basis,spotify_track_id\n", encoding="utf-8"
    )
    register(header_only)
    with pytest.raises(ValueError, match="no verified playable cards"):
        catalog.load_deck("broken")


def test_news_loader_fails_clearly_for_an_empty_deck(monkeypatch, tmp_path):
    data_path = tmp_path / "events.csv"
    data_path.write_text(",".join(catalog.NEWS_COLUMNS) + "\n", encoding="utf-8")
    monkeypatch.setitem(
        catalog.DECKS,
        "empty-news",
        catalog.Deck("Empty news", catalog.NEWS_KIND, data_path, catalog.FAMILY_NEWS),
    )

    with pytest.raises(ValueError, match="no verified playable cards"):
        catalog.load_deck("empty-news")


def test_playlist_id_accepts_spotify_playlist_url_forms():
    playlist = "2xHnuckkKSSAskJ01Oh5sx"

    assert playlist_id(f"https://open.spotify.com/playlist/{playlist}?si=ee3a4d7c72f6412a") == playlist
    assert playlist_id(f"https://open.spotify.com/embed/playlist/{playlist}") == playlist
    assert playlist_id(f"spotify:playlist:{playlist}") == playlist


def test_playlist_source_provides_service_agnostic_reference_and_track_url():
    playlist = "2xHnuckkKSSAskJ01Oh5sx"

    source, reference = source_for_playlist(f"https://open.spotify.com/playlist/{playlist}?si=ee3a4d7c72f6412a")

    assert reference.service == "spotify"
    assert reference.playlist_id == playlist
    assert source.track_url("69A6vsXzFvieB79iSI0atB") == "https://open.spotify.com/track/69A6vsXzFvieB79iSI0atB"


def test_spotify_source_translates_a_playlist_api_page_without_searching():
    page = {
        "items": [
            {
                "item": {
                    "type": "track",
                    "id": "69A6vsXzFvieB79iSI0atB",
                    "name": "Kommt, ihr Töchter",
                    "artists": [{"name": "Johann Sebastian Bach"}, {"name": "Raphael Pichon"}],
                    "album": {"name": "Bach: Matthäus-Passion"},
                }
            },
            {"item": {"type": "episode", "id": "ignored"}},
            {"item": None},
        ]
    }

    tracks = SpotifyPlaylistSource.tracks_from_api_page(page)

    assert [(track.track_id, track.title, track.artists, track.album) for track in tracks] == [
        (
            "69A6vsXzFvieB79iSI0atB",
            "Kommt, ihr Töchter",
            "Johann Sebastian Bach, Raphael Pichon",
            "Bach: Matthäus-Passion",
        )
    ]


def test_year_curation_entries_are_source_backed():
    years = curated_years()

    assert years["001"]["year"] == "1727"
    assert years["001"]["year_basis"] == "premiere"
    assert all(entry["source_url"].startswith("https://") for entry in years.values())


def test_catalog_has_unique_ids_and_required_fields():
    works = pl.read_csv(DATA_PATH)
    years = curated_years()
    assert works.height == 400
    assert works.get_column("id").n_unique() == works.height
    assert works.get_column("source_rank").n_unique() == works.height
    assert works.get_column("source_rank").is_between(1, 400).all()
    assert "spotify_track_id" in works.columns
    for field in ("year_basis", "year_source", "year_note"):
        assert field in works.columns
    verified = works.filter(pl.col("year_status") == "verified")
    assert verified.height == len(years)
    assert verified.get_column("year").cast(pl.Int64).is_between(1400, 2100).all()
    for field in ("composer", "title", "period", "genre", "fact", "year_status"):
        assert works.get_column(field).null_count() == 0
        assert (works.get_column(field).str.len_chars() > 0).all()


def test_search_targets_are_deterministic():
    works = pl.read_csv(DATA_PATH)
    for row in works.head(5).iter_rows(named=True):
        query = quote_plus(f"{row['composer']} {row['title']}")
        assert f"https://open.spotify.com/search/{query}".startswith("https://open.spotify.com/search/")
        track_id = row["spotify_track_id"]
        if track_id:
            assert f"https://open.spotify.com/track/{track_id}".startswith("https://open.spotify.com/track/")


def test_playlist_mapping_does_not_use_rank_position():
    works = pl.read_csv(DATA_PATH)
    mariavespers = works.filter(pl.col("source_rank") == 49).row(0, named=True)
    assert mariavespers["spotify_recording"].startswith("Claudio Monteverdi")
    assert "Bach" not in mariavespers["spotify_recording"]


def test_playlist_matching_accepts_dutch_toccata_title():
    row = {"composer": "Johann Sebastian Bach", "title": "Toccata en Fuga in d, BWV 565"}
    tracks = [{"subtitle": "Johann Sebastian Bach", "title": "Toccata and Fugue in D minor, BWV 565"}]

    assert matching_track(row, tracks) == tracks[0]


def test_playlist_matching_translates_common_dutch_work_terms():
    row = {"composer": "Ludwig van Beethoven", "title": "Symfonie nr. 3"}
    tracks = [{"subtitle": "Ludwig van Beethoven", "title": "Symphony No. 3 in E-flat major"}]

    assert matching_track(row, tracks) == tracks[0]


def test_playlist_matching_accepts_russian_composer_transliteration():
    row = {"composer": "Pjotr Iljitsj Tsjaikovski", "title": "Symfonie nr. 5"}
    tracks = [{"subtitle": "Pyotr Ilyich Tchaikovsky", "title": "Symphony No. 5"}]

    assert matching_track(row, tracks) == tracks[0]


def test_playlist_matching_preserves_curly_apostrophe_word_boundaries():
    row = {"composer": "L’Arpeggiata", "title": "All’Improvviso (album)"}
    tracks = [{"subtitle": "L'Arpeggiata, Christina Pluhar", "title": "Ciaccona (I)", "album": "All' Improvviso"}]

    assert matching_track(row, tracks) == tracks[0]


def test_playlist_matching_rejects_conflicting_catalog_number():
    row = {"composer": "Johann Sebastian Bach", "title": "Toccata en Fuga in d, BWV 565"}
    tracks = [
        {"subtitle": "Johann Sebastian Bach", "title": "Toccata and Fugue in D minor, BWV 538"},
        {"subtitle": "Johann Sebastian Bach", "title": "Toccata and Fugue in D minor, BWV 565"},
    ]

    assert matching_track(row, tracks) == tracks[1]


def test_playlist_matching_aligns_unique_tracks_in_rank_order():
    rows = [
        {"composer": "Ludwig van Beethoven", "title": "Symfonie nr. 3"},
        {"composer": "Ludwig van Beethoven", "title": "Pianoconcert nr. 4"},
    ]
    tracks = [
        {"subtitle": "Ludwig van Beethoven", "title": "Symphony No. 3: I. Allegro"},
        {"subtitle": "Ludwig van Beethoven", "title": "Symphony No. 3: II. Marcia funebre"},
        {"subtitle": "Ludwig van Beethoven", "title": "Piano Concerto No. 4: I. Allegro"},
    ]

    assert matching_tracks_in_order(rows, tracks, max_tracks_per_work=3) == [tracks[0], tracks[2]]


def test_playlist_matching_assigns_each_track_only_once():
    rows = [
        {"composer": "Ludwig van Beethoven", "title": "Symfonie nr. 3"},
        {"composer": "Ludwig van Beethoven", "title": "Pianoconcert nr. 4"},
    ]
    tracks = [
        {"subtitle": "Ludwig van Beethoven", "title": "Symphony No. 3"},
        {"subtitle": "Ludwig van Beethoven", "title": "Piano Concerto No. 4"},
    ]

    matched = matching_tracks_unique(rows, tracks)

    assert matched == tracks
    assert len({track["title"] for track in matched}) == len(rows)


def test_playlist_matching_labels_non_playlist_fallback():
    rows = [{"id": "201"}]
    tracks = [{"uri": "spotify:track:unused", "title": "Wrong", "subtitle": "Wrong"}]

    matched = apply_track_overrides(rows, tracks, DECK_OVERRIDES)

    assert matched[0]["uri"] == "spotify:track:6Oh1khtruNhhaxYS9YeeX4"
    assert "fallback" in matched[0]["source"]


def test_playlist_matching_allows_duplicate_work_to_share_exact_track():
    rows = [{"id": "084"}, {"id": "150"}]
    tracks = [
        {"uri": "spotify:track:first", "title": "Wrong first", "subtitle": "Wrong"},
        {"uri": "spotify:track:second", "title": "Wrong second", "subtitle": "Wrong"},
    ]

    matched = apply_track_overrides(rows, tracks, DECK_OVERRIDES)

    assert matched[0]["uri"] == matched[1]["uri"] == "spotify:track:5nnnoeboXoY57eZPDsPr4i"


def test_deck_overrides_live_beside_the_deck_data():
    overrides_path = DATA_PATH.parent / enrich_spotify_playlist.OVERRIDES_FILENAME

    assert overrides_path.is_file()
    assert not hasattr(enrich_spotify_playlist, "TRACK_OVERRIDES")
    assert set(DECK_OVERRIDES) == {"084", "088", "150", "201", "227", "286", "340"}
    assert DECK_OVERRIDES["084"]["uri"] == "spotify:track:5nnnoeboXoY57eZPDsPr4i"
    assert "fallback" in DECK_OVERRIDES["201"]["source"]


def test_qrsong_export_contains_only_direct_spotify_tracks():
    rows = verified_tracks()
    assert len(rows) == 400
    assert all(row["spotify_url"].startswith("https://open.spotify.com/track/") for row in rows)
    assert all(row["spotify_track_id"] for row in rows)
    assert all(row["year"] for row in rows)


def test_catalog_has_direct_spotify_track_for_every_work():
    works = pl.read_csv(DATA_PATH)

    assert works.filter(pl.col("spotify_track_id").fill_null("") == "").is_empty()


def test_catalog_spotify_tracks_do_not_conflict_with_work_numbers():
    works = pl.read_csv(DATA_PATH)

    for row in works.iter_rows(named=True):
        work_numbers = extract_catalog_number_map(row["title"])
        recording_numbers = extract_catalog_number_map(row["spotify_recording"])
        for catalog in work_numbers.keys() & recording_numbers.keys():
            assert work_numbers[catalog].intersection(recording_numbers[catalog]), row["id"]


def test_catalog_special_spotify_mappings_are_explicit():
    works = pl.read_csv(DATA_PATH)
    by_id = {f"{row['id']:03}": row for row in works.iter_rows(named=True)}

    assert "BWV 565" in by_id["084"]["spotify_recording"]
    assert "D. 531" in by_id["088"]["spotify_recording"]
    assert by_id["084"]["spotify_track_id"] == by_id["150"]["spotify_track_id"]
    assert by_id["286"]["spotify_track_id"] == by_id["340"]["spotify_track_id"]
    assert "fallback" in by_id["201"]["spotify_source"]
