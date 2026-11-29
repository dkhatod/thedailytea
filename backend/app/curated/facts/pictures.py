"""The pictures a payload states, and the size it states them at.

Rule (plan §4, item 6 of the step-3 brief): a picture's pixel size is a fact
**only where the payload or its URL states one**, and a picture with no stated
size keeps none. Measured on the store (15 Nov 2026):

| source | lead picture stated | size stated |
|---|---|---|
| substack | 18,241 | 16,549 in the CDN path (`_1200x630.jpeg`) |
| youtube | 281 | 281 (`width`/`height` on the API thumbnail) |
| anilist | 205 | 0 |
| rss | 17 | 0 |

A **video still** is the one picture whose shape the source gets wrong for the
paper: YouTube's API states `hqdefault.jpg`, which is 480x360 with the 16:9 frame
letterboxed inside it, so a plate drawn at that ratio carries two black bands.
The 16:9 forms are built from the video id the payload states
(`i.ytimg.com/vi/<id>/<form>.jpg`). `mqdefault.jpg` is the form YouTube always
generates (320x180); `sddefault` and `maxresdefault` are larger and are regularly
absent, so the builder does not state them. A payload that already states a 16:9
thumbnail is kept exactly as stated — a derivation never overwrites a fact.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable
from fractions import Fraction
from typing import Any
from urllib.parse import unquote, urlsplit

# The beacon predicates live with the contract that states the picture
# (`contracts/facts.py`, beside `can_dominate`): flow reads them from there, and this
# module re-imports them so its own builders refuse what cannot paint (`build`, `body`).
from app.curated.contracts.facts import (  # noqa: F401  (re-exported for the facts layer)  # noqa: F401 - re-exported for the facts' callers
    AUTHOR_IMAGE,
    BEACON_HOSTS,
    BEACON_LABELS,
    BEACON_QUERIES,
    DOMINANT_MAX_ASPECT,
    DOMINANT_MIN_ASPECT,
    DOMINANT_MIN_CONTRAST,
    DOMINANT_MIN_SHARPNESS,
    DOMINANT_MIN_WIDTH_PX,
    FURNITURE_LABELS,
    MIN_PICTURE_PX,
    BodyBlock,
    Picture,
    PictureBand,
    PictureShape,
    band_of,
    can_dominate,
    data_uri_px,
    is_beacon,
)

from .band import is_band_shape
from .clean import readable

#: A size a CDN writes into a filename: `_1200x630.jpeg`, `/1200x630/`.
_SIZE_IN_URL = re.compile(r"[_/](\d{2,4})x(\d{2,4})[._/]")

#: YouTube's still for a video, in the 16:9 form it always generates.
_SITE = "https://i.ytimg.com/vi"
_STILL = "mqdefault.jpg"
_STILL_PX = (320, 180)

#: The ratio a still is drawn at, and the one the API's own default states.
SIXTEEN_BY_NINE = Fraction(16, 9)

#: What an alt says when the picture is the person who wrote the piece: a headshot, not a
#: photograph of the story. Measured on live 2026-11-16: an Ars lead printed "Photo of Beth
#: Mole", a 400x400 studio portrait, as the story's own picture (DK0402).
AUTHOR_PORTRAIT = re.compile(
    r"^\s*(?:photo|portrait|headshot|picture|avatar|byline\s+photo)\s+(?:of|by)\b",
    re.IGNORECASE,
)

#: The size tokens a CDN writes into one file's name, so one photograph has many addresses.
_SIZE_TOKEN = re.compile(r"[-_]\d{2,4}x\d{2,4}$|[-_](?:w|h)\d{2,4}$")

#: The `whole` rule's three thresholds (DK0471), measured once at ingest on a 200 px copy:
#: lettering, a chart, a screenshot and cover art are ink on still ground; a photograph is
#: neither. A picture missing any of the three is unmeasured, and a frame then treats it as
#: whole: never crop what the engine cannot see.
WHOLE_INK = 0.20
WHOLE_EDGE = 0.12
WHOLE_FLAT = 0.35

#: Fronts8's text-on-colour card: sparse ink on a flat ground, measured once like `whole`.
CARD_FLAT = 0.55
CARD_INK_MIN = 0.03
CARD_INK_MAX = 0.25


def _shape(width: int | None, height: int | None, ink: Any, flat: Any, edge: Any) -> PictureShape:
    """The one shape fact, from a pixel size and the three measured numbers.

    Pure, so the facts layer can compute it once while it builds, and a `Picture` built
    elsewhere (a test, an older record) can still be read without a second convention.
    """
    stated = bool(width and height and width > 0 and height > 0)
    aspect = width / height if stated and width and height else None
    numbers = (_unit(ink), _unit(flat), _unit(edge))
    if any(value is None for value in numbers):
        return PictureShape(
            band=band_of(width, height),
            whole=False,
            stated=stated,
            aspect=aspect,
            unmeasured=True,
        )
    ink_value, flat_value, edge_value = numbers
    whole = bool(
        ink_value is not None
        and flat_value is not None
        and edge_value is not None
        and (ink_value >= WHOLE_INK or (edge_value >= WHOLE_EDGE and flat_value >= WHOLE_FLAT))
    )
    card = bool(
        ink_value is not None
        and flat_value is not None
        and flat_value >= CARD_FLAT
        and CARD_INK_MIN <= ink_value <= CARD_INK_MAX
    )
    return PictureShape(
        band=band_of(width, height),
        whole=whole,
        card=card,
        stated=stated,
        aspect=aspect,
        unmeasured=False,
    )


def shape(picture: Picture) -> PictureShape:
    """A picture's shape as its fact states it, else as its numbers give it.

    The facts builder stores `Picture.shape` once (`sized`, `video_still`); this reads it,
    and only computes when a caller hands a `Picture` built before the field existed. No
    layout module calls this with pixels of its own: it asks the fact.
    """
    if picture.shape is not None:
        return picture.shape
    return _shape(picture.px_w, picture.px_h, picture.ink, picture.flat, picture.edge)


#: What an alt says when the picture belongs to the page rather than the story: a rail's
#: listing image, a site logo, an icon, a badge. Measured on live 2026-11-16: the "Most
#: read" rail's picture ("Listing image for first story in Most Read: Vulcan…") survived
#: after its list was dropped, and printed as an unexplained photograph (DK0402).
FURNITURE_ALT = re.compile(
    r"^\s*(?:listing\s+image|image\s+for|logo|icon|avatar|badge)\b",
    re.IGNORECASE,
)


def is_author_portrait(label: str | None) -> bool:
    """Whether a picture's own alt says it is the writer's face."""
    return bool(label and AUTHOR_PORTRAIT.match(label))


def is_furniture_alt(label: str | None) -> bool:
    """Whether a picture's own alt says it is the page's furniture, not the story's picture.

    A writer's headshot is the case the live day measured; a rail's listing image is the
    second, and both say what they are in the alt text the source wrote.
    """
    if not isinstance(label, str) or not label.strip():
        return False
    return is_author_portrait(label) or FURNITURE_ALT.match(label) is not None


#: An account picture named as one by the source (`…-avatar.png`).
AVATAR_FILE = re.compile(r"[-_]avatar\.(?:png|jpe?g|webp|gif)$", re.IGNORECASE)

#: A staff portrait named as one by the publisher (`STEVIE_BONIFIELD_BLURPLE.jpg`).
STAFF_PORTRAIT_FILE = re.compile(r"/[A-Z][A-Z0-9_]*BLURPLE\.(?:jpe?g|png|webp)$")


def _square(picture: Picture) -> bool:
    return picture.px_w is not None and picture.px_h is not None and picture.px_w == picture.px_h


def _name_key(value: str) -> str:
    """A byline as a reader sees it, whatever apostrophe the publisher typed."""
    apostrophes = str.maketrans("\u2018\u2019\u02bc", "'''")
    folded = unicodedata.normalize("NFKC", value).translate(apostrophes)
    return " ".join(folded.casefold().split())


def is_source_chrome_picture(
    picture: Picture | None, *, alt: str | None = None, maker: str | None = None
) -> bool:
    """Whether a source's own frame or mark is being offered as the story's picture.

    A destructive refusal needs evidence that the image is furniture. A portrait matches
    its owner's name in its alt and a known author-image path or staff-portrait filename.
    An avatar says "avatar" in its file name and is square. A video host and thumbnail path
    do not describe the image's content, so a video still keeps its place. A photograph also
    keeps its place when the source gave it no alt at all.
    """
    if picture is None or not picture.url:
        return False
    parts = urlsplit(picture.url.strip())
    path = unquote(parts.path)
    named_person = bool(alt and maker and _name_key(alt) == _name_key(maker))
    if named_person and (
        AUTHOR_IMAGE.search(picture.url) is not None or STAFF_PORTRAIT_FILE.search(path) is not None
    ):
        return True
    return AVATAR_FILE.search(path) is not None and _square(picture)


def same_photograph(one: str | None, other: str | None) -> bool:
    """Whether two addresses name one photograph, whatever size each copy states.

    A CDN hands out one file at many sizes by rewriting the name (`…-640x427.jpg` beside
    `…-1152x648.jpg`) or the query (`?w=2400`, `crop=16.6…`). Comparing the path alone is
    not enough: the live lead printed the same Getty frame twice, six hundred pixels apart.
    The size token goes before the comparison; nothing else about the name is touched.
    """
    return _photograph_key(one) == _photograph_key(other) != ""


def photo_key(address: str | None) -> str:
    """The identity `same_photograph` compares, exposed for the pool's per-source counts."""
    return _photograph_key(address)


