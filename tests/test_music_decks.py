"""Focused tests for the generic Spotify playlist deck importer."""

import csv

import polars as pl
import pytest

from chrono_groove import catalog
from scripts import export_qrsong as qrsong
from scripts import import_spotify_playlist as importer
from scripts.apply_year_curation import apply_curation, curated_years
from scripts.apply_year_curation import main as apply_year_curation_main
from scripts.export_qrsong import verified_tracks
from scripts.import_works_manifest import DEFAULT_DATA_PATH as CLASSICAL_DATA_PATH
from scripts.import_works_manifest import DEFAULT_MANIFEST as CLASSICAL_MANIFEST
from scripts.import_works_manifest import build_rows as build_manifest_rows
from scripts.import_works_manifest import read_manifest
from scripts.works_manifest import WORKS_COLUMNS, read_works_csv, write_works_csv

PLAYLIST_ID = "3Wu5a8j0WzMtxHGsa8vOKa"

EMBED_HTML = (
    '<html><body><script id="__NEXT_DATA__" type="application/json">'
    '{"props":{"pageProps":{"state":{"data":{"entity":{'
    f'"uri":"spotify:playlist:{PLAYLIST_ID}",'
    '"title":"DEATH METAL TOP 100","subtitle":"True Metal Playlists","trackList":['
    '{"uri":"spotify:track:4pFC6tuWErxbO61oFFq3BQ","title":"Hammer Smashed Face",'
    '"subtitle":"Cannibal Corpse","isPlayable":true},'
    '{"uri":"spotify:track:102nZdxuseVXTw4Drf1L5K","title":"Left Hand Path",'
    '"subtitle":"Entombed","isPlayable":true}'
    "]}}}}}}"
    "</script></body></html>"
)

TRACK_HTML = (
    '<html><head><meta property="og:description" '
    'content="Cannibal Corpse · Tomb of the Mutilated · Song · 1992"/></head></html>'
)

RELEASE_GROUPS = {
    "release-groups": [
        {
            "id": "rg-original",
            "score": 100,
            "title": "Leprosy",
            "first-release-date": "1988-11-16",
            "artist-credit": [{"artist": {"name": "Death"}}],
        },
        {
            "id": "rg-demos",
            "score": 90,
            "title": "Leprosy Demos",
            "first-release-date": "1987-12",
            "artist-credit": [{"artist": {"name": "Death"}}],
        },
        {
            "id": "rg-wrong-artist",
            "score": 100,
            "title": "Leprosy",
            "first-release-date": "1999",
            "artist-credit": [{"artist": {"name": "Another Band"}}],
        },
        {
            "id": "rg-no-date",
            "score": 100,
            "title": "Leprosy",
            "first-release-date": "",
            "artist-credit": [{"artist": {"name": "Death"}}],
        },
    ]
}


def spotify_track(**overrides) -> dict:
    track = {
        "track_id": "track-one",
        "artist": "Death",
        "album": "Leprosy (Deluxe Reissue)",
        "year": 2014,
        "source_url": "https://open.spotify.com/track/track-one",
    }
    track.update(overrides)
    return track


def playlist() -> dict:
    return {
        "playlist_id": PLAYLIST_ID,
        "title": "DEATH METAL TOP 100",
        "subtitle": "True Metal Playlists",
        "tracks": [
            {"position": 1, "track_id": "track-one", "title": "Pull the Plug", "artist": "Death"},
        ],
    }


def release_metadata(**overrides) -> dict:
    metadata = {
        "track_id": "track-one",
        "artist": "Death",
        "album": "Leprosy (Deluxe Reissue)",
        "year": 1988,
        "source_url": "https://musicbrainz.org/release-group/rg-original",
        "release_group": {"title": "Leprosy", "date": "1988-11-16", "year": 1988},
        "year_source": "https://musicbrainz.org/release-group/rg-original",
        "year_note": "First released on Leprosy (1988-11-16).",
        "year_status": "verified",
    }
    metadata.update(overrides)
    return metadata


