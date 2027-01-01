"""The facts contract: what one item version carries into the engine.

Facts are the only material the engine may print. A block prints text the source
wrote and nothing else (page kit §1). Facts never carry a favourite, a mode, a
seat or a reason: those belong to the reader and the editor, and they live in the
editorial plan (`docs/archive/curated-edition-implementation-plan-2026-11.md` §2.10).

The facts **builder** (step 3) derives what a source's payload cannot state: a
stable `Creator.creator_id` from the source and the normalised name, an
`episode` item (`kind="episode"`, season `episode`, `of`, `series_id` and the
reader's `watched` progress) from an
AniList entry, and a `TitleEdit` for each segment it removes from a title. A
facts document only ever states those values.
"""

from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, Field, model_validator

from .blocks import BodyBlock, Picture
from .breaks import Break
from .common import (
    CuratedModel,
    HexColour,
    ItemKind,
    Reason,
    SchemaVersion,
)
from .form_names import Form
from .ordered_rows import OrderedRow
from .picture_facts import (
    AUTHOR_IMAGE as AUTHOR_IMAGE,
)
from .picture_facts import (
    BEACON_HOSTS as BEACON_HOSTS,
)
from .picture_facts import (
    BEACON_LABELS as BEACON_LABELS,
)
from .picture_facts import (
    BEACON_QUERIES as BEACON_QUERIES,
)
from .picture_facts import (
    FURNITURE_LABELS as FURNITURE_LABELS,
)
from .picture_facts import (
    MIN_PICTURE_PX as MIN_PICTURE_PX,
)
from .picture_facts import (
    UNMEASURABLE_MAX_PX as UNMEASURABLE_MAX_PX,
)
from .picture_facts import (
    VOID_CONTRAST_AT as VOID_CONTRAST_AT,
)
from .picture_facts import (
    PictureRefusal,
    of,
)
from .picture_facts import (
    data_uri_px as data_uri_px,
)
from .picture_facts import (
    is_beacon as is_beacon,
)
from .picture_shape import BAND_RATIO as BAND_RATIO
from .picture_shape import PictureBand as PictureBand
from .picture_shape import PictureShape as PictureShape
from .picture_shape import band_of as band_of
from .shapes import Coverage, ShapeFacts

#: How a length is spent. The edition states reading, watching and listening
#: apart from each other (page kit §5, "the minutes").
LengthUnit = Literal["read", "watch", "listen"]

#: How much of an item the edition prints. The engine's choice, not the source's
#: (`common.Mode`); `preview` and `notice` price the text `text_extent` describes.
type TextExtent = Literal["full", "excerpt", "none"]


class Creator(CuratedModel):
    """Who made the item. A favourite points at an id, never at this object."""

    creator_id: str = Field(min_length=1)
    name: str = Field(min_length=1)


#: Why the builder removed a segment from a title (owner, 15 November 2026).
type TitleEditKind = Literal["outlet", "creator", "series", "hashtags", "stop"]


class TitleEdit(CuratedModel):
    """A segment the builder removed from a title, and which name it repeated.

    The owner ruled that a title loses a trailing segment equal to the outlet's
    or the maker's name, its trailing hashtags, and a leading segment equal to its
    own series name, and that **no other word changes**. Because the paper then
    prints a word the source did not, the removal is a fact: the reader is owed
    the reason (page kit §4, design §5.2).
    """

    kind: TitleEditKind
    text: str = Field(min_length=1, description="The words removed, with their separator.")


#: Why the builder removed a paragraph or a picture from a body (DK0378, 16 November 2026).
type BodyEditKind = Literal[
    "chrome",
    "promo",
    "links",
    "duplicate_picture",
    "duplicate_paragraph",
    "beacon",
    "promotional_mark",
    "source_chrome",
    "author_divider",
    "source_furniture",
]


class BodyEdit(CuratedModel):
    """A paragraph the builder removed from a body, and which wrapper it repeated.

    A feed prints its own navigation into the body it sends: "Comments", "Read
    full article". Those labels are not the publisher's sentence, so the paper
    does not print them — and because the removal changes what the source sent,
    it is a fact, the way a `TitleEdit` is (`facts.clean`). A picture the paper does not
    print is recorded here too, by the one class that refused it: `beacon` for a counter,
    `promotional_mark` for a brand's or an institution's own mark (owner ruling, decisions
    row 28 — it reads like an ad), and `source_chrome` for the source's furniture, which is
    a branded thumbnail, a writer's portrait or an account avatar.
    """

    kind: BodyEditKind
    text: str = Field(
        min_length=1,
        description="The paragraph removed as the source wrote it, or a picture's address.",
    )


