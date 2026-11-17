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

import base64
import binascii
import re
from fractions import Fraction
from typing import Any
from urllib.parse import unquote, urlsplit

from app.curated.contracts.facts import Picture

from .clean import readable

#: A size a CDN writes into a filename: `_1200x630.jpeg`, `/1200x630/`.
_SIZE_IN_URL = re.compile(r"[_/](\d{2,4})x(\d{2,4})[._/]")

#: YouTube's still for a video, in the 16:9 form it always generates.
_SITE = "https://i.ytimg.com/vi"
_STILL = "mqdefault.jpg"
_STILL_PX = (320, 180)

#: The ratio a still is drawn at, and the one the API's own default states.
SIXTEEN_BY_NINE = Fraction(16, 9)

#: How much longer than wide a picture may be and still be a picture. Every address on the
#: six private days beyond eight times is a section rule or a divider (a 750x10 stripe, a
#: 1503x65 band under a heading, a 1150x36 rule); no photograph on any day reaches 6:1. A
#: band cannot be drawn as a plate, so it is not a picture (DK0402).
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


#: What an alt says when the picture is the person who wrote the piece: a headshot, not a
#: photograph of the story. Measured on live 2026-11-16: an Ars lead printed "Photo of Beth
#: Mole", a 400x400 studio portrait, as the story's own picture (DK0402).
AUTHOR_PORTRAIT = re.compile(
    r"^\s*(?:photo|portrait|headshot|picture|avatar|byline\s+photo)\s+(?:of|by)\b",
    re.IGNORECASE,
)

#: The size tokens a CDN writes into one file's name, so one photograph has many addresses.
_SIZE_TOKEN = re.compile(r"[-_]\d{2,4}x\d{2,4}$|[-_](?:w|h)\d{2,4}$")


#: What an alt says when the picture belongs to the page rather than the story: a rail's
#: listing image, a site logo, an icon, a badge. Measured on live 2026-11-16: the "Most
#: read" rail's picture ("Listing image for first story in Most Read: Vulcan…") survived
#: after its list was dropped, and printed as an unexplained photograph (DK0402).
FURNITURE_ALT = re.compile(
    r"^\s*(?:listing\s+image|image\s+for|logo|icon|avatar|badge)\b",
    re.IGNORECASE,
)


#: What a picture needs to hold half a page as a spread's dominant photograph: wide enough to
#: be drawn across two columns without upscaling, landscape or square, and no softer than this
#: when the file has actually been measured. Measured against the corpus, where a story
#: photograph is 640 to 2048 px wide and a card picture states no size at all (DK0402).
DOMINANT_MIN_WIDTH_PX = 900
DOMINANT_MIN_ASPECT = 0.95
DOMINANT_MAX_ASPECT = 2.4
DOMINANT_MIN_SHARPNESS = 0.35

#: A half page of flat grey is worse than no photograph: a file whose tones barely move is a
#: placeholder, however sharp its compression noise reads (a uniform JPEG measures a
#: Laplacian variance all of its own).
DOMINANT_MIN_CONTRAST = 0.15


def can_dominate(picture: Picture) -> bool:
    """Whether this picture can hold half a page as a spread's dominant photograph.

    Three facts, and the first two are always stated where the source states a size:

    - **width**: `DOMINANT_MIN_WIDTH_PX` or more, so a half page draws it without upscaling;
    - **shape**: landscape or square, within `DOMINANT_MIN_ASPECT` to `DOMINANT_MAX_ASPECT` —
      a portrait cannot fill a half page without a crop that throws the photograph away;
    - **sharpness and contrast**, when the file has been measured: a soft file is not a
      plate, and a flat one is a placeholder. A picture that states neither is not refused
      for it: nothing here guesses a measurement.

    Furniture never reaches this test: `is_beacon` and `is_furniture_alt` refuse a beacon, an
    icon, a logotype, a rail's listing image and a writer's portrait before a picture is kept.
    """
    if picture.px_w is None or picture.px_w < DOMINANT_MIN_WIDTH_PX:
        return False
    if picture.px_h is None:
        return False
    ratio = picture.px_w / picture.px_h if picture.px_h else 0.0
    if not DOMINANT_MIN_ASPECT <= ratio <= DOMINANT_MAX_ASPECT:
        return False
    if picture.contrast is not None and picture.contrast < DOMINANT_MIN_CONTRAST:
        return False
    return picture.sharpness is None or picture.sharpness >= DOMINANT_MIN_SHARPNESS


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


def same_photograph(one: str | None, other: str | None) -> bool:
    """Whether two addresses name one photograph, whatever size each copy states.

    A CDN hands out one file at many sizes by rewriting the name (`…-640x427.jpg` beside
    `…-1152x648.jpg`) or the query (`?w=2400`, `crop=16.6…`). Comparing the path alone is
    not enough: the live lead printed the same Getty frame twice, six hundred pixels apart.
    The size token goes before the comparison; nothing else about the name is touched.
    """
    return _photograph_key(one) == _photograph_key(other) != ""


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
    if any(label in address for label in BEACON_LABELS):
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
    sharpness: Any = None,
    contrast: Any = None,
    focus_x: Any = None,
    focus_y: Any = None,
    colour: Any = None,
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
    measured: dict[str, Any] = {
        "sharpness": _unit(sharpness),
        "contrast": _unit(contrast),
        "focus_x": _unit(focus_x),
        "focus_y": _unit(focus_y),
    }
    kept: dict[str, Any] = {name: value for name, value in measured.items() if value is not None}
    if missing is True:
        kept["missing"] = True
    tint = colour if isinstance(colour, str) and HEX_COLOUR.match(colour) else None
    if tint is not None:
        kept["colour"] = tint
    if pixels is None:
        return Picture(kind=kind, url=url, label=words, **kept)
    return Picture(
        kind=kind,
        url=url,
        px_w=pixels[0],
        px_h=pixels[1],
        aspect=aspect_of(*pixels),
        label=words,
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
    focus = (picture.focus_x if picture.focus_x is not None else 0.5,
             picture.focus_y if picture.focus_y is not None else 0.5)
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
        width=image.get("width"),
        height=image.get("height"),
        sharpness=image.get("sharpness"),
        contrast=image.get("contrast"),
        focus_x=image.get("focus_x"),
        focus_y=image.get("focus_y"),
        colour=image.get("colour"),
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
