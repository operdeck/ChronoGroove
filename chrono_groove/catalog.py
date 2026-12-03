"""Deck registry and loading for the music tracklists and the news timeline."""

from dataclasses import dataclass
from pathlib import Path

import polars as pl

from .news import NEWS_COLUMNS, decade_label, playable_news_records, read_news_records


MUSIC_KIND = "music"
NEWS_KIND = "news"

FAMILY_NEWS = "news"
FAMILY_CLASSICAL = "classical"
FAMILY_POPULAR = "popular"
FAMILY_KINDS = {
    FAMILY_NEWS: NEWS_KIND,
    FAMILY_CLASSICAL: MUSIC_KIND,
    FAMILY_POPULAR: MUSIC_KIND,
}
FAMILY_YEAR_BASES = {
    FAMILY_NEWS: ("event",),
    FAMILY_CLASSICAL: ("composition", "premiere"),
    FAMILY_POPULAR: ("release",),
}

DEFAULT_DECK_ID = "npo_klassiek_top_400_2025"
NEWS_DECK_ID = "historie_1970_2026"
DEATH_METAL_DECK_ID = "death_metal_top_100"

DATA_ROOT = Path(__file__).parents[1] / "data"
DATA_PATH = DATA_ROOT / DEFAULT_DECK_ID / "works.csv"
NEWS_DATA_PATH = DATA_ROOT / NEWS_DECK_ID / "events.csv"
DEATH_METAL_DATA_PATH = DATA_ROOT / DEATH_METAL_DECK_ID / "works.csv"
QRSong_COLUMNS = ["rank", "composer", "title", "year", "spotify_url", "spotify_track_id", "recording"]


@dataclass(frozen=True)
class Deck:
    """A selectable card source with a common runtime contract."""

    label: str
    kind: str
    path: Path
    family: str
    description: str = ""
    item_noun: str = "cards"
    category_fields: tuple[str, ...] = ()
    display_fields: tuple[str, ...] = ()
    year_bases: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.family not in FAMILY_KINDS:
            raise ValueError(f"Unknown deck family: {self.family}")
        if FAMILY_KINDS[self.family] != self.kind:
            raise ValueError(
                f"Deck family {self.family} requires kind {FAMILY_KINDS[self.family]}, got {self.kind}"
            )
        allowed = FAMILY_YEAR_BASES[self.family]
        bases = self.year_bases or allowed
        if not set(bases) <= set(allowed):
            raise ValueError(
                f"Deck family {self.family} only supports year bases {', '.join(allowed)}"
            )
        object.__setattr__(self, "year_bases", tuple(bases))

    @property
    def is_music(self) -> bool:
        return self.kind == MUSIC_KIND


DECKS = {
    DEFAULT_DECK_ID: Deck(
        "NPO Klassiek Top 400 (2025)",
        MUSIC_KIND,
        DATA_PATH,
        FAMILY_CLASSICAL,
        "400 classical works from the NPO Klassiek Top 400, each with a direct Spotify track.",
        item_noun="tracks",
        category_fields=("period", "genre"),
        display_fields=("composer", "period", "genre"),
        year_bases=("composition", "premiere"),
    ),
    NEWS_DECK_ID: Deck(
        "Historische gebeurtenissen 1970–2026",
        NEWS_KIND,
        NEWS_DATA_PATH,
        FAMILY_NEWS,
        "Source-linked historical events from a Dutch perspective, with international coverage.",
        item_noun="events",
        category_fields=("category", "region"),
        display_fields=("region", "category"),
        year_bases=("event",),
    ),
    DEATH_METAL_DECK_ID: Deck(
        "Death Metal Top 100",
        MUSIC_KIND,
        DEATH_METAL_DATA_PATH,
        FAMILY_POPULAR,
        "100 death metal tracks from the True Metal Playlists collection, anchored to first release.",
        item_noun="tracks",
        category_fields=("period", "genre"),
        display_fields=("composer", "period", "genre"),
        year_bases=("release",),
    ),
}


def load_deck(deck_id: str = DEFAULT_DECK_ID) -> pl.DataFrame:
    """Load a deck's playable cards in its own documented row schema."""
    try:
        deck = DECKS[deck_id]
    except KeyError as error:
        raise ValueError(f"Unsupported deck: {deck_id}") from error
    return _load_music_deck(deck) if deck.is_music else _load_news_deck(deck)