#: What a feed's attempt to fetch the story behind an entry came to (ADR-0091).
#: `fetched` is a story the paper holds; `robots`, `paywall` and `failed` are the three
#: honest refusals; `capped` is "next run"; `skipped` is "this version was already read".
type StoryState = Literal["fetched", "robots", "paywall", "failed", "capped", "skipped"]


class StoryFetch(CuratedModel):
    """A feed entry's story, and what happened when the source went to read it.

    The planner never prints this as prose: the *outcome* is a fact, so a reader of the
    record can see why a story printed as a summary (ADR-0091 rule 7). `words` is the
    story's own length, stated only when the extraction measured one.
    """

    state: StoryState
    url: str | None = Field(default=None, min_length=1)
    words: int | None = Field(default=None, ge=0)


class EntryTitles(CuratedModel):
    """The title variants the source stated for a next entry, and no others."""

    english: str | None = None
    romaji: str | None = None
    native: str | None = None


class EntryRelation(CuratedModel):
    """A stated relation that may supply art when the entry has none of its own."""

    relation_type: str = Field(min_length=1)
    media_id: Annotated[int, Field(ge=1)]
    title: str | None = None


class EntryStudio(CuratedModel):
    """A studio the source named, with the id it stated."""

    studio_id: Annotated[int, Field(ge=1)]
    name: str = Field(min_length=1)
    animation: bool = False


class Measure(CuratedModel):
    """One typed scalar a source stated about a row, keyed by its facet code."""

    code: str = Field(min_length=1, pattern=r"^[a-z][a-z0-9_]*$")
    value: float
    unit: str | None = None


class BatchSubline(CuratedModel):
    """One stated franchise child, printed under its parent's band."""

    series_id: str = Field(min_length=1)
    title: str | None = None
    episode: Annotated[int, Field(ge=1)]


class BatchRange(CuratedModel):
    """The aired episodes of one franchise, as one band.

    `episode` on the owning `Entry` stays the newest number, so an existing renderer
    needs no change. The range, its window and its source item ids are additive facts.
    """

    first: Annotated[int, Field(ge=1)]
    last: Annotated[int, Field(ge=1)]
    count: Annotated[int, Field(ge=1)]
    aired_from: AwareDatetime | None = None
    aired_to: AwareDatetime | None = None
    item_ids: tuple[str, ...] = Field(min_length=1)
    sublines: tuple[BatchSubline, ...] = ()
    limits: tuple[Reason, ...] = ()

    @model_validator(mode="after")
    def _range_is_ordered(self) -> Self:
        if self.last < self.first:
            raise ValueError("a batch's last episode precedes its first")
        if len(self.item_ids) != self.count:
            raise ValueError("a batch's count states one id per aired episode")
        return self


class Entry(CuratedModel):
    """One row of a stated band: a fact, never a zone or a guessed number.

    `entry_id` comes from the source's media id and, when stated, its episode.
    A row whose number was unreadable stays with a `limit`; the adapter never
    turns a string into a number it did not read.
    """

    entry_id: str = Field(min_length=1)
    series: str | None = None
    series_id: str | None = None
    episode: Annotated[int, Field(ge=1)] | None = None
    of: Annotated[int, Field(ge=1)] | None = None
    airs_at: AwareDatetime | None = None
    picture: Picture | None = None
    banner: Picture | None = None
    colour: HexColour | None = None
    studio: str | None = None
    titles: EntryTitles = Field(default_factory=EntryTitles)
    relations: tuple[EntryRelation, ...] = ()
    studios: tuple[EntryStudio, ...] = ()
    limits: tuple[Reason, ...] = ()
    #: Aired episodes of this franchise, when the editor grouped them into one band.
    batch: BatchRange | None = None
    #: Source-stated scalar facets (year, runtime, rating, views) in one typed family.
    measures: tuple[Measure, ...] = ()


class When(CuratedModel):
    """When the item happened: an instant, and what kind of instant it is.

    The words "Out today", "Yesterday" or a weekday are not a fact. The style
    renders them from `at` and the edition's date (page kit §4). `zone` is the
    venue's IANA clock, not the reader's: an event may print in it later.
    """

    at: AwareDatetime
    kind: Literal["published", "airs", "starts"]
    zone: str | None = Field(
        default=None,
        min_length=1,
        description="The source-stated IANA zone of the event's own clock.",
    )


#: Why an item states no length although its source gave one (DK0395, DK0393).
#: `implausible` is a value outside `facts.words`' bounds: a count a reader cannot
#: sit down with, or a stated duration the paper has no use for.
type LengthIssue = Literal["implausible"]


