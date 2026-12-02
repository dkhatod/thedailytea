"""The one measured fact family a placed picture carries.

Every department reads this record: the facts builder states it, the flow draws from it,
the critic judges it and the reader sees its consequences. It holds one answer per fact,
so a shape, a hue or a refusal cannot have two authorities that disagree.

The measured predicates live here, beside the types they judge. The facts layer's JSON
rules name only the source-chrome cases; the measured cases are pure arithmetic over the
same capacity numbers, so a hand-built fact and a decoded one obey one rule.
"""

from __future__ import annotations

import base64
import binascii
import re
from fractions import Fraction
from typing import TYPE_CHECKING, Annotated, Literal, cast

from pydantic import Field, model_validator

from .common import CuratedModel, HexColour, Px
from .picture_shape import PictureBand, PictureShape, band_of

if TYPE_CHECKING:
    from .blocks import Picture

#: A shape as the source presents it, width to height, either side up to five digits.
ASPECT = r"^\d{1,5}:\d{1,5}$"

#: A share of a frame, from 0 to 1.
type Share = Annotated[float, Field(ge=0.0, le=1.0)]

#: A box in normalised frame coordinates, `(x0, y0, x1, y1)`, from the top left.
type Box = tuple[Share, Share, Share, Share]

#: A closed set. A ranker or a form never invents a reason to drop a picture.
type PictureRefusal = Literal[
    "no_picture",
    "no_address",
    "missing_file",
    "author_image",
    "source_chrome",
    "beacon",
    "void",
    "unmeasured_past_ceiling",
]

#: Why a picture states no measured number. A budget is not a fact about a file, and the
#: page must be able to tell "we chose not to read it" from "the address holds nothing":
#: `refused` is a cost decision (the byte ceiling, the run's allowance), `skipped` is an
#: address already read this run, and `absent` is the file itself. Closed, like a refusal.
type UnmeasuredReason = Literal["refused", "skipped", "absent"]

#: Where a pixel size came from, in the order of trust: the decoded file, its header, the
#: address's own size token, or the payload's claim. A header size is a fact about the file
#: at a range read's price; a claim is only what a source says.
type PxSource = Literal["decoded", "header", "address", "stated", "enlarged"]

#: The contrast below which a decoded frame paints nothing. Ingest uses the same number.
VOID_CONTRAST_AT = 0.28

#: The largest picture a page takes. A bigger file is one the 3 MB decode ceiling leaves
#: unmeasured, and an unmeasured frame past this size paints blank (DK0415).
UNMEASURABLE_MAX_PX = 4096

#: The smallest picture a body draws. Measured on the corpus: every stated size in the
#: 32-64 band on the six private days was chrome, and no real photograph stated one.
MIN_PICTURE_PX = 64

#: The `whole` rule's thresholds (DK0471), measured once at ingest on a 200 px copy:
#: lettering, a chart, a screenshot and cover art are ink on still ground; a photograph is
#: neither. A picture missing any of the three is unmeasured, and a frame then treats it as
#: whole: never crop what the engine cannot see.
WHOLE_INK = 0.20
WHOLE_EDGE = 0.12
WHOLE_FLAT = 0.35
CARD_FLAT = 0.55
CARD_INK_MIN = 0.03
CARD_INK_MAX = 0.25

#: The chrome labels that name a picture's own kind, not merely its chrome. A subset of
#: `FURNITURE_LABELS` (one rule, read narrowly): a logotype, an avatar and a favicon are
#: pictures of an identity, and the page may name them as such. A test keeps this a subset.
AVATAR_OR_LOGO_LABELS = (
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
)

#: Addresses that count readers or stand in for a picture that never loaded.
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
AUTHOR_IMAGE = re.compile(r"author[_/-]?profile|/authors?/|headshots?|byline", re.IGNORECASE)


def author_image(url: str | None) -> bool:
    """Whether the address names the writer's own face, the page's most common chrome."""
    return isinstance(url, str) and AUTHOR_IMAGE.search(url) is not None


def is_avatar_or_logo(url: str | None) -> bool:
    """Whether the address names an identity, not a picture: an avatar, a logotype, a favicon.

    The source's own name for the file is the measure, so nothing is guessed from a square
    shape: a 400 x 400 photograph is a photograph. The writer's headshot counts: it is the
    writer's identity mark, and the same address rule (`AUTHOR_IMAGE`) already refuses it.
    """
    if not isinstance(url, str) or not url.strip():
        return False
    address = url.strip().casefold()
    if author_image(url):
        return True
    return any(label in address for label in AVATAR_OR_LOGO_LABELS)


