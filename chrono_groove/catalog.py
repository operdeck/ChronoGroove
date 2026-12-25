"""Deck registry and loading for the music tracklists and the news timeline."""

from dataclasses import dataclass
from pathlib import Path

import polars as pl

from .artwork import image_data_url, read_artwork_index
from .news import NEWS_COLUMNS, playable_news_records, read_news_records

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

MUSIC_REQUIRED_COLUMNS = (
    "id",
    "title",
    "year",
    "year_status",
    "year_basis",
    "spotify_track_id",
)

DATA_ROOT = Path(__file__).parents[1] / "data"
DATA_PATH = DATA_ROOT / DEFAULT_DECK_ID / "works.csv"
NEWS_DATA_PATH = DATA_ROOT / NEWS_DECK_ID / "events.csv"
DEATH_METAL_DATA_PATH = DATA_ROOT / DEATH_METAL_DECK_ID / "works.csv"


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
    tile_image: str | None = None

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
        tile_image="artwork/bach-portrait.jpg",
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
        tile_image="artwork/berlin-wall-1989.jpg",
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
        tile_image="artwork/cannibal-corpse.jpg",
    ),
}


def load_deck(deck_id: str = DEFAULT_DECK_ID) -> pl.DataFrame:
    """Load a deck's playable cards in its own documented row schema."""
    try:
        deck = DECKS[deck_id]
    except KeyError as error:
        raise ValueError(f"Unsupported deck: {deck_id}") from error
    if not deck.path.is_file():
        raise ValueError(f"Deck '{deck.label}' is missing its data file: {deck.path}")
    return _load_music_deck(deck) if deck.is_music else _load_news_deck(deck)


def _load_music_deck(deck: Deck) -> pl.DataFrame:
    """Load works whose dates and Spotify tracks are ready to appear on cards."""
    try:
        works = pl.read_csv(deck.path, schema_overrides={"year": pl.Int64})
    except pl.exceptions.PolarsError as error:
        raise ValueError(f"Deck '{deck.label}' has an unreadable data file: {deck.path}") from error
    missing = [column for column in MUSIC_REQUIRED_COLUMNS if column not in works.columns]
    if missing:
        raise ValueError(
            f"Deck '{deck.label}' is missing required columns: {', '.join(missing)}"
        )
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
    if works.is_empty():
        raise ValueError(f"Deck '{deck.label}' has no verified playable cards")
    return _attach_artwork(works, deck)


def _load_news_deck(deck: Deck) -> pl.DataFrame:
    """Load published news cards, which need a verified year but no Spotify fields."""
    records = playable_news_records(read_news_records(deck.path))
    rows = [
        {
            **record,
            "kind": NEWS_KIND,
            "year_basis": "event",
            "playable": True,
        }
        for record in records
    ]
    schema = {column: pl.String for column in NEWS_COLUMNS} | {
        "year": pl.Int64,
        "kind": pl.String,
        "year_basis": pl.String,
        "playable": pl.Boolean,
    }
    frame = pl.DataFrame(rows, schema=schema)
    unexpected = frame.filter(~pl.col("year_basis").is_in(deck.year_bases))
    if unexpected.height:
        raise ValueError(
            f"Deck '{deck.label}' expects year bases {', '.join(deck.year_bases)}; "
            "its records carry an unexpected basis"
        )
    if frame.is_empty():
        raise ValueError(f"Deck '{deck.label}' has no verified playable cards")
    return _attach_artwork(frame, deck)


def _attach_artwork(frame: pl.DataFrame, deck: Deck) -> pl.DataFrame:
    """Add the optional artwork columns for cards with a curated illustration.

    A deck without artwork keeps its exact catalog schema; only cards listed in
    the sidecar gain the columns' values. The image is embedded here so the app
    and component never fetch an asset while a game is running. Decks that reuse
    one image across many cards (composer portraits) encode each file once.
    """
    index = read_artwork_index(deck.path.parent)
    if not index:
        return frame

    encoded: dict[Path, str] = {}
    entries = [index.get(str(card_id)) for card_id in frame.get_column("id").to_list()]
    images = []
    for entry in entries:
        if not entry:
            images.append("")
            continue
        asset = entry["asset"]
        if asset not in encoded:
            encoded[asset] = image_data_url(asset)
        images.append(encoded[asset])
    return frame.with_columns(
        pl.Series("artwork", images),
        pl.Series("artwork_alt", [entry["alt"] if entry else "" for entry in entries]),
        pl.Series("artwork_credit", [entry["credit"] if entry else "" for entry in entries]),
        pl.Series("artwork_source", [entry["source_url"] if entry else "" for entry in entries]),
    )
