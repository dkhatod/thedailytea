"""The facts contract: what one item version carries into the engine.

Facts are the only material the engine may print. A block prints text the source
wrote and nothing else (page kit §1). Facts never carry a favourite, a mode, a
seat or a reason: those belong to the reader and the editor, and they live in the
editorial plan (`docs/curated-edition-implementation-plan.md` §2.10).

The facts **builder** (step 3) derives what a source's payload cannot state: a
stable `Creator.creator_id` from the source and the normalised name, an
`episode` item (`kind="episode"`, season `episode`, `of`, `series_id` and the
reader's `watched` progress) from an
AniList entry, and a `TitleEdit` for each segment it removes from a title. A
facts document only ever states those values.
"""

from __future__ import annotations

import base64
import binascii
import re
from typing import Annotated, Literal, Self
from urllib.parse import urlsplit

from pydantic import AwareDatetime, Field, model_validator

from .breaks import Break, divider_block_problem
from .common import (
    BlockKind,
    CuratedModel,
    HexColour,
    ItemKind,
    Px,
    SchemaVersion,
)

#: What a picture is, which decides how far it may stretch (page kit §5a).
PictureKind = Literal[
    "photograph",
    "key art",
    "video still",
    "sleeve",
    "screenshot",
    "illustration",
]

#: How a length is spent. The edition states reading, watching and listening
#: apart from each other (page kit §5, "the minutes").
LengthUnit = Literal["read", "watch", "listen"]

#: How much of an item the edition prints. The engine's choice, not the source's
#: (`common.Mode`); `preview` and `notice` price the text `text_extent` describes.
type TextExtent = Literal["full", "excerpt", "none"]

#: A shape as the source presents it: width to height, either side up to five
#: digits. A real crop reduces to `300:157`, so two digits was too few.
ASPECT = r"^\d{1,5}:\d{1,5}$"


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
    "beacon",
    "source_chrome",
    "author_divider",
    "source_furniture",
]