def _load_music_deck(deck: Deck) -> pl.DataFrame:
    """Load works whose dates and Spotify tracks are ready to appear on cards."""
    works = pl.read_csv(deck.path, schema_overrides={"year": pl.Int64})
    works = works.with_columns(
        pl.lit(MUSIC_KIND).alias("kind"),
        (
            (pl.col("year_status") == "verified")
            & pl.col("spotify_track_id").is_not_null()
            & (pl.col("spotify_track_id") != "")
        ).alias("playable"),
    )
    works = works.filter(pl.col("year_status") == "verified")
    unexpected = works.filter(~pl.col("year_basis").fill_null("").is_in(deck.year_bases))
    if unexpected.height:
        offending = ", ".join(str(item) for item in unexpected.get_column("id").head(5).to_list())
        raise ValueError(
            f"Deck '{deck.label}' expects year bases {', '.join(deck.year_bases)}; "
            f"unexpected rows: {offending}"
        )
    return works


def _load_news_deck(deck: Deck) -> pl.DataFrame:
    """Load published news cards, which need a verified year but no Spotify fields."""
    records = playable_news_records(read_news_records(deck.path))
    rows = [
        {
            **record,
            "kind": NEWS_KIND,
            "year_basis": "event",
            "playable": True,
            "decade": decade_label(record["year"]),
        }
        for record in records
    ]
    schema = {column: pl.String for column in NEWS_COLUMNS} | {
        "year": pl.Int64,
        "kind": pl.String,
        "year_basis": pl.String,
        "playable": pl.Boolean,
        "decade": pl.String,
    }
    frame = pl.DataFrame(rows, schema=schema)
    unexpected = frame.filter(~pl.col("year_basis").is_in(deck.year_bases))
    if unexpected.height:
        raise ValueError(
            f"Deck '{deck.label}' expects year bases {', '.join(deck.year_bases)}; "
            "its records carry an unexpected basis"
        )
    return frame


def filter_catalog(
    works: pl.DataFrame,
    search: str = "",
    periods: list[str] | None = None,
    genres: list[str] | None = None,
    linked_only: bool = False,
    sort_order: str = "Timeline",
) -> pl.DataFrame:
    """Apply the catalog UI filters and ordering without mutating the input."""
    filtered = works
    if search:
        needle = search.lower()
        filtered = filtered.filter(
            pl.any_horizontal(
                pl.col("composer").str.to_lowercase().str.contains(needle),
                pl.col("title").str.to_lowercase().str.contains(needle),
                pl.col("year_note").str.to_lowercase().str.contains(needle),
            )
        )
    if periods:
        filtered = filtered.filter(pl.col("period").is_in(periods))
    if genres:
        filtered = filtered.filter(pl.col("genre").is_in(genres))
    if linked_only:
        filtered = filtered.filter(pl.col("spotify_track_id").fill_null("") != "")
    if sort_order == "Composer":
        return filtered.sort(["composer", "year", "title"])
    if sort_order == "Title":
        return filtered.sort("title")
    return filtered.sort(["year", "composer", "title"])


def filter_news_catalog(
    events: pl.DataFrame,
    search: str = "",
    decades: list[str] | None = None,
    regions: list[str] | None = None,
    categories: list[str] | None = None,
    sort_order: str = "Timeline",
) -> pl.DataFrame:
    """Apply the news catalog UI filters and ordering without mutating the input."""
    filtered = events
    if search:
        needle = search.lower()
        filtered = filtered.filter(
            pl.any_horizontal(
                pl.col("event_title").str.to_lowercase().str.contains(needle),
                pl.col("question").str.to_lowercase().str.contains(needle),
                pl.col("background").str.to_lowercase().str.contains(needle),
            )
        )
    if decades:
        filtered = filtered.filter(pl.col("decade").is_in(decades))
    if regions:
        filtered = filtered.filter(pl.col("region").is_in(regions))
    if categories:
        filtered = filtered.filter(pl.col("category").is_in(categories))
    if sort_order == "Title":
        return filtered.sort("event_title")
    if sort_order == "Region":
        return filtered.sort(["region", "year", "event_title"])
    return filtered.sort(["year", "event_title"])


def qrsong_handoff_csv(works: pl.DataFrame) -> bytes:
    """Serialize verified direct Spotify tracks for QRSong playlist creation."""
    rows = [
        {
            "rank": row["source_rank"],
            "composer": row["composer"],
            "title": row["title"],
            "year": row["year"] if row.get("year_status") in ("verified", "exact") else "",
            "spotify_url": f"https://open.spotify.com/track/{row['spotify_track_id']}",
            "spotify_track_id": row["spotify_track_id"],
            "recording": row.get("spotify_recording", ""),
        }
        for row in works.iter_rows(named=True)
        if row.get("spotify_track_id") and row.get("year_status") == "verified"
    ]
    return pl.DataFrame(rows, schema={column: pl.String for column in QRSong_COLUMNS}).write_csv().encode("utf-8")