def test_playlist_url_forms_and_slugs():
    assert importer.playlist_id_from_url(
        f"https://open.spotify.com/playlist/{PLAYLIST_ID}?si=abc&pi=def"
    ) == PLAYLIST_ID
    assert importer.playlist_id_from_url(f"https://open.spotify.com/embed/playlist/{PLAYLIST_ID}") == PLAYLIST_ID
    assert importer.playlist_id_from_url(f"spotify:playlist:{PLAYLIST_ID}") == PLAYLIST_ID
    assert importer.slug_from_label("DEATH METAL TOP 100") == "death_metal_top_100"

    with pytest.raises(ValueError):
        importer.playlist_id_from_url("https://open.spotify.com/album/abc")
    with pytest.raises(ValueError):
        importer.playlist_id_from_url("not a playlist")
    with pytest.raises(ValueError):
        importer.slug_from_label("!!!")


def test_playlist_embed_payload_provides_ordered_tracks():
    parsed = importer.parse_playlist_entity(EMBED_HTML)

    assert parsed["playlist_id"] == PLAYLIST_ID
    assert parsed["title"] == "DEATH METAL TOP 100"
    assert [(track["position"], track["track_id"], track["artist"]) for track in parsed["tracks"]] == [
        (1, "4pFC6tuWErxbO61oFFq3BQ", "Cannibal Corpse"),
        (2, "102nZdxuseVXTw4Drf1L5K", "Entombed"),
    ]


def test_track_page_metadata_and_album_cleanup():
    metadata = importer.parse_track_metadata(TRACK_HTML, "4pFC6tuWErxbO61oFFq3BQ")

    assert metadata["artist"] == "Cannibal Corpse"
    assert metadata["album"] == "Tomb of the Mutilated"
    assert metadata["year"] == 1992
    assert metadata["source_url"] == "https://open.spotify.com/track/4pFC6tuWErxbO61oFFq3BQ"

    assert importer.clean_album_title("Leprosy (Deluxe Reissue)") == "Leprosy"
    assert importer.clean_album_title("Slowly We Rot (Reissue)") == "Slowly We Rot"
    assert importer.clean_album_title("Necrology - Reissue") == "Necrology"
    assert importer.clean_album_title("Tomb of the Mutilated") == "Tomb of the Mutilated"
    assert importer.is_reissue_album("Scream Bloody Gore (Deluxe Reissue)")
    assert not importer.is_reissue_album("Inked in Blood (Deluxe Version)")
    assert not importer.is_reissue_album("Cause of Death")


def test_release_group_selection_prefers_the_original_album():
    match = importer.select_release_group(RELEASE_GROUPS, "Death", "Leprosy")

    assert match is not None
    assert match["title"] == "Leprosy"
    assert match["year"] == 1988
    assert match["url"].endswith("/rg-original")
    assert importer.select_release_group(RELEASE_GROUPS, "Death", "Nonexistent Album") is None
    assert importer.select_release_group({"release-groups": []}, "Death", "Leprosy") is None


def test_resolve_release_year_prefers_musicbrainz_and_flags_unmatched_reissues(monkeypatch):
    monkeypatch.setattr(
        importer,
        "lookup_release_group",
        lambda artist, album, delay: {
            "title": "Leprosy",
            "date": "1988-11-16",
            "year": 1988,
            "score": 100,
            "url": "https://musicbrainz.org/release-group/rg-original",
        },
    )
    resolved = importer.resolve_release_year(spotify_track(), delay=0)

    assert resolved["year"] == 1988
    assert resolved["year_status"] == "verified"
    assert resolved["year_source"].endswith("/rg-original")
    assert "First released on Leprosy" in resolved["year_note"]

    monkeypatch.setattr(importer, "lookup_release_group", lambda artist, album, delay: None)
    unresolved = importer.resolve_release_year(spotify_track(), delay=0)

    assert unresolved["year"] == 2014
    assert unresolved["year_status"] == "pending"
    assert "no independent first-release match" in unresolved["year_note"]

    plain_album = importer.resolve_release_year(spotify_track(album="Leprosy"), delay=0)
    assert plain_album["year_status"] == "verified"
    assert plain_album["year_source"].startswith("https://open.spotify.com/track/")