class BodyEdit(CuratedModel):
    """A paragraph the builder removed from a body, and which wrapper it repeated.

    A feed prints its own navigation into the body it sends: "Comments", "Read
    full article". Those labels are not the publisher's sentence, so the paper
    does not print them — and because the removal changes what the source sent,
    it is a fact, the way a `TitleEdit` is (`facts.clean`). A picture removed as a
    **beacon** (`facts/pictures.is_beacon`) is recorded here too: it is a picture the
    source sent and the paper does not print. `source_chrome` names the stronger refusal:
    a video's branded thumbnail, a writer's portrait or an account avatar — the source's
    furniture, not the story's picture.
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


class When(CuratedModel):
    """When the item happened: an instant, and what kind of instant it is.

    The words "Out today", "Yesterday" or a weekday are not a fact. The style
    renders them from `at` and the edition's date (page kit §4).
    """

    at: AwareDatetime
    kind: Literal["published", "airs", "starts"]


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


class Picture(CuratedModel):
    """A picture and the facts the engine needs to place it (page kit §5a).

    An item's lead picture states what it is and its shape. A body's inline image
    often states only a URL: 28 of 120 real ones had no size at all. The pixel size
    is optional too, because ingest fills it at step 3. The engine draws no picture
    beyond a size it cannot check.
    """

    kind: PictureKind | None = None
    aspect: str | None = Field(default=None, pattern=ASPECT)
    url: str | None = Field(default=None, min_length=1)
    px_w: Px | None = None
    px_h: Px | None = None
    colour: HexColour | None = Field(
        default=None, description="Computed from the picture at ingest, when a library exists."
    )
    label: str | None = Field(default=None, description="The placeholder's own words.")
    missing: bool = Field(
        default=False,
        description=(
            "Whether ingest stated that the file could not be fetched or was refused. The "
            "page then prints no box at all: a frame that will never fill is worse than the "
            "space a photograph would have taken."
        ),
    )
    sharpness: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description=(
            "How much fine detail the file holds, from 0 to 1, measured from its pixels at "
            "ingest. Absent until something decodes the file: the facts builder reads blocks, "
            "never bytes, and it never guesses a measurement."
        ),
    )
    focus_x: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description=(
            "Where the picture's subject is across the frame, 0 to 1 from the left: the "
            "centroid of edge energy, measured at ingest. A crop that keeps this point keeps "
            "the subject."
        ),
    )
    focus_y: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Where the subject is down the frame, 0 to 1 from the top.",
    )
    contrast: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description=(
            "How far the picture's tones spread, from 0 to 1, measured from its pixels at "
            "ingest. Absent on the same rule as `sharpness`."
        ),
    )
    ink: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description=(
            "The share of the frame that is a near-extreme tone, from 0 to 1, measured at "
            "ingest. One of the three numbers the `whole` rule reads: lettering, a chart and "
            "cover art are ink on ground, a photograph is neither."
        ),
    )
    flat: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description=(
            "The share of the frame's 8x8 blocks that do not spread, from 0 to 1, measured at "
            "ingest: ground a photograph does not have."
        ),
    )
    edge: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description=(
            "The share of the frame that is a strong boundary, from 0 to 1, measured at "
            "ingest: the marks a drawing makes."
        ),
    )


class BodyBlock(CuratedModel):
    """One block of a source's body, in the source's order.

    A quote keeps its attribution. A heading keeps its level. A list keeps its
    items. A picture block keeps its own picture.
    """

    kind: BlockKind
    text: str = ""
    by: str | None = Field(default=None, description="A quote's attribution.")
    level: int | None = Field(default=None, ge=1, le=6)
    items: list[str] = Field(default_factory=list)
    picture: Picture | None = None
    words: int | None = Field(
        default=None,
        ge=0,
        description="The block's own word count, so a preview is priced from facts.",
    )
    divider_copies: int | None = Field(default=None, ge=1, description="Marks collapsed into one.")

    @model_validator(mode="after")
    def _holds_what_its_kind_needs(self) -> Self:
        """One rule: a block kind prints only with the fields that kind uses."""
        needs: dict[str, tuple[str, ...]] = {
            "paragraph": ("text",),
            "heading": ("text", "level"),
            "quote": ("text",),
            "list": ("items",),
            "image": ("picture",),
            "code": ("text",),
            "divider": (),
        }
        for name in needs[self.kind]:
            if getattr(self, name) in (None, "", []):
                raise ValueError(f"a {self.kind} block needs `{name}`")
        if problem := divider_block_problem(self):
            raise ValueError(problem)
        if self.kind != "heading" and self.level is not None:
            raise ValueError("only a heading block carries a level")
        if self.kind != "list" and self.items:
            raise ValueError(f"only a list block carries items, not a {self.kind}")
        if self.kind != "quote" and self.by is not None:
            raise ValueError("only a quote block carries an attribution")
        return self


class ItemFacts(CuratedModel):
    """One item version, as facts. This is the top-level model of the contract.

    A style block states what it needs; these fields are the slots it names
    (`backend/app/curated/contracts/rules.py`).
    """

    schema_version: SchemaVersion
    item_id: str = Field(min_length=1)
    version_id: str = Field(
        min_length=1, description="The immutable item version these facts were built from."
    )
    source_id: str = Field(min_length=1)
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
    source_name_kind: Literal["stated", "domain", "omitted"] = Field(
        default="omitted",
        description="Which rule supplied `source_name`: a stated name, the URL domain, or none.",
    )
    deck: str | None = None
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
    breaks: list[Break] = Field(default_factory=list, description="Scored cut points in this body.")
    story: StoryFetch | None = Field(
        default=None, description="What the feed's story fetch came to, when it tried (ADR-0091)."
    )
    tracks: list[str] = Field(default_factory=list)
    picture: Picture | None = None
    lead_colour: HexColour | None = Field(
        default=None, description="The edition colour computed when the item was ingested."
    )
    synthetic: bool = Field(default=False, description="Prints the `sample` label (page kit §4).")

    @model_validator(mode="after")
    def _episode_fields_agree(self) -> Self:
        """One rule: an episode states its number and the series' total together."""
        if self.schema_version == "1" and any(
            edit.kind == "source_chrome" for edit in self.body_edits
        ):
            raise ValueError("source_chrome requires facts schema version 2")
        if self.kind == "episode":
            if self.series is None or self.series_id is None or self.episode is None:
                raise ValueError("an episode needs `series`, `series_id` and `episode`")
            if self.of is not None and self.of < self.episode:
                raise ValueError("`of` cannot be smaller than `episode`")
        elif self.episode is not None or self.of is not None:
            raise ValueError("only an episode carries `episode` and `of`")
        if self.series_id is not None and self.series is None:
            raise ValueError("a `series_id` needs the series' `series` name beside it")
        if self.watched is not None and self.of is not None and self.watched > self.of:
            raise ValueError("`watched` cannot be greater than the series' `of`")
        if self.kind == "album" and not self.tracks:
            raise ValueError("an album needs its tracks")
        return self


