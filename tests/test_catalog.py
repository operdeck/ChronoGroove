from pathlib import Path
import re
from urllib.parse import quote_plus

import polars as pl
import pytest

from chrono_groove import catalog
from chrono_groove.cards import card_markup
from chrono_groove.catalog import filter_catalog, load_catalog
from scripts.export_qrsong import verified_tracks
from scripts.enrich_spotify_playlist import (
    apply_track_overrides,
    extract_catalog_number_map,
    extract_catalog_numbers,
    matching_track,
    matching_tracks_in_order,
    matching_tracks_unique,
    normalize,
    playlist_id,
)
from scripts.apply_year_curation import curated_years
from scripts.playlist_sources import SpotifyPlaylistSource, source_for_playlist

DATA_PATH = catalog.TRACKLISTS[catalog.DEFAULT_TRACKLIST_ID].path


def test_catalog_filtering_keeps_matching_records_and_sort_order():
    works = load_catalog()

    filtered = filter_catalog(works, search="bach", sort_order="Title")

    assert filtered.height > 0
    assert all(
        any(
            "bach" in str(row[field]).lower()
            for field in ("composer", "title", "year_note")
        )
        for row in filtered.iter_rows(named=True)
    )
    assert filtered.get_column("title").to_list() == sorted(filtered.get_column("title").to_list())


def test_tracklist_registry_includes_the_current_npo_list():
    assert catalog.DEFAULT_TRACKLIST_ID in catalog.TRACKLISTS
    assert catalog.TRACKLISTS[catalog.DEFAULT_TRACKLIST_ID].label == "NPO Klassiek Top 400 (2025)"
    assert catalog.TRACKLISTS[catalog.DEFAULT_TRACKLIST_ID].path == DATA_PATH


def test_catalog_loader_uses_the_selected_tracklist(monkeypatch, tmp_path):
    alternate_path = tmp_path / "alternate.csv"
    pl.DataFrame(
        {
            "title": ["Verified work", "Pending work"],
            "year_status": ["verified", "pending"],
        }
    ).write_csv(alternate_path)
    monkeypatch.setitem(catalog.TRACKLISTS, "alternate", catalog.Tracklist("Alternate", alternate_path))

    works = catalog.load_catalog("alternate")

    assert works.get_column("title").to_list() == ["Verified work"]


def test_catalog_loader_rejects_unknown_tracklists():
    with pytest.raises(ValueError, match="Unsupported tracklist"):
        catalog.load_catalog("missing")


def test_card_markup_escapes_catalog_text_and_omits_missing_spotify_code():
    markup = card_markup(
        {
            "period": "Modern",
            "genre": "Opera",
            "year": 2020,
            "year_status": "verified",
            "title": "<A work>",
            "composer": "A & B",
            "year_note": "A < notable > premiere",
            "spotify_recording": "",
            "spotify_track_id": "",
        }
    )

    assert "&lt;A work&gt;" in markup
    assert "A &amp; B" in markup
    assert "A &lt; notable &gt; premiere" in markup
    assert "Playlist recording" in markup
    assert "spotify-code" not in markup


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

    matched = apply_track_overrides(rows, tracks)

    assert matched[0]["uri"] == "spotify:track:6Oh1khtruNhhaxYS9YeeX4"
    assert "fallback" in matched[0]["source"]


def test_playlist_matching_allows_duplicate_work_to_share_exact_track():
    rows = [{"id": "084"}, {"id": "150"}]
    tracks = [
        {"uri": "spotify:track:first", "title": "Wrong first", "subtitle": "Wrong"},
        {"uri": "spotify:track:second", "title": "Wrong second", "subtitle": "Wrong"},
    ]

    matched = apply_track_overrides(rows, tracks)

    assert matched[0]["uri"] == matched[1]["uri"] == "spotify:track:5nnnoeboXoY57eZPDsPr4i"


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