class PictureRendition(CuratedModel):
    """One size a source offers this picture at, like a `srcset` entry (ADR-0116 amendment 01).

    A source that states several files for one picture (`snippet.thumbnails`, a CDN's size
    ladder) states them here, smallest first, with the pixels the source claims for each. The
    flow prints the smallest one that holds the box it is given.

    `content_box` is the picture's own rectangle inside a file that carries bars: YouTube's
    `hqdefault` is 480x360 with the 16:9 frame letterboxed between 45 px bands. A rendition
    that states none is the picture's own edge (`type_ground.frame_share`).
    """

    url: str = Field(min_length=1)
    w_px: Px
    h_px: Px
    content_box: Box | None = Field(
        default=None,
        description=(
            "The content's own box inside the file, `(x0, y0, x1, y1)` as shares. None: the "
            "file's edges are the picture's edges."
        ),
    )

    @property
    def content_px(self) -> tuple[int, int]:
        """The pixels the picture itself occupies: the content box inside the file."""
        x0, y0, x1, y1 = self.content_box or (0.0, 0.0, 1.0, 1.0)
        return max(1, round(self.w_px * (x1 - x0))), max(1, round(self.h_px * (y1 - y0)))


class PictureQuietCell(CuratedModel):
    """One cell of the coarse quiet map: fine detail and mean lightness, from the 64 px copy."""

    edge: Share
    L: Share


class PictureQuietRegion(CuratedModel):
    """The largest quiet rectangle: where type can stand, measured.

    `share` and `box` say where it is. `luma` is its mean OKLCH lightness, and the two contrasts
    are its worst case against the house paper and the house ink (WCAG ratios, at the region's
    own 1st and 99th luminance percentiles), so a page picks a light or dark ink without decoding
    the picture. The three numbers are additive and optional: an older stored fact states the box
    alone, and a consumer that needs them re-measures or waits for the next decode.
    """

    share: Share
    box: Box
    luma: Share | None = Field(default=None, description="The region's mean OKLCH lightness.")
    contrast_light: float | None = Field(
        default=None, ge=1.0, description="Paper ink on the region: the WCAG ratio, worst case."
    )
    contrast_dark: float | None = Field(
        default=None, ge=1.0, description="Light ink on the region: the WCAG ratio, worst case."
    )


class PictureFigure(CuratedModel):
    """One figure in a picture: its own box and its share of the frame.

    A cover can hold two characters and the salient-object model answers one; the mask's components
    are what the fact states, so a crop keeps the union whole, or the dominant whole and a second
    figure never cut mid-body.
    """

    box: Box
    coverage: Share


class PictureSubject(CuratedModel):
    """Where the subject is: its box, its share of the frame, and the mask it came from.

    Measured once at ingest by a local saliency model (`core/subject_mask.py`, ADR-0094 amendment
    03), or by the matting model that cuts the picture (`core/matte.py`, amendment 07), which
    states the same record from a full-resolution alpha. The poster puts the numeral and the title
    behind the figure and a scrim around it, and a crop keeps the box whole; all three read these
    facts. `source` is a closed set, so a later detector adds one vocabulary entry, not a new field.
    """

    box: Box
    source: Literal["subject.region.benchmark", "subject.mask.u2netp", "subject.mask.matte"]
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    #: The share of the frame the subject covers. A wide, empty frame states a small one.
    coverage: Share | None = Field(default=None)
    #: The mask itself, small: `MASK_COLUMNS` wide, PNG, base64. A shape to draw behind, not a
    #: cut-out.
    mask: str | None = Field(default=None, max_length=4096)
    #: The separate figures, largest first. Empty is a payload from before the plural fact; a page
    #: then reads `box` alone, which is the union of what was measured.
    figures: tuple[PictureFigure, ...] = Field(default_factory=tuple, max_length=8)
    #: How many figures were stated. A count is what a route row compares (one figure is a poster,
    #: four are a crowd); the boxes are read in code, by the crop.
    count: int | None = Field(default=None, ge=0, le=8)