#: What a picture needs to hold half a page as a spread's dominant photograph: wide enough to
#: be drawn across two columns without upscaling, landscape or square, and no softer or flatter
#: than this when the file has actually been measured (measured against the corpus, DK0402).
#: These are thresholds, not a shape, so they live with the contract that states the picture.
DOMINANT_MIN_WIDTH_PX = 900
DOMINANT_MIN_ASPECT = 0.95
DOMINANT_MAX_ASPECT = 2.4
DOMINANT_MIN_SHARPNESS = 0.35
DOMINANT_MIN_CONTRAST = 0.15

#: A contrast under this is a plate with no range: the frame loads and paints nothing.
#: The contract states it because the refusal is the contract's law, and `contracts` may not
#: reach into `app.core` ("The curated contracts stand alone"). It is the same number ingest
#: measures against (`core.picture_quality.VOID_CONTRAST_AT`); a change there changes this.
VOID_CONTRAST_AT = 0.28


def _too_flat(contrast: float | None) -> bool:
    """Whether a measured contrast says the picture is a void: the frame would paint nothing."""
    return contrast is not None and contrast < VOID_CONTRAST_AT


#: The widest source a page can ever take, in pixels: a picture past this states a size no
#: plate draws (6.3x the a4 content measure of 646 px, 5.2x its 794 px page at 96 dpi), and it
#: is the class ingest's 3 MB decode ceiling leaves unmeasured, because a file that big is
#: always over the ceiling (DK0415).
UNMEASURABLE_MAX_PX = 4096

#: What a source's address says about a picture no cell may print: the writer's face. The alt
#: text is the usual signal and the facts builder drops those (`facts.pictures`); the live day's
#: headshot states no alt at all and says `…/chorus/author_profile_images/…` in its own path,
#: and the cell printed a portrait of a man under a story about a robot dog.
AUTHOR_IMAGE = re.compile(r"author[_/-]?profile|/authors?/|headshots?|byline", re.IGNORECASE)


#: Why an item is not a still: the one fact that failed, as the code the page's `fit` record
#: states (`fit.still_refused`'s `why`). A page that swapped a photograph for type says which
#: refusal it took, because "the cell printed briefs" has several different causes.
Refusal = Literal[
    "source_chrome",
    "no_picture",
    "no_address",
    "missing_file",
    "author_image",
    "void",
    "beacon",
    "unmeasured_past_ceiling",
]


def has_still(item: ItemFacts) -> bool:
    """Whether an item states a still a page may draw: one that will paint something.

    Five facts, and the rule is one sentence: an address that a page can print, a file the
    run did not refuse (`Picture.missing`), a picture the desk measured as having range
    (`picture_quality.too_flat`), one big enough to earn a frame (`is_beacon`, which also
    refuses a letterbox band and a chrome address), and one the pipeline can vouch for
    (`_drawable`). A headshot is not the story's picture (the owner's taste rule, 16 November).

    Every selection path asks this one question, so the cover, a page zone and a desk cell
    cannot disagree about whether a picture paints: Terra's r5 shoot found the frames empty
    on the committed tree because three of these facts were never read, and the owner's
    review found the last one on page 6 (a 12 MB, 7300 px file that painted blank).

    `refusal_of` answers the record's question and this one is its `None`, so the two cannot
    disagree about which fact refused a picture.
    """
    return refusal_of(item) is None