def is_divider_band(picture: Picture | None) -> bool:
    """Whether a picture is a divider strip, not a photograph.

    Only a stated extreme shape decides it. A small square icon stays a beacon, and an
    unsized picture is never guessed to be a band: the same two facts the contract
    states in `is_beacon`, read here so the author's break can be recorded as one.
    """
    if picture is None:
        return False
    return is_band_shape(picture.px_w, picture.px_h)


def _photograph_key(address: str | None) -> str:
    if not isinstance(address, str) or not address.strip():
        return ""
    parts = urlsplit(address.strip())
    path = unquote(parts.path)
    stem, dot, suffix = path.rpartition(".")
    if dot:
        path = f"{_SIZE_TOKEN.sub('', stem)}.{suffix}"
    return f"{parts.netloc.casefold()}/{path.strip('/')}"


def aspect_of(width: int, height: int) -> str:
    """A shape as the contract states it: `width:height`, reduced to whole numbers."""
    ratio = Fraction(width, height)
    return f"{ratio.numerator}:{ratio.denominator}"


def size_in_url(url: str | None) -> tuple[int, int] | None:
    """The pixel size a CDN wrote into its own filename, when it wrote one."""
    if not url:
        return None
    match = _SIZE_IN_URL.search(url)
    if match is None:
        return None
    width, height = int(match.group(1)), int(match.group(2))
    if width <= 0 or height <= 0:
        return None
    return width, height