def test_works_rows_map_release_metadata_to_the_catalog_schema():
    rows = importer.works_rows(
        playlist(),
        {"track-one": release_metadata()},
        genre="Death metal",
        playlist_url="https://open.spotify.com/playlist/x",
    )

    assert rows == [
        {
            "id": "001",
            "source_rank": 1,
            "composer": "Death",
            "year": 1988,
            "year_status": "verified",
            "title": "Pull the Plug",
            "period": "1980s",
            "genre": "Death metal",
            "fact": "Track 1 in DEATH METAL TOP 100.",
            "spotify_track_id": "track-one",
            "spotify_source": f"DEATH METAL TOP 100 ({PLAYLIST_ID}), position 1",
            "spotify_recording": "Leprosy (Deluxe Reissue)",
            "year_basis": "release",
            "year_source": "https://musicbrainz.org/release-group/rg-original",
            "year_note": "First released on Leprosy (1988-11-16).",
        }
    ]


def test_year_curation_targets_another_deck_and_rejects_foreign_bases(tmp_path):
    data_path = tmp_path / "works.csv"
    data_path.write_text(
        "id,year,year_status,year_basis,year_source,year_note\n"
        "001,,,,,\n"
        "002,1999,verified,release,https://example.org/old,Old note\n",
        encoding="utf-8",
    )
    curation_path = tmp_path / "year_curation.csv"
    curation_path.write_text(
        "id,year,year_basis,source_url,source_note\n"
        "001,1720,composition,https://example.org/source,Composed then.\n",
        encoding="utf-8",
    )

    assert apply_curation(data_path, curation_path) == 1

    rows = {row["id"]: row for row in read_works_csv(data_path)}
    assert rows["001"]["year"] == "1720"
    assert rows["001"]["year_status"] == "verified"
    assert rows["001"]["year_basis"] == "composition"
    assert rows["001"]["year_source"] == "https://example.org/source"
    assert rows["002"]["year_status"] == "pending"
    assert rows["002"]["year"] == ""
    assert rows["002"]["year_basis"] == ""

    with pytest.raises(ValueError, match="Invalid year basis"):
        curated_years(curation_path, allowed_bases=("premiere",))


def test_year_curation_cli_accepts_another_deck(tmp_path):
    data_path = tmp_path / "works.csv"
    data_path.write_text(
        "id,year,year_status,year_basis,year_source,year_note\n001,,,,,\n",
        encoding="utf-8",
    )
    curation_path = tmp_path / "year_curation.csv"
    curation_path.write_text(
        "id,year,year_basis,source_url,source_note\n"
        "001,1720,composition,https://example.org/source,Composed then.\n",
        encoding="utf-8",
    )

    exit_code = apply_year_curation_main(
        [
            "--data-path",
            str(data_path),
            "--curation-path",
            str(curation_path),
            "--allowed-bases",
            "composition",
        ]
    )

    assert exit_code == 0
    assert read_works_csv(data_path)[0]["year"] == "1720"


def test_classical_manifest_round_trips_the_curated_catalog():
    manifest = read_manifest(CLASSICAL_MANIFEST)
    previous = read_works_csv(CLASSICAL_DATA_PATH)

    rebuilt = build_manifest_rows(manifest, previous)

    assert len(manifest) == len(previous) == len(rebuilt) == 400
    by_id = {row["id"]: row for row in rebuilt}
    for old in previous:
        new = by_id[old["id"]]
        for field in (
            "composer",
            "title",
            "year",
            "year_status",
            "year_basis",
            "year_source",
            "spotify_track_id",
            "period",
            "genre",
            "fact",
        ):
            assert new[field] == old[field], (old["id"], field)