class Length(CuratedModel):
    """How many minutes the item takes, and how the engine knows.

    `stated` is the source's own number (a video's length, an album's run time).
    `counted` is the engine's count from the body (design §5.2). An item may have
    no length at all, and then the paper prints without one.
    """

    value: int = Field(ge=0)
    unit: LengthUnit
    source: Literal["stated", "counted"]
    #: The source's own statement to the second, when it makes one: YouTube's
    #: `contentDetails.duration` (`PT36M46S`) is 2206. The edge print reads it (`36:46`),
    #: and `value` stays the whole minutes every consumer that already read minutes
    #: gets. A version fetched before the source stated one states none, never a zero.
    seconds: int | None = Field(default=None, ge=0)


class ItemFacts(ShapeFacts):
    """One item version, as facts: the top-level model. Shape facts come from `ShapeFacts`."""

    schema_version: SchemaVersion
    item_id: str = Field(min_length=1)
    version_id: str = Field(
        min_length=1, description="The immutable item version these facts were built from."
    )
    source_id: str = Field(min_length=1)
    source_plugin: str | None = Field(
        default=None, min_length=1, description="The stored source's plugin identifier, when known."
    )
    kind: ItemKind
    title: str = Field(min_length=1)
    title_edits: list[TitleEdit] = Field(
        default_factory=list,
        description="What the builder removed from the source's title, in order.",
    )
    body_edits: list[BodyEdit] = Field(
        default_factory=list,
        description="What the builder removed from the source's body, in order.",
    )
    creator: Creator
    #: Edition-wide numbers a closing page may print, in the same typed family.
    #: A separate name from inherited ShapeFacts.metrics keeps both contracts intact.
    measures: tuple[Measure, ...] = ()
    outlet: str | None = Field(
        default=None,
        min_length=1,
        description="The publication, apart from the person or channel that made it.",
    )
    source_name: str | None = Field(
        default=None,
        min_length=1,
        description=(
            "The name a page prints for the source: a name the source states, else the "
            "literal domain of its address. The owner's stored label ('hnrss', 'feeds') is "
            "never a publisher name."
        ),
    )
    source_name_kind: Literal["stated", "label", "domain", "omitted"] = Field(
        default="omitted",
        description="The name's provenance: stated, plugin label, domain or omitted. "
        "A domain prints when it is all the source states (owner decision 59, 25 "
        "November 2026): a domain beats nothing.",
    )
    deck: str | None = None
    #: Whether this source prints its many title-only items as one keyed row line rather than a
    #: column of titles (`flow/more_entries.py`). Declared by the source's adapter, never by the
    #: engine reading a name (`facts/adapters/capabilities.py`). Additive and optional.
    group_rows: bool = Field(
        default=False,
        description="The source groups its title-only items into one keyed row line.",
    )
    #: The words a source states for what this item is about (ADR-0134 §1.2). A Google News
    #: feed states its topic; a scraped page states its keywords; a video states its category.
    #: The engine never classifies: a section claims one of these words, and a word no section
    #: claims becomes a group head. Additive and defaulted, so no stored document changes meaning.
    topics: tuple[str, ...] = Field(
        default=(),
        description=(
            "The topic words the source itself states for this item, normalised: lower case, "
            "hyphens for spaces, each word once, in the source's order. Empty when the "
            "source states none, which is a fact and not a gap."
        ),
    )
    #: How many newsrooms state the same story, and the source's own order (ADR-0134 §1.4).
    #: Absent when the source states no cluster: a second consumer decides the offer shape.
    coverage: Coverage | None = Field(
        default=None,
        description=(
            "The publishers that filed this story, and its place in the feed, when the "
            "source states them. The first importance signal the paper has that reads no "
            "picture."
        ),
    )
    #: The title the work states in its own script (AniList `title.native`, a mincho's line on a
    #: spine). Additive and optional: a source that states none leaves it empty.
    native_title: str | None = Field(
        default=None, min_length=1, description="The work's title in its own script, as stated."
    )
    #: The maker the source names for the work itself (AniList's main animation studio). A page's
    #: credit block prints it: "Studio Pierrot". Additive and optional; never a stand-in.
    studio: str | None = Field(
        default=None,
        min_length=1,
        description=(
            "The studio the source calls the work's main one, as it states the name. A "
            "co-production states the first the source lists; a source that names no maker "
            "states nothing. Absent is a fact: the page prints no studio label rather than "
            "an empty one."
        ),
    )
    body_end: Reason | None = Field(
        default=None,
        description=(
            "Where a body ended and why, when the builder closed it early: the page's own "
            "discussion is not the article (`body.comments_cut`). One finding per body, and "
            "the words removed are counted in `params`."
        ),
    )
    unrecoverable: Reason | None = Field(
        default=None,
        description=(
            "Why this body was mostly the fetched page's frame, so it prints as a short "
            "entry: a headline, its source, the surviving sentence and a pointer. The "
            "facts record the reason once; the editor reads it to choose the notice "
            "(owner decision, 23 November 2026)."
        ),
    )
    brief: str | None = Field(
        default=None,
        description=(
            "The one line a briefing row prints: the source's own summary, else the body's "
            "first real paragraph, cut at a sentence end within 160 characters. Never the "
            "title again, never the page's chrome. Absent when the source states nothing "
            "honest to print."
        ),
    )
    when: When | None = Field(
        default=None, description="A source may state no date; the paper then prints none."
    )
    place: str | None = Field(
        default=None, min_length=1, description="The event's stated location."
    )
    language: str | None = Field(
        min_length=2,
        description="The body's language, as the source states it. Never assumed English.",
    )
    text_extent: TextExtent = Field(
        description=(
            "Whether the body is the whole text, a source's excerpt or summary, or absent. "
            "The editor must never feature an excerpt as a full article."
        )
    )
    url: str | None = None
    series: str | None = Field(default=None, description="A series' name, as the source prints it.")
    series_id: str | None = Field(
        default=None, min_length=1, description="A series' id, because a favourite names an id."
    )
    episode: Annotated[int, Field(ge=1)] | None = None
    of: Annotated[int, Field(ge=1)] | None = None
    watched: Annotated[int, Field(ge=0)] | None = Field(
        default=None,
        description=(
            "How many episodes of the series the reader had watched when this version was "
            "built: the source's own count, never derived from a sentence the builder "
            "wrote (ADR-0088 §6b). `episode` one past `watched` is the next episode of a "
            "show the reader follows, and that is the editor's strongest continuity signal."
        ),
    )
    length: Length | None = None
    length_issue: LengthIssue | None = Field(
        default=None,
        description=(
            "Why no `length` is stated although the source or the body gave one. The "
            "editor never features such an item; it prints as a rundown row that says so."
        ),
    )
    generic: bool = Field(
        default=False,
        description=(
            "Whether the generic adapter built these facts from the item envelope, because "
            "the item's plugin has no adapter of its own (plan §8.0)."
        ),
    )
    body: list[BodyBlock] = Field(default_factory=list)
    entries: tuple[Entry, ...] = Field(
        default_factory=tuple,
        description="Stated next rows, in source order; empty when the source stated none.",
    )
    relations: tuple[EntryRelation, ...] = Field(
        default_factory=tuple,
        description="Stated media relations of this item, ids only; identity, never title text.",
    )
    breaks: list[Break] = Field(default_factory=list, description="Scored cut points in this body.")
    story: StoryFetch | None = Field(
        default=None, description="What the feed's story fetch came to, when it tried (ADR-0091)."
    )
    rows: tuple[OrderedRow, ...] = Field(
        default_factory=tuple,
        description="Stated ordered rows, in source order; empty when the source stated none.",
    )
    picture: Picture | None = None
    lead_colour: HexColour | None = Field(
        default=None, description="The edition colour computed when the item was ingested."
    )
    synthetic: bool = Field(default=False, description="Prints the `sample` label (page kit §4).")
    form: Form | None = Field(
        default=None,
        exclude_if=lambda value: value is None,
        description=(
            "The printed form the source declared. Absent means the form judge's one "
            "heuristic fallback owns it; a stated form wins over the heuristics."
        ),
    )
    meta: tuple[str, ...] = Field(
        default=(),
        exclude_if=lambda value: not value,
        description="The meta words the source declared in prose; absent for legacy payloads.",
    )
    credits: tuple[str, ...] = Field(
        default=(),
        exclude_if=lambda value: not value,
        description="The credit words the source declared in prose; absent for legacy payloads.",
    )

    @model_validator(mode="after")
    def _episode_fields_agree(self) -> Self:
        """One rule: an episode states its number and the series' total together."""
        if self.schema_version == "1" and any(
            edit.kind in ("source_chrome", "promotional_mark") for edit in self.body_edits
        ):
            raise ValueError("source_chrome requires facts schema version 2")
        if self.kind == "episode":
            if self.series is None or self.series_id is None or self.episode is None:
                raise ValueError("an episode needs `series`, `series_id` and `episode`")
            if self.of is not None and self.of < self.episode:
                raise ValueError("`of` cannot be smaller than `episode`")
        elif self.episode is not None or (self.of is not None and self.shape != "ranking"):
            raise ValueError("only an episode or a ranking carries `of`")
        if self.series_id is not None and self.series is None:
            raise ValueError("a `series_id` needs the series' `series` name beside it")
        if self.watched is not None and self.of is not None and self.watched > self.of:
            raise ValueError("`watched` cannot be greater than the series' `of`")
        if self.kind == "album" and not self.rows:
            raise ValueError("an album needs its rows")
        return self