def sized(
    *,
    kind: Any = None,
    url: str | None = None,
    width: Any = None,
    height: Any = None,
    label: str | None = None,
    credit: Any = None,
    sharpness: Any = None,
    contrast: Any = None,
    focus_x: Any = None,
    focus_y: Any = None,
    colour: Any = None,
    palette: Any = None,
    ink: Any = None,
    flat: Any = None,
    edge: Any = None,
    missing: Any = False,
) -> Picture | None:
    """A picture from a URL, sized by its stated pixels or else by its own filename.

    `label` is the placeholder's own words (a picture the paper could not draw), so it
    goes through the same character sanitiser as every other text (`clean.readable`).
    """
    if not url:
        return None
    stated = None
    if isinstance(width, int) and isinstance(height, int) and width > 0 and height > 0:
        stated = (width, height)
    pixels = stated or size_in_url(url)
    words = readable(label) if label else None
    attribution = readable(credit) if isinstance(credit, str) and credit.strip() else None
    measured: dict[str, Any] = {
        "sharpness": _unit(sharpness),
        "contrast": _unit(contrast),
        "focus_x": _unit(focus_x),
        "focus_y": _unit(focus_y),
        "ink": _unit(ink),
        "flat": _unit(flat),
        "edge": _unit(edge),
    }
    kept: dict[str, Any] = {name: value for name, value in measured.items() if value is not None}
    if attribution:
        kept["credit"] = attribution
    if missing is True:
        kept["missing"] = True
    tint = colour if isinstance(colour, str) and HEX_COLOUR.match(colour) else None
    if tint is not None:
        kept["colour"] = tint
    if isinstance(palette, dict) and all(
        key in palette for key in ("night", "accent", "ink", "chroma")
    ):
        kept["palette"] = palette
    width_px, height_px = pixels if pixels is not None else (None, None)
    measured_shape = _shape(
        width_px, height_px, kept.get("ink"), kept.get("flat"), kept.get("edge")
    )
    if pixels is None:
        return Picture(kind=kind, url=url, label=words, shape=measured_shape, **kept)
    return Picture(
        kind=kind,
        url=url,
        px_w=pixels[0],
        px_h=pixels[1],
        aspect=aspect_of(*pixels),
        label=words,
        shape=measured_shape,
        **kept,
    )


#: An edition colour as the contract states it: six hex digits behind a hash.
HEX_COLOUR = re.compile(r"^#[0-9a-fA-F]{6}$")