def test_works_manifest_import_preserves_known_works_and_flags_new_ones(tmp_path):
    manifest = tmp_path / "source_works.csv"
    manifest.write_text(
        "source_rank,composer,title,period,genre,fact\n"
        '84,Johann Sebastian Bach,"Toccata en Fuga in d, BWV 565",Baroque,Keyboard,\n'
        "401,New Composer,New Work,Modern,Chamber,A new work.\n",
        encoding="utf-8",
    )

    rows = build_manifest_rows(read_manifest(manifest), read_works_csv(CLASSICAL_DATA_PATH))

    assert [row["id"] for row in rows] == ["084", "401"]
    assert rows[0]["year_status"] == "verified"
    assert rows[0]["year"]
    assert rows[1]["year_status"] == "pending"
    assert rows[1]["year"] == ""
    assert rows[1]["genre"] == "Chamber"


def test_works_manifest_validation_rejects_bad_rows(tmp_path):
    missing_columns = tmp_path / "missing.csv"
    missing_columns.write_text("source_rank,composer\n1,A\n", encoding="utf-8")
    with pytest.raises(ValueError, match="missing columns"):
        read_manifest(missing_columns)

    duplicate_rank = tmp_path / "duplicate.csv"
    duplicate_rank.write_text(
        "source_rank,composer,title\n1,A,One\n1,B,Two\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Duplicate source_rank"):
        read_manifest(duplicate_rank)

    empty_composer = tmp_path / "empty.csv"
    empty_composer.write_text("source_rank,composer,title\n1,,One\n", encoding="utf-8")
    with pytest.raises(ValueError, match="needs a composer and a title"):
        read_manifest(empty_composer)


def test_bundled_music_manifests_use_the_shared_columns():
    for deck_id in (catalog.DEFAULT_DECK_ID, catalog.DEATH_METAL_DECK_ID):
        header = catalog.DECKS[deck_id].path.read_text(encoding="utf-8").splitlines()[0]
        assert header == ",".join(WORKS_COLUMNS)


def test_both_importers_write_the_shared_music_manifest(tmp_path):
    assert importer.WORKS_COLUMNS is WORKS_COLUMNS
    row = {
        "id": "001",
        "source_rank": 1,
        "composer": "A",
        "year": 2000,
        "year_status": "verified",
        "title": "T",
        "period": "2000s",
        "genre": "G",
        "fact": "F",
        "spotify_track_id": "x",
        "spotify_source": "s",
        "spotify_recording": "r",
        "year_basis": "release",
        "year_source": "https://example.org/source",
        "year_note": "n",
    }
    path = tmp_path / "works.csv"

    write_works_csv([row], path)

    assert path.read_text(encoding="utf-8").splitlines()[0] == ",".join(WORKS_COLUMNS)
    assert read_works_csv(path) == [{column: str(row[column]) for column in WORKS_COLUMNS}]
    assert read_works_csv(tmp_path / "missing.csv") == []


def test_death_metal_deck_exports_qrsong_handoff_rows():
    rows = verified_tracks(catalog.DEATH_METAL_DATA_PATH)

    assert len(rows) == 100
    assert all(row["spotify_url"].startswith("https://open.spotify.com/track/") for row in rows)
    assert all(row["year"] and row["composer"] and row["title"] for row in rows)


def test_qrsong_export_resolves_and_names_each_deck(monkeypatch, tmp_path):
    monkeypatch.setattr(qrsong, "EXPORT_DIR", tmp_path)

    assert qrsong.deck_data_path(catalog.DEATH_METAL_DECK_ID) == catalog.DEATH_METAL_DATA_PATH
    assert qrsong.default_output_path(catalog.DEATH_METAL_DECK_ID) == (
        tmp_path / "qrsong_death_metal_top_100.csv"
    )
    assert qrsong.default_output_path(catalog.DEFAULT_DECK_ID) == (
        tmp_path / "qrsong_npo_klassiek_top_400_2025.csv"
    )


def test_qrsong_export_writes_the_selected_deck(tmp_path, capsys):
    output = tmp_path / "qrsong_death_metal_top_100.csv"

    exit_code = qrsong.main(
        ["--deck-id", catalog.DEATH_METAL_DECK_ID, "--output", str(output)]
    )

    assert exit_code == 0
    with output.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 100
    assert "qrsong_death_metal_top_100.csv" in capsys.readouterr().out