#: The picture vocabulary owns its types and measured predicates now. These names stay
#: importable here so a caller migrating to `picture_facts.of` can move in one step, not two.
Refusal = PictureRefusal
DOMINANT_MIN_WIDTH_PX = 900
DOMINANT_MIN_ASPECT = 0.95
DOMINANT_MAX_ASPECT = 2.4
DOMINANT_MIN_SHARPNESS = 0.35
DOMINANT_MIN_CONTRAST = 0.15


def printed_source_name(item: ItemFacts) -> str:
    """The source name a printed line states, from facts alone (ADR-0088 a10 §8, ADR-0095).

    A stated publisher, a plugin that is its own publisher (AniList's `label`), and the
    literal host all print; only `omitted` states that no source line exists. A domain
    beats nothing (owner decision 59, 25 November 2026): the row keeps the reader's only
    pointer to the items it names, and the paper never prettifies the host. The owner's
    stored feed label ("hnrss", "feeds") is an identity, never a byline.
    """
    if item.source_name_kind == "omitted":
        return ""
    return item.source_name or ""


def source_display_name(item: ItemFacts) -> str | None:
    """The display name a printed source line may use.

    A stated publisher or plugin label wins. A domain or an omitted source name is an
    identity, not a publisher display name: the creator or channel stated in facts is the
    honest fallback. One function keeps More and News on the same authority (ADR-0088 a10 §8).
    """
    name = item.source_name
    if name and item.source_name_kind in ("stated", "label"):
        return name
    return item.creator.name or name or None