class PaletteCluster(CuratedModel):
    """One quantised colour of the whole frame, in OKLCH and as the printer's hex."""

    hex: HexColour
    share: Share
    L: Share
    C: float = Field(ge=0.0)
    H: float = Field(ge=0.0, lt=360.0)


class PicturePalette(CuratedModel):
    """The picture's own tones: the four printed colours unchanged, plus measured clusters.

    `night`, `accent`, `ink` and `chroma` are the round-3 look's HLS-derived values. Their
    bytes do not move when the new facts land. `key_hue` and the clusters are OKLCH: a hue
    comparison across the two wheels must convert first.
    """

    night: HexColour
    accent: HexColour
    ink: HexColour
    chroma: float = Field(ge=0.0, le=1.0)
    #: The two tones a page may print from this frame (ADR-0113 §1): the vivid swatch as
    #: printed and the same hue walked down until it clears 4.5:1 on the house paper. Absent
    #: when no swatch votes (a monochrome frame, or one whose only large colour is sky).
    vivid: HexColour | None = None
    deep: HexColour | None = None
    vivid_source: HexColour | None = None
    vivid_share: Share | None = None
    vivid_hue: float | None = Field(default=None, ge=0.0, lt=360.0)
    #: The share of the frame that is not the picture's colour: a white sweep a page may
    #: multiply onto the paper, and a sky the accent rule refuses to read as the work's own.
    white_share: Share | None = None
    sky_share: Share | None = None
    key_hue: float | None = Field(default=None, ge=0.0, lt=360.0)
    darkest_saturated: PaletteCluster | None = None
    clusters: tuple[PaletteCluster, ...] = Field(default_factory=tuple, max_length=8)


class PictureCapacity(CuratedModel):
    """What the picture can hold: pixels, shape, focus and the quiet map from one decode."""

    px_w: Px | None = None
    px_h: Px | None = None
    aspect_label: str | None = Field(default=None, pattern=ASPECT)
    shape: PictureShape | None = None
    focus: tuple[Share, Share] | None = None
    sharpness: float | None = Field(default=None, ge=0.0, le=1.0)
    contrast: float | None = Field(default=None, ge=0.0, le=1.0)
    ink: float | None = Field(default=None, ge=0.0, le=1.0)
    flat: float | None = Field(default=None, ge=0.0, le=1.0)
    edge: float | None = Field(default=None, ge=0.0, le=1.0)
    #: The share of the frame whose OKLCH lightness is under 0.35. Not `ink`, which counts
    #: near-extreme *grey* tones and cannot describe the loudness of a coloured page.
    value_weight: float | None = Field(default=None, ge=0.0, le=1.0)
    #: 36 row-major cells of a 6x6 grid over the 64 px copy.
    quiet_cells: tuple[PictureQuietCell, ...] = Field(default_factory=tuple, max_length=36)
    quiet_region: PictureQuietRegion | None = None
    #: No current source measures a subject. The slot stays typed for a later benchmark.
    subject: PictureSubject | None = None
    #: Whether the file itself animates (more than one frame), measured from its header by
    #: the decode. Additive and optional, so no `SCHEMA_VERSION` bump: ADR-0094 amendment
    #: 01's rule for optional fields. `None` is a payload an older decode measured.
    animated: bool | None = Field(
        default=None,
        description=(
            "Whether the file holds more than one frame. `None`: not measured, which is "
            "never the same answer as `False`."
        ),
    )
    #: The picture's own rectangle inside the file, normalised: a pillarboxed short is portrait
    #: inside a 16:9 frame, and a letterboxed clip has bands top and bottom. `None` is a file whose
    #: shape is the picture's shape.
    frame: Box | None = Field(
        default=None,
        description=(
            "The content's own box, `(x0, y0, x1, y1)` as shares. A crop and an aspect are taken "
            "from it; the file's own edges are not the picture's."
        ),
    )
    #: Which sides carried a bar, when any did. Closed, so a page can state the reason.
    bars: Literal["pillar", "letter", "both"] | None = Field(
        default=None,
        description=(
            "The sides a bar was measured on: the blurred copy either side, or black bands."
        ),
    )
    #: The share of the frame's own height that carries burned-in lettering at its foot.
    caption: Share | None = Field(
        default=None,
        description=(
            "Burned-in captions: the share of the frame's height that reads as one band of text. "
            "A page crops it away or frames the picture as an object; it does not print it under "
            "its own headline."
        ),
    )
    #: Where the burned-in caption band starts, as a share of the frame's height. The share above
    #: says how tall it is; this says where a crop must keep its margin.
    caption_top: Share | None = Field(
        default=None,
        description=(
            "The caption band's top edge, a share of the frame's height. A crop keeps a margin "
            "above it; a share alone rounds a line of text away."
        ),
    )
    #: The size an enlargement started from, when `px_source` is `enlarged`: a page can print the
    #: number it really had, and a critic can tell a 460 px cover from a 1840 px one.
    enlarged_from: tuple[Px, Px] | None = Field(
        default=None,
        description="The width and height the enlargement started from, in pixels.",
    )
    #: Where `px_w`/`px_h` came from. `None` is a hand-built fact that states no source.
    px_source: PxSource | None = Field(
        default=None,
        description=(
            "The trust behind the pixel size: the decoded file, its header, the address's "
            "size token, or the payload's claim."
        ),
    )
    #: The boxes that carry burned-in lettering (a drawn title, a logo, a caption), top to bottom.
    #: Additive and optional (`TEXT_MAX_BOXES` at most): an older decode states none.
    baked_text: tuple[Box, ...] = Field(
        default_factory=tuple,
        max_length=8,
        description=(
            "Burned-in lettering's boxes. A crop keeps clear of them; a title card may not print "
            "beside its own head. Empty: no lettering measured, never 'none exists'."
        ),
    )


