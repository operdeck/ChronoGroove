"""Focused tests for the generic Spotify playlist deck importer."""

import polars as pl
import pytest

from chrono_groove import catalog
from scripts import import_npo_top400 as npo
from scripts import import_spotify_playlist as importer
from scripts.export_qrsong import verified_tracks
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


def test_ranked_source_adapter_parses_and_cleans_ranked_rows():
    page = (
        '<div><span class="position rounded"> 2 </span>'
        '<span class="artiest ">B &amp; C</span>'
        '<span class="titel">Tweede &amp; werk</span></div>'
        '<div><span class="position rounded"> 1 </span>'
        '<span class="artiest">A</span>'
        '<span class="titel">Eerste</span></div>'
    )

    assert npo.parse_ranked_works(page, expected_ranks=2) == [
        (1, "A", "Eerste"),
        (2, "B & C", "Tweede & werk"),
    ]
    with pytest.raises(RuntimeError, match="Expected 400 unique ranks"):
        npo.parse_ranked_works(page)


def test_ranked_source_rows_keep_curated_metadata_and_flag_estimates():
    previous = {
        ("Johann Sebastian Bach", "Toccata"): {
            "composer": "Johann Sebastian Bach",
            "title": "Toccata",
            "year": "1720",
            "year_status": "verified",
            "period": "Baroque",
            "genre": "Keyboard",
            "fact": "Curated fact",
        }
    }

    rows = npo.build_rows(
        [(1, "Johann Sebastian Bach", "Toccata"), (2, "Unknown", "Mystery")],
        previous,
    )

    curated, new_work = rows
    assert curated["year"] == 1720
    assert curated["year_status"] == "exact"
    assert curated["period"] == "Baroque"
    assert curated["genre"] == "Keyboard"
    assert curated["fact"] == "Curated fact"

    assert new_work["year_status"] == "estimated"
    assert new_work["year"] == 1900
    assert new_work["genre"] == "Vocal/Orchestral"


def test_ranked_source_cli_writes_the_shared_manifest(tmp_path):
    page = tmp_path / "source.html"
    page.write_text(
        '<span class="position rounded">1</span>'
        '<span class="artiest">A</span><span class="titel">Eerste</span>'
        '<span class="position rounded">2</span>'
        '<span class="artiest">B</span><span class="titel">Tweede</span>',
        encoding="utf-8",
    )
    output = tmp_path / "works.csv"

    exit_code = npo.main(
        [
            "--source-url",
            page.as_uri(),
            "--data-path",
            str(output),
            "--expected-ranks",
            "2",
        ]
    )

    assert exit_code == 0
    rows = read_works_csv(output)
    assert [row["title"] for row in rows] == ["Eerste", "Tweede"]
    assert all(row["year_status"] == "estimated" for row in rows)
    assert output.read_text(encoding="utf-8").splitlines()[0] == ",".join(WORKS_COLUMNS)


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