def has_still(item: ItemFacts) -> bool:
    """Whether an item states a still a page may draw: the same answer as `refusal_of`.

    Every selection path asks this one question, so the cover, a page zone and a desk cell
    cannot disagree about whether a picture paints. The answer is stated once, on the
    picture's own facts, by the ingest decode and the one chrome classifier.
    """
    return refusal_of(item) is None


def refusal_of(item: ItemFacts) -> Refusal | None:
    """Why this item's picture is not a still, or `None` when it is one.

    A thin reader of the recorded affordance: it never re-runs a regex, so the headshot
    cannot be reclassified as a broken file by a second authority.
    """
    picture = item.picture
    if picture is None:
        # Body edits do not identify the lead; they cannot explain its absence.
        return "no_picture"
    return of(picture).affordance.refusal


def recorded_refusal(item: ItemFacts) -> Refusal | None:
    """The refusal the facts recorded for this item's own picture, before promotion.

    A refused card is dropped so ingest can promote the story's own photograph from its
    body (`facts.build`). The classifier writes that cause as a `source_chrome` body edit;
    this accessor reads the record instead of re-running a regex, so a page's `fit` line
    and the editor's reason name the same cause as the picture desk.
    """
    refusal = refusal_of(item)
    if item.picture is not None or refusal != "no_picture":
        return refusal
    dropping = ("source_chrome", "promotional_mark")
    return next((k for e in item.body_edits for k in dropping if e.kind == k), refusal)


def can_dominate(picture: Picture) -> bool:
    """Whether this picture can hold half a page as a spread's dominant photograph.

    A stated width and shape decide it. An unstated size is not a small picture: corpus
    items predate ingest's measurement, and demoting a real story photograph for a missing
    measurement is worse than cropping one.
    """
    facts = of(picture)
    if facts.affordance.refusal is not None:
        # A picture the picture desk refused cannot dominate, whatever its size. The
        # cover and the breather ask `has_still` beside this; the editor's poster move
        # asks this alone, so the same refusal must answer both.
        return False
    capacity = facts.capacity
    if capacity.px_w is None or capacity.px_h is None:
        return picture.kind == "photograph"
    if capacity.px_w < DOMINANT_MIN_WIDTH_PX:
        return False
    ratio = capacity.px_w / capacity.px_h if capacity.px_h else 0.0
    if not DOMINANT_MIN_ASPECT <= ratio <= DOMINANT_MAX_ASPECT:
        return False
    if capacity.contrast is not None and capacity.contrast < DOMINANT_MIN_CONTRAST:
        return False
    return capacity.sharpness is None or capacity.sharpness >= DOMINANT_MIN_SHARPNESS