class PictureAffordance(CuratedModel):
    """Whether the picture paints, the first structured rule that refused it, and why not.

    `unmeasured_reason` is additive and optional, so no `SCHEMA_VERSION` bump (ADR-0094
    amendment 01's rule). It says why a picture states no numbers, never that it is broken:
    a picture refused by a cost decision is not a missing file, and the critic may print the
    difference.
    """

    usable_work_art: bool
    refusal: PictureRefusal | None
    measured: bool
    unmeasured_reason: UnmeasuredReason | None = None


#: Why a picture offers no cut-out, when it offers none. Closed, so a page states the difference.
type CutoutAbsent = Literal[
    "small_size",
    "over_budget",
    "model_absent",
    "no_subject",
    "not_eligible",
]


class PictureCutout(CuratedModel):
    """A matting model's alpha cut-out of this picture: the offer ADR-0122's break-out prints.

    One offer, not two competing ones (owner, D214): `url` is the derived store's served
    reference (`/cutouts/<digest>.webp`), `model` names the matting model that cut it, `kind`
    what the cut is for (`portrait`, `object`, `general`), and `holds_px` the widest size the
    cut edge prints clean at — the matte's own measured fact (MK1). A cut-out never prints above
    its hold: the composer refuses with `clip.mask_too_small {holds_px, need_px}`. Additive and
    optional, so no `SCHEMA_VERSION` bump (ADR-0094 amendment 01's rule).
    """

    url: str = Field(min_length=1, description="The derived store's served reference.")
    model: str = Field(min_length=1, description="The matting model that cut the figure.")
    kind: Literal["portrait", "object", "general"] = "general"
    px_w: int = Field(gt=0, description="The cut-out file's own width.")
    px_h: int = Field(gt=0, description="The cut-out file's own height.")
    holds_px: int | None = Field(
        default=None,
        ge=1,
        description=(
            "The widest print size the cut edge holds, measured from its edge quality. Absent: "
            "the file holds at its own `px_w` (never above 1:1)."
        ),
    )