def refusal_of(item: ItemFacts) -> Refusal | None:
    """Why this item's picture is not a still, or None when it is one.

    The same five facts `has_still` reads, in the same order, each answered by name: the first
    that fails is the refusal, so a headshot is never reported as a file the pipeline could not
    measure. Nothing here decides whether to draw; it only names the decision `has_still` took.
    """
    picture = item.picture
    if picture is None:
        # Body edits do not identify the lead; they cannot explain its absence.
        return "no_picture"
    if not picture.url:
        return "no_address"
    if picture.missing:
        return "missing_file"
    if AUTHOR_IMAGE.search(picture.url):
        return "author_image"
    if _too_flat(picture.contrast):
        return "void"
    if is_beacon(picture.url, width=picture.px_w, height=picture.px_h):
        return "beacon"
    return None if _drawable(picture) else "unmeasured_past_ceiling"


def _drawable(picture: Picture) -> bool:
    """Whether the pipeline can vouch for the picture, or its size is one a plate takes.

    A measured picture is one ingest decoded: it stated a sharpness or a contrast, so the
    paper knows it paints. A picture with no stored measurement states only the size its
    page carried, and the paper draws it **unless** that size is past what any page takes:
    those are the files the 3 MB decode ceiling leaves unmeasured, and they paint blank
    (the live day's `GettyImages-2298538124.jpg`, 7300x4867, 12 MB, page 6).
    """
    if picture.sharpness is not None or picture.contrast is not None:
        return True
    return max(picture.px_w or 0, picture.px_h or 0) <= UNMEASURABLE_MAX_PX


def can_dominate(picture: Picture) -> bool:
    """Whether this picture can hold half a page as a spread's dominant photograph.

    A stated width and shape decide it. **An unstated size is not a small picture**: the
    corpus's stored items predate ingest's measurement, and demoting a real story photograph
    to "no cover" for a missing measurement is worse than a picture that has to be cropped. So
    a photograph with no stated size is accepted as dominant, and the caller can say so in its
    reason (`measured: false`).
    """
    if picture.px_w is None or picture.px_h is None:
        return picture.kind == "photograph" and not picture.missing
    if picture.px_w < DOMINANT_MIN_WIDTH_PX:
        return False
    ratio = picture.px_w / picture.px_h if picture.px_h else 0.0
    if not DOMINANT_MIN_ASPECT <= ratio <= DOMINANT_MAX_ASPECT:
        return False
    if picture.contrast is not None and picture.contrast < DOMINANT_MIN_CONTRAST:
        return False
    return picture.sharpness is None or picture.sharpness >= DOMINANT_MIN_SHARPNESS


BAND_RATIO = 8

#: The smallest picture the paper draws. At or below this on either side it is not a
#: picture: a beacon, an avatar, an icon, a widget's frame, or a divider banner that stands
#: for nothing on a sheet of newsprint. Measured against the corpus: every stated size in
#: the 32 to 64 band on the six private days is one of those (19 cases: 40x40 comment and
#: identicon frames, 50x50 face thumbs, 60x60 GitHub avatars, 1456x63 or 1503x65 dividers),
#: and no real photograph states one (`facts/pictures.is_beacon`, DK0402).
MIN_PICTURE_PX = 64

#: The addresses a web page carries to count a reader, not to show them anything. One
#: closed list, matched on the whole address: a path label (`/pixel`, `noscript.gif`,
#: `p.gif`), a well-known analytics host, or a tracking query (`?tr=`).
BEACON_HOSTS = (
    "google-analytics.com",
    "googletagmanager.com",
    "simpleanalyticscdn.com",
    "scorecardresearch.com",
    "quantserve.com",
    "chartbeat.com",
    "doubleclick.net",
    "facebook.com/tr",
)
BEACON_LABELS = (
    "pixel",
    "noscript.gif",
    "hit.png",
    "transparent.gif",
    "spacer.gif",
    "/tr",
    "/collect",
    "/beacon",
    "/hit",
)
BEACON_QUERIES = ("?tr=", "&tr=", "utm_")