def _unit(value: Any) -> float | None:
    """A measurement stated from 0 to 1, or `None` when the source states nothing usable."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return min(1.0, max(0.0, float(value)))


def safe_crop(picture: Picture, aspect: float) -> tuple[float, float, float, float]:
    """The crop box of a target aspect that keeps a picture's subject: `(x0, y0, x1, y1)`.

    Fractions of the frame, so the answer is the same whatever the file's size. The box is
    the largest of the target shape that fits, slid as far towards the subject as the frame
    allows without leaving it — and never placed where it would cut the subject out. A
    picture that states no focus is cropped about its centre: nothing here invents a
    subject, and a centred crop is the honest default.
    """
    focus = (
        picture.focus_x if picture.focus_x is not None else 0.5,
        picture.focus_y if picture.focus_y is not None else 0.5,
    )
    wide = picture.px_w if picture.px_w else 1
    tall = picture.px_h if picture.px_h else 1
    frame_aspect = wide / tall if tall else 1.0
    if aspect <= 0 or frame_aspect <= 0:
        return (0.0, 0.0, 1.0, 1.0)
    if aspect >= frame_aspect:
        # A wider box: full width, a band of the height.
        height = frame_aspect / aspect
        y0 = _edge(focus[1] - height / 2, height)
        return (0.0, y0, 1.0, y0 + height)
    width = aspect / frame_aspect
    x0 = _edge(focus[0] - width / 2, width)
    return (x0, 0.0, x0 + width, 1.0)


def _edge(start: float, size: float) -> float:
    """A box's start, slid inside the frame rather than through its edge."""
    return min(max(0.0, start), max(0.0, 1.0 - size))


def lead_picture(payload: Any) -> Picture | None:
    """The item's lead picture: `payload.image`, sized as far as it is stated."""
    if not isinstance(payload, dict):
        return None
    image = payload.get("image")
    if not isinstance(image, dict):
        return None
    return sized(
        url=_text(image.get("url")),
        credit=_text(image.get("credit")),
        width=image.get("width"),
        height=image.get("height"),
        sharpness=image.get("sharpness"),
        contrast=image.get("contrast"),
        focus_x=image.get("focus_x"),
        focus_y=image.get("focus_y"),
        colour=image.get("colour"),
        palette=image.get("palette"),
        ink=image.get("ink"),
        flat=image.get("flat"),
        edge=image.get("edge"),
        missing=image.get("missing"),
    )


def video_still(payload: Any, video: Any) -> Picture | None:
    """A video's still, in the 16:9 form the paper can draw.

    `payload.image` is the API's `hqdefault` (480x360, letterboxed). It is kept
    when it is already 16:9 and rebuilt from the video id when it is not.
    """
    image = lead_picture(payload)
    if image is not None and _is_sixteen_by_nine(image):
        return image.model_copy(update={"kind": "video still"})
    video_id = _text(video.get("id")) if isinstance(video, dict) else None
    if video_id is None:
        return image.model_copy(update={"kind": "video still"}) if image is not None else None
    width, height = _STILL_PX
    return Picture(
        kind="video still",
        url=f"{_SITE}/{video_id}/{_STILL}",
        px_w=width,
        px_h=height,
        aspect=aspect_of(width, height),
        # The derived form has no payload of its own, so its shape carries no numbers: it is
        # framed as whole, which a 16:9 still drawn at its own aspect satisfies.
        shape=_shape(width, height, None, None, None),
    )


def _is_sixteen_by_nine(picture: Picture) -> bool:
    """Whether the picture the payload stated is already the paper's shape."""
    if picture.px_w is None or picture.px_h is None or picture.px_h == 0:
        return False
    return abs(Fraction(picture.px_w, picture.px_h) - SIXTEEN_BY_NINE) < Fraction(1, 100)


def _text(value: object) -> str | None:
    """A non-empty string, or `None` — a payload's whitespace is not a value."""
    if isinstance(value, str) and value.strip():
        return value
    return None


#: The narrowest a picture can be and still stand as an item's own card: a card is drawn a
#: column wide, and a photograph smaller than this is a thumbnail the page made for a list.
CARD_MIN_WIDTH_PX = 300


def card_picture(
    blocks: list[BodyBlock], alt_of: Callable[[str], str | None], *, maker: str | None = None
) -> tuple[int, Picture | None]:
    """The body's first photograph that can stand as the item's card, with its index.

    A card picture that is furniture (the writer's face, a rail's listing image, a video's
    branded thumbnail) is refused here, and the story usually still has its own photograph
    inside the body. That one is promoted — the same photograph the writer put in the
    article, printed once above the copy. It must pass the same junk rules, be landscape or
    square (a card is a column wide, not a portrait), and state at least
    `CARD_MIN_WIDTH_PX` wide; nobody guesses a measurement, so an unsized picture cannot be
    promoted. `(-1, None)` when nothing qualifies.
    """
    for index, block in enumerate(blocks):
        picture = block.picture if block.kind == "image" else None
        if picture is None or not picture.url:
            continue
        if is_beacon(picture.url, width=picture.px_w, height=picture.px_h):
            continue
        if is_furniture_alt(alt_of(picture.url)):
            continue
        if is_source_chrome_picture(picture, alt=alt_of(picture.url), maker=maker):
            continue
        if picture.px_w is None or picture.px_w < CARD_MIN_WIDTH_PX:
            continue
        if picture.px_h is not None and picture.px_h > picture.px_w:
            continue
        return index, picture
    return -1, None