class PictureFacts(CuratedModel):
    """Everything a department may ask of one picture, measured once at ingest."""

    capacity: PictureCapacity = Field(default_factory=PictureCapacity)
    palette: PicturePalette | None = None
    colour: HexColour | None = None
    affordance: PictureAffordance
    #: The sizes the source states for this picture, smallest first (ADR-0116 amendment 01).
    #: Additive and optional, so no `SCHEMA_VERSION` bump (ADR-0094 amendment 01's rule): a
    #: payload stored before a source stated its sizes offers the one file it names.
    renditions: tuple[PictureRendition, ...] = Field(
        default_factory=tuple,
        max_length=12,
        description=(
            "Every file this picture is offered at, smallest first. Empty: the picture states "
            "one file and no size ladder."
        ),
    )
    #: The sizes the source publishes but answered nothing for, as ingest measured them. They are
    #: not offered (the page never prints a file that is not there) and they are kept so the plan
    #: can state the fallback: `rendition.fallback {from, to, status}` (D187). Additive and
    #: optional, so no `SCHEMA_VERSION` bump (ADR-0094 amendment 01's rule).
    absent: tuple[PictureRendition, ...] = Field(
        default_factory=tuple,
        max_length=12,
        description=(
            "Sizes the source names but the file is gone (a header read stated no size). Kept "
            "for the fallback reason; never printed."
        ),
    )
    #: The matting model's cut-out of this picture, when a producer cut one (MK1, ADR-0122
    #: item 9). Additive and optional, so no `SCHEMA_VERSION` bump.
    cutout: PictureCutout | None = None
    #: Why no cut-out was offered, when one was not: the producer's own closed reason, so a page
    #: and the colophon can print the difference between "too small to win one" and "no model on
    #: this machine". Never stated beside an offer.
    cutout_absent: CutoutAbsent | None = None

    @model_validator(mode="after")
    def _a_cutout_and_its_absence_are_exclusive(self) -> PictureFacts:
        """An offer and the reason there is none cannot both be true."""
        if self.cutout is not None and self.cutout_absent is not None:
            raise ValueError("a picture states a cut-out or why it has none, never both")
        return self


def of(picture: Picture) -> PictureFacts:
    """The one accessor every caller uses; a picture has no second fact record."""
    return picture.facts


def too_flat(contrast: float | None) -> bool:
    """Whether a measured contrast says the frame is a void."""
    return contrast is not None and contrast < VOID_CONTRAST_AT


def aspect_label_of(width: int, height: int) -> str:
    """A shape as the contract states it: `width:height`, reduced to whole numbers.

    One rule for both layers that must name a shape: the facts builder (from the file it reads)
    and the flow (from the rendition it prints, ADR-0116 amendment 01).
    """
    ratio = Fraction(width, height)
    return f"{ratio.numerator}:{ratio.denominator}"


def data_uri_px(uri: str) -> tuple[int, int] | None:
    """The size an inline PNG or GIF states in its own header, or `None`."""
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


def is_beacon(
    url: str | None,
    *,
    width: int | None = None,
    height: int | None = None,
    min_px: int = MIN_PICTURE_PX,
) -> bool:
    """Whether this picture is chrome: a counter, an icon, an avatar, a frame that never loaded."""
    if width and height and min(width, height) <= min_px:
        return True
    if band_of(width, height) is PictureBand.STRIP:
        return True
    if not isinstance(url, str) or not url.strip():
        return False
    address = url.strip().casefold()
    if address.startswith("data:"):
        pixels = data_uri_px(address)
        return pixels is None or min(pixels) <= min_px
    if any(host in address for host in BEACON_HOSTS):
        return True
    segments = {part for part in re.split(r"[/?]", address) if part}
    for label in BEACON_LABELS:
        if label.startswith("/") and "." not in label:
            if label.strip("/") in segments:
                return True
        elif label in address:
            return True
    if any(label in address for label in FURNITURE_LABELS):
        return True
    return any(query in address for query in BEACON_QUERIES)


def shape_of(capacity: PictureCapacity) -> PictureShape:
    """The one shape verdict, computed from a capacity when no shape was stated.

    The facts builder stores it once; this reader answers for a hand-built fact or an older
    record, so no layout module measures pixels of its own.
    """
    if capacity.shape is not None:
        return capacity.shape
    width, height = _frame_size(capacity)
    stated = bool(width and height and width > 0 and height > 0)
    aspect = width / height if stated and width and height else None
    numbers = (capacity.ink, capacity.flat, capacity.edge)
    if any(value is None for value in numbers):
        return PictureShape(
            band=band_of(width, height),
            whole=False,
            stated=stated,
            aspect=aspect,
            unmeasured=True,
        )
    ink, flat, edge = (cast(float, value) for value in numbers)
    whole = ink >= WHOLE_INK or (edge >= WHOLE_EDGE and flat >= WHOLE_FLAT)
    card = flat >= CARD_FLAT and CARD_INK_MIN <= ink <= CARD_INK_MAX
    return PictureShape(
        band=band_of(width, height),
        whole=whole,
        card=card,
        stated=stated,
        aspect=aspect,
        unmeasured=False,
    )