MUSIC_DECK_IDS = sorted(deck_id for deck_id, deck in catalog.DECKS.items() if deck.is_music)


@pytest.mark.parametrize("deck_id", MUSIC_DECK_IDS)
def test_qrsong_export_never_repeats_a_recording(deck_id, tmp_path):
    output = tmp_path / f"qrsong_{deck_id}.csv"

    assert qrsong.main(["--deck-id", deck_id, "--output", str(output)]) == 0

    with output.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    track_ids = [row["spotify_track_id"] for row in rows]

    assert track_ids
    assert len(track_ids) == len(set(track_ids))


def test_qrsong_handoff_writes_one_row_per_unique_recording(tmp_path, capsys):
    output = tmp_path / "qrsong_default.csv"
    verified = verified_tracks()

    assert qrsong.main(["--output", str(output)]) == 0

    with output.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    expected = len({row["spotify_track_id"] for row in verified})

    assert len(rows) == expected
    assert len(rows) == len({row["spotify_track_id"] for row in rows})
    assert capsys.readouterr().out.count("Skipped rank") == len(verified) - expected


def test_qrsong_export_reports_a_recording_shared_by_two_cards(tmp_path, capsys):
    shared_recording = "4pFC6tuWErxbO61oFFq3BQ"
    row = {
        "id": "001",
        "source_rank": 1,
        "composer": "A",
        "year": 2000,
        "year_status": "verified",
        "title": "T",
        "period": "2000s",
        "genre": "G",
        "fact": "F",
        "spotify_track_id": shared_recording,
        "spotify_source": "s",
        "spotify_recording": "r",
        "year_basis": "release",
        "year_source": "https://example.org/source",
        "year_note": "n",
    }
    data_path = tmp_path / "works.csv"
    write_works_csv([row, {**row, "id": "002", "source_rank": 2}], data_path)
    output = tmp_path / "qrsong_duplicate.csv"

    assert qrsong.main(["--data-path", str(data_path), "--output", str(output)]) == 0

    with output.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    report = capsys.readouterr().out

    assert [written["rank"] for written in rows] == ["1"]
    assert "Exported 1 verified Spotify tracks" in report
    assert "Skipped rank 2: it uses the same recording as rank 1" in report


def test_unique_recordings_keeps_the_first_card_and_pairs_the_skipped_rank():
    rows = [
        {"rank": "1", "spotify_track_id": "a"},
        {"rank": "2", "spotify_track_id": "b"},
        {"rank": "3", "spotify_track_id": "a"},
    ]

    kept, skipped = qrsong.unique_recordings(rows)

    assert [row["rank"] for row in kept] == ["1", "2"]
    assert skipped == [("3", "1")]


def test_qrsong_export_rejects_news_and_unknown_decks():
    with pytest.raises(SystemExit):
        qrsong.main(["--deck-id", catalog.NEWS_DECK_ID])
    with pytest.raises(SystemExit):
        qrsong.main(["--deck-id", "missing"])


def test_death_metal_deck_loads_only_verified_playlist_cards():
    deck = catalog.DECKS[catalog.DEATH_METAL_DECK_ID]

    assert deck.kind == catalog.MUSIC_KIND
    assert deck.path == catalog.DEATH_METAL_DATA_PATH
    assert deck.path.exists()

    source = pl.read_csv(deck.path)
    assert source.height == 100
    assert source.get_column("spotify_track_id").n_unique() == 100
    verified_ids = set(
        source.filter(pl.col("year_status") == "verified").get_column("id").to_list()
    )

    cards = catalog.load_deck(catalog.DEATH_METAL_DECK_ID)

    assert cards.height == len(verified_ids) > 0
    assert set(cards.get_column("id").to_list()) == verified_ids
    for row in cards.iter_rows(named=True):
        assert row["kind"] == catalog.MUSIC_KIND
        assert row["playable"] is True
        assert row["year_status"] == "verified"
        assert row["spotify_track_id"]
        assert 1970 <= int(row["year"]) <= 2026
        assert row["year_basis"] == "release"
        assert row["year_source"].startswith("https://")