#: What a page draws as a mark for something else: an avatar, a logo, an icon, a badge, a
#: placeholder frame for a widget that never loaded (DK0402 measured all of these on the
#: stored bodies: gravatar and GitHub avatars, a site's `.svg` logotype, app-store badges,
#: the comment form's 40x40 "firework-loading" frame with red dots).
FURNITURE_LABELS = (
    "avatar/",
    "/avatar",
    "avatars.",
    "identicon",
    "gravatar",
    "favicon",
    "s2/favicons",
    "logo",
    "logotype",
    "wordmark",
    "badge.svg",
    "/badges/",
    "icons/",
    "/icon-",
    "loading",
    "loader",
    "placeholder",
    "spinner",
    "1x1",
    "blank.gif",
    "b.gif",
    "spacer",
)


def is_beacon(
    url: str | None,
    *,
    width: int | None = None,
    height: int | None = None,
    min_px: int = MIN_PICTURE_PX,
) -> bool:
    """Whether this picture is not a picture: a counter, an icon, an avatar, a placeholder.

    Four facts, and any one of them is enough (DK0377 measured the first on a real day:
    a 1x1 analytics GIF inside a story body, which the proxy refused and the plan still
    drew as an empty box; DK0402 measured the rest on the stored bodies):

    - **A stated size under the minimum.** `min_px` (32 for a card picture, 64 for one
      inside a stored body) on either side is not a picture on a sheet of newsprint. A
      picture that states no size is *not* furniture: the builder never guesses a
      measurement it does not have (`ingest` states one).
    - **An address on the list.** One closed list in this module, matched against the
      whole address, so a path label, an analytics host or a tracking query all count,
      and so does a favicon service, an avatar endpoint, a logotype or a badge.
    - **A 1x1 data URI.** An inline address is never a story's picture, and a 1x1 one is
      the oldest beacon there is.
    """
    if width and height and min(width, height) <= min_px:
        return True
    if width and height and max(width, height) >= min(width, height) * BAND_RATIO:
        return True
    if not isinstance(url, str) or not url.strip():
        return False
    address = url.strip().casefold()
    if address.startswith("data:"):
        # An inline address is measured from its own header: a header we cannot read is a
        # picture the paper cannot cache, resize or route, so it is not a picture here.
        pixels = data_uri_px(address)
        return pixels is None or min(pixels) <= min_px
    if any(host in address for host in BEACON_HOSTS):
        return True
    # A path word is a whole segment ("/tr" is tracking; a video id starting `tr` is not).
    # A file-style label is a substring ("pixel" and "noscript.gif" name a file anywhere).
    segments = {part for part in urlsplit(address).path.casefold().split("/") if part}
    for label in BEACON_LABELS:
        if label.startswith("/") and "." not in label:
            if label.strip("/") in segments:
                return True
        elif label in address:
            return True
    if any(label in address for label in FURNITURE_LABELS):
        return True
    return any(query in address for query in BEACON_QUERIES)


def data_uri_px(uri: str) -> tuple[int, int] | None:
    """The size a `data:` image states in its own header, for PNG and GIF.

    Two formats only, and both read from the first bytes: a PNG's `IHDR` and a GIF's
    logical screen. Anything else, an unreadable body, or a non-base64 payload is `None`.
    """
    header, _, payload = uri.partition(",")
    if not payload or "base64" not in header:
        return None
    try:
        raw = base64.b64decode(payload[:64] + "=" * (-len(payload[:64]) % 4), validate=False)
    except (ValueError, binascii.Error):
        return None
    if raw.startswith(b"\x89PNG\r\n\x1a\n") and len(raw) >= 24:
        return int.from_bytes(raw[16:20], "big"), int.from_bytes(raw[20:24], "big")
    if raw[:6] in (b"GIF87a", b"GIF89a") and len(raw) >= 10:
        return int.from_bytes(raw[6:8], "little"), int.from_bytes(raw[8:10], "little")
    return None