def content_size(capacity: PictureCapacity) -> tuple[int | None, int | None]:
    """The content's pixel size: the file's own size, trimmed to the frame box a decode measured.

    A 320x180 file that is a pillarboxed short holds a 100x180 portrait: the paper's aspect, its
    band, its crop and the rung it earns all come from the frame, never from the file's edges.
    """
    return _frame_size(capacity)


def _frame_size(capacity: PictureCapacity) -> tuple[int | None, int | None]:
    """The content's pixel size; `content_size` is the reader the size ladder calls."""
    width, height = capacity.px_w, capacity.px_h
    if capacity.frame is None or not width or not height:
        return width, height
    x0, y0, x1, y1 = capacity.frame
    if x1 <= x0 or y1 <= y0:
        return width, height
    return max(1, round(width * (x1 - x0))), max(1, round(height * (y1 - y0)))


def _drawable(capacity: PictureCapacity) -> bool:
    """Whether a decode vouched for the picture, or its stated size is one a page takes."""
    if capacity.sharpness is not None or capacity.contrast is not None:
        return True
    return max(capacity.px_w or 0, capacity.px_h or 0) <= UNMEASURABLE_MAX_PX


def measured_refusal(
    *,
    url: str | None,
    capacity: PictureCapacity,
    missing: bool = False,
    min_px: int = MIN_PICTURE_PX,
) -> PictureRefusal | None:
    """The first measured rule that refuses this picture, in decision order."""
    if not url:
        return "no_address"
    if missing:
        return "missing_file"
    if capacity.px_w is None or capacity.px_h is None:
        # A picture nobody measured is absent to the editor, the rungs and the
        # composer. The alternative is a page planned around a box that never fills.
        return "missing_file"
    if too_flat(capacity.contrast):
        return "void"
    if is_beacon(url, width=capacity.px_w, height=capacity.px_h, min_px=min_px):
        return "beacon"
    return None if _drawable(capacity) else "unmeasured_past_ceiling"


def address_refusal(url: str | None) -> PictureRefusal | None:
    """The one address-only chrome rule, stated at the boundary for a hand-built fact.

    The JSON rules repeat it as data for the classifier; both name the same closed code, so a
    picture built from a URL alone and one built by ingest give the same first refusal.
    """
    return "author_image" if author_image(url) else None


def facts_for(
    *,
    url: str | None = None,
    capacity: PictureCapacity | None = None,
    palette: PicturePalette | None = None,
    colour: HexColour | None = None,
    missing: bool = False,
    refusal: PictureRefusal | None = None,
    measured: bool | None = None,
    unmeasured_reason: UnmeasuredReason | None = None,
    min_px: int = MIN_PICTURE_PX,
    renditions: tuple[PictureRendition, ...] = (),
    absent: tuple[PictureRendition, ...] = (),
) -> PictureFacts:
    """State one `PictureFacts` from its parts; the measured first failure wins if unset.

    A source-chrome refusal from the JSON rules wins over a measured one: a headshot must be
    reported as a headshot, never as a broken file (`classify` decides that order).

    `unmeasured_reason` is stated only where the picture states no size: a measured picture
    has nothing to explain, and a reason without an absence would be a second truth.
    """
    facts_capacity = capacity or PictureCapacity()
    found = (
        refusal
        or address_refusal(url)
        or measured_refusal(url=url, capacity=facts_capacity, missing=missing, min_px=min_px)
    )
    is_measured = (
        measured
        if measured is not None
        else facts_capacity.sharpness is not None or facts_capacity.contrast is not None
    )
    reason = unmeasured_reason if facts_capacity.px_w is None else None
    return PictureFacts(
        capacity=facts_capacity,
        palette=palette,
        colour=colour,
        renditions=renditions,
        absent=absent,
        affordance=PictureAffordance(
            usable_work_art=found is None,
            refusal=found,
            measured=is_measured,
            unmeasured_reason=reason,
        ),
    )


def unmeasured() -> PictureFacts:
    """The facts of a stated address nobody has measured yet."""
    return facts_for()


def with_refusal(facts: PictureFacts, refusal: PictureRefusal | None) -> PictureFacts:
    """The same facts, with one recorded chrome refusal."""
    return facts.model_copy(
        update={
            "affordance": PictureAffordance(
                usable_work_art=refusal is None,
                refusal=refusal or facts.affordance.refusal,
                measured=facts.affordance.measured,
            )
        }
    )


from .plates import src_key as src_key  # noqa: E402  (a reader's path, one owner)
