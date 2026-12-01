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
from collections.abc import Callable
from fractions import Fraction
from typing import Any, cast, get_args
from urllib.parse import unquote, urlsplit

from pydantic import ValidationError

# The measured predicates and the shape vocabulary live with the contract that states them.
# This module keeps URL-size parsing, crops, lead/card builders and photograph identity.
from app.curated.contracts.blocks import PictureKind
from app.curated.contracts.facts import (
    BodyBlock,
    Picture,
)
from app.curated.contracts.facts import (
    can_dominate as can_dominate,
)
from app.curated.contracts.picture_facts import (
    PictureCapacity,
    PictureFacts,
    PicturePalette,
    PxSource,
    UnmeasuredReason,
    facts_for,
    is_avatar_or_logo,
    of,
    shape_of,
)
from app.curated.contracts.picture_facts import (
    is_beacon as is_beacon,
)
from app.curated.contracts.picture_shape import PictureBand as PictureBand
from app.curated.contracts.picture_shape import PictureShape

from .band import is_band_shape
from .chrome_pictures import (
    classify,
    load_rules,
)
from .chrome_pictures import (
    is_author_portrait as is_author_portrait,
)
from .clean import readable

#: A size a CDN writes into a filename: `_1200x630.jpeg`, `/1200x630/`.
_SIZE_IN_URL = re.compile(r"[_/](\d{2,4})x(\d{2,4})[._/]")

#: YouTube's still for a video, in the 16:9 form it always generates.
_SITE = "https://i.ytimg.com/vi"
_STILL = "mqdefault.jpg"
_STILL_PX = (320, 180)

#: The ratio a still is drawn at, and the one the API's own default states.
SIXTEEN_BY_NINE = Fraction(16, 9)

#: The size tokens a CDN writes into one file's name, so one photograph has many addresses.
_SIZE_TOKEN = re.compile(r"[-_]\d{2,4}x\d{2,4}$|[-_](?:w|h)\d{2,4}$")

#: YouTube's still forms on the host the API states, largest first (`maxresdefault` is 1280x720
#: and `sddefault` 640x480, both 16:9-in-4:3; `mqdefault` is the 320x180 form we keep today).
_YT_STILL = re.compile(
    r"^(?P<base>https?://[^/]*ytimg\.com/vi/[^/]+)/(?P<form>[a-z]+default\.jpg)$"
)
_YT_STILL_FORMS = ("maxresdefault.jpg", "sddefault.jpg", "hqdefault.jpg", "mqdefault.jpg")

#: A CDN's width directive, which the source reads as a request for a size: `…,w_50`, `?w=480`.
#: Only the LAST directive decides the copy the CDN returns (a transform chain applies in order),
#: so a rewrite touches that one and nothing else.
_WIDTH_DIRECTIVE = re.compile(r"(?<![0-9])(?P<key>[?&,](?:w|width)[_=])(?P<width>\d{1,5})(?![0-9])")

#: The width a rewrite asks for: the paper's widest column, so no page ever upscales a picture.
ASK_WIDTH_PX = 1600

#: How many larger addresses one picture may cost a range read each (#2's bounded probe).
MAX_FORM_PROBES = 2


def ask_for_width(url: str | None, want_px: int = ASK_WIDTH_PX) -> str | None:
    """The same address asking its CDN for a larger copy, or `None` when it states no size.

    CNN's lead on heavy-14 is stated **50x50** (`…ps2560x1440.jpg?…c_thumb,g_face,w_50`) while the
    address itself names a 2 560 px original. The source's own directive is the request: raise the
    last width it states and let the file answer. Nothing is invented: a picture whose address
    carries no directive keeps the one address it was given.
    """
    if not isinstance(url, str) or not url.strip():
        return None
    matches = list(_WIDTH_DIRECTIVE.finditer(url))
    if not matches:
        return None
    last = matches[-1]
    stated = int(last.group("width"))
    if stated >= want_px:
        return None
    return url[: last.start("width")] + str(want_px) + url[last.end("width") :]


def larger_forms(url: str | None) -> tuple[str, ...]:
    """The addresses the same source offers at a larger size, most promising first.

    Three families, each named by the address itself: YouTube's still forms on a `ytimg.com` video
    id, AniList's `cover/large` beside its `cover/medium`, and a CDN width directive the source
    will honour when asked for a bigger copy. A family absent from the address states nothing, so
    no address is invented and a probe is a measurement, not a guess.
    """
    if not isinstance(url, str) or not url.strip():
        return ()
    forms: list[str] = []
    still = _YT_STILL.match(url)
    if still is not None:
        held = still.group("form")
        # Only the forms larger than the one we hold: asking for a smaller copy is not an upgrade.
        larger = _YT_STILL_FORMS[: _YT_STILL_FORMS.index(held)] if held in _YT_STILL_FORMS else ()
        forms = [f"{still.group('base')}/{form}" for form in larger]
    elif "/cover/medium/" in url:
        forms = [url.replace("/cover/medium/", "/cover/large/")]
    wider = ask_for_width(url)
    if wider is not None and wider != url:
        forms.append(wider)
    return tuple(forms)


def shape(picture: Picture) -> PictureShape:
    """A picture's shape as its fact states it, else as its numbers give it.

    One classifier lives in the contracts; no layout module measures pixels of its own.
    """
    return shape_of(of(picture).capacity)


#: The kinds a payload or an adapter may state: the closed set the contract draws.
_STATED_KINDS: frozenset[str] = frozenset(get_args(PictureKind))

#: The two optional vocabularies a payload may state about an absent measurement. A PEP 695
#: `type` alias keeps its members behind `__value__`; `get_args` reads the literal itself.
_PX_SOURCES: frozenset[str] = frozenset(get_args(PxSource.__value__))
_UNMEASURED_REASONS: frozenset[str] = frozenset(get_args(UnmeasuredReason.__value__))


def _stored_facts(stored: Any) -> PictureFacts | None:
    """A stored measurement, when this contract can read it whole; else `None` (a miss).

    A newer or older build writes keys this one does not declare (`capacity.px_source`,
    `affordance.unmeasured_reason`), and a corpus overlay is shared between lanes: reading it
    must leave the picture unmeasured, never fail a compose (manager ruling, 1 Dec 2026). A
    partial read is no better than no read — half a measurement from an unknown shape is a guess.
    """
    if not isinstance(stored, dict):
        return None
    try:
        return PictureFacts.model_validate(stored)
    except ValidationError:
        return None


def _kind_word(stated: Any) -> PictureKind | None:
    """A kind a source states, when it names one the contract draws; else `None`.

    A word the contract does not draw is not a kind: the picture then takes the measured
    answer, never a new vocabulary entry invented by a payload.
    """
    word = _text(stated)
    return cast("PictureKind", word) if word in _STATED_KINDS else None


def _frame_box(stated: Any) -> tuple[float, float, float, float] | None:
    """A frame box a payload states, when it is four shares that describe a real rectangle."""
    if not isinstance(stated, (list, tuple)) or len(stated) != 4:
        return None
    try:
        x0, y0, x1, y1 = (float(value) for value in stated)
    except (TypeError, ValueError):
        return None
    if not all(0.0 <= value <= 1.0 for value in (x0, y0, x1, y1)):
        return None
    return (x0, y0, x1, y1) if x1 > x0 and y1 > y0 else None


def _baked(
    stated: Any,
) -> tuple[tuple[float, float, float, float], ...]:
    """The burned-in lettering boxes a payload states: four shares each, in frame order."""
    if not isinstance(stated, (list, tuple)):
        return ()
    boxes = (_frame_box(box) for box in stated)
    return tuple(box for box in boxes if box is not None)


def _enlargement(stated: Any) -> dict[str, Any] | None:
    """An enlargement a payload states, when its sizes are pixels and it beats the original."""
    if not isinstance(stated, dict):
        return None
    px = _pixels(stated.get("px"))
    source = _pixels(stated.get("from"))
    if px is None or source is None:
        return None
    width, height = round(px[2]), round(px[3])
    from_width, from_height = round(source[2]), round(source[3])
    if width <= 0 or height <= 0 or width * height <= from_width * from_height:
        return None
    sharpness = stated.get("sharpness")
    return {
        "px": (width, height),
        "from": (from_width, from_height),
        "sharpness": sharpness if isinstance(sharpness, int | float) else None,
    }


def _pixels(stated: Any) -> tuple[int, int, int, int] | None:
    """Four whole pixel numbers `(0, 0, width, height)`, when a payload states a size this way."""
    if not isinstance(stated, (list, tuple)) or len(stated) != 4:
        return None
    if not all(isinstance(value, int) and not isinstance(value, bool) for value in stated):
        return None
    x0, y0, x1, y1 = stated
    return (x0, y0, x1, y1) if x1 > x0 and y1 > y0 else None


def _subject_box(stated: Any) -> Any:
    """A measured subject, when its box is four shares and its source names one we draw."""
    from app.curated.contracts.picture_facts import PictureSubject

    if not isinstance(stated, dict):
        return None
    source = _text(stated.get("source"))
    if source not in ("subject.region.benchmark", "subject.mask.u2netp"):
        return None
    box = _frame_box(stated.get("box"))
    if box is None:
        return None
    figures = stated.get("figures")
    kept = (
        [figure for figure in figures if isinstance(figure, dict)]
        if isinstance(figures, (list, tuple))
        else []
    )
    # The count is the number of boxes, always: a count a payload states alone is not a count.
    stated = {**stated, "figures": kept, "count": len(kept)}
    try:
        return PictureSubject.model_validate({**stated, "box": box, "source": source})
    except ValueError:
        return None


def _bar_kind(stated: Any) -> Any:
    """Which sides a payload says carried a bar, when it names one the contract draws."""
    word = _text(stated)
    return word if word in ("pillar", "letter", "both") else None


def _px_source(stated: Any) -> PxSource | None:
    """Where a payload says its size came from, when it names a source we draw; else `None`."""
    word = _text(stated)
    return cast("PxSource", word) if word in _PX_SOURCES else None


def _unmeasured_reason(stated: Any) -> UnmeasuredReason | None:
    """Why a payload says it holds no measured number; else `None`, which claims nothing."""
    word = _text(stated)
    return cast("UnmeasuredReason", word) if word in _UNMEASURED_REASONS else None


def kind_of(*, url: str | None, capacity: PictureCapacity) -> PictureKind | None:
    """What the picture is, from the facts alone, or `None` when they cannot say.

    Three kinds are measured, each by a fact the engine already holds and none by a guess:
    an animation by the file's own frame count, an avatar or logotype by the source's own
    name for the file, and a title card by the card rule (`CARD_FLAT`, `CARD_INK_MIN`,
    `CARD_INK_MAX`) that was calibrated on lettering over a flat ground. `photograph` is
    never *inferred* from the absence of marks: a foggy landscape and a chart both measure
    flat. `screenshot` stays unstated until a text measure exists (DESIGN §3 L3).

    A stated kind always wins: this is called only where the payload states none, and
    `video_still` states its own (`video still`).
    """
    if capacity.animated:
        return "animated"
    if is_avatar_or_logo(url):
        return "avatar_or_logo"
    if shape_of(capacity).card:
        return "title_card"
    return None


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
    capacity = of(picture).capacity
    return is_band_shape(capacity.px_w, capacity.px_h)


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


def _best_form(stated: Any, *, own: tuple[int, int] | None) -> tuple[str, tuple[int, int]] | None:
    """The larger address a probe measured, when it is truly larger than the one we hold.

    `best_form` is written by ingest after a range read of a `larger_forms` address, so its size
    is the file's own. A form no larger than the picture we already have is not an upgrade.
    """
    if not isinstance(stated, dict):
        return None
    url = _text(stated.get("url"))
    width, height = stated.get("width"), stated.get("height")
    if not url or not _positive_int(width) or not _positive_int(height):
        return None
    candidate = (cast(int, width), cast(int, height))
    if own is not None and candidate[0] * candidate[1] <= own[0] * own[1]:
        return None
    return url, candidate


def _positive_int(value: Any) -> bool:
    """Whether a payload states a whole positive pixel count (a bool is not a size)."""
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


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
    unmeasured_reason: Any = None,
    px_source: Any = None,
    best_form: Any = None,
    frame: Any = None,
    bars: Any = None,
    caption: Any = None,
    cutline: str | None = None,
    credit_label: Any = None,
    caption_top: Any = None,
    subject: Any = None,
    enlarged: Any = None,
    baked_text: Any = None,
    picture_facts: Any = None,
) -> Picture | None:
    """One picture from its payload, stated at the size the source or its URL gives.

    A decoded payload carries `picture_facts`; an older one carries the flat measurements
    and is lifted into the same record here. The shape is computed once, by the contract's
    one shape rule, and stored with the rest of the capacity.
    """
    if not url:
        return None
    stated = None
    if isinstance(width, int) and isinstance(height, int) and width > 0 and height > 0:
        stated = (width, height)
    pixels = stated or size_in_url(url)
    enlargement = _enlargement(enlarged)
    if enlargement is not None:
        # An enlargement replaces the size the source stated, and its sharpness is the one measured
        # on the crop the poster prints, never the whole file's. A payload whose from-size is not
        # the size the decode measured is not an enlargement we trust.
        decoded = (width, height) if isinstance(width, int) and isinstance(height, int) else None
        if decoded is not None and enlargement["from"] != decoded:
            enlargement = None
        else:
            pixels = enlargement["px"]
            stated = pixels
    # A larger form a probe measured replaces this address. The stored measurements follow it
    # only when they are already about it (one decode runs after the probe, on the address the
    # page will print); otherwise they describe the file we held and are not attached to another.
    best = _best_form(best_form, own=pixels)
    use_facts = isinstance(picture_facts, dict)
    if best is not None:
        kept = _stored_facts(picture_facts)
        if kept is not None:
            stored = kept.capacity
            covers = bool(
                stored.px_w and stored.px_h and stored.px_w * stored.px_h >= best[1][0] * best[1][1]
            )
            use_facts = covers
        else:
            use_facts = False
        url, pixels = best
        stated = pixels
    words = readable(label) if label else None
    attribution = readable(credit) if isinstance(credit, str) and credit.strip() else None
    stated_caption = readable(cutline) if isinstance(cutline, str) and cutline.strip() else None
    tint = colour if isinstance(colour, str) and HEX_COLOUR.match(colour) else None

    facts = _stored_facts(picture_facts) if use_facts else None
    if facts is not None:
        capacity = facts.capacity
        if capacity.shape is None:
            capacity = capacity.model_copy(update={"shape": shape_of(capacity)})
            facts = facts.model_copy(update={"capacity": capacity})
        stated_kind = _kind_word(kind)
        return Picture(
            kind=stated_kind or kind_of(url=url, capacity=capacity),
            url=url,
            label=words,
            credit=attribution,
            caption=stated_caption,
            credit_label=credit_label,
            facts=facts,
        )

    focus_x_value, focus_y_value = _unit(focus_x), _unit(focus_y)
    focus = (
        (focus_x_value, focus_y_value)
        if focus_x_value is not None and focus_y_value is not None
        else None
    )
    capacity = PictureCapacity(
        px_w=pixels[0] if pixels else None,
        px_h=pixels[1] if pixels else None,
        aspect_label=aspect_of(*pixels) if pixels else None,
        focus=focus,
        sharpness=_unit(sharpness) if enlargement is None else _unit(enlargement.get("sharpness")),
        contrast=_unit(contrast),
        ink=_unit(ink),
        flat=_unit(flat),
        edge=_unit(edge),
        frame=_frame_box(frame),
        bars=_bar_kind(bars),
        caption=_unit(caption),
        caption_top=_unit(caption_top),
        subject=_subject_box(subject),
        baked_text=_baked(baked_text),
        enlarged_from=enlargement["from"] if enlargement is not None else None,
        px_source=_px_source(px_source)
        or (
            "enlarged"
            if enlargement is not None
            else "stated"
            if stated
            else "address"
            if pixels
            else None
        ),
    )
    capacity = capacity.model_copy(update={"shape": shape_of(capacity)})
    tones = None
    if isinstance(palette, dict) and all(
        key in palette for key in ("night", "accent", "ink", "chroma")
    ):
        try:
            tones = PicturePalette.model_validate(palette)
        except ValidationError:
            tones = None
    facts = facts_for(
        url=url,
        capacity=capacity,
        palette=tones,
        colour=tint,
        missing=missing is True,
        unmeasured_reason=_unmeasured_reason(unmeasured_reason),
    )
    return Picture(
        kind=_kind_word(kind) or kind_of(url=url, capacity=capacity),
        url=url,
        label=words,
        credit=attribution,
        caption=stated_caption,
        credit_label=credit_label,
        facts=facts,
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
    capacity = of(picture).capacity
    focus = capacity.focus or (0.5, 0.5)
    wide = capacity.px_w or 1
    tall = capacity.px_h or 1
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
    from .body_pictures import lead_words  # `photo_key` lives here, so the split is lazy

    return sized(
        url=_text(image.get("url")),
        **lead_words(image),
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
        unmeasured_reason=image.get("unmeasured_reason"),
        px_source=image.get("px_source"),
        best_form=image.get("best_form"),
        frame=image.get("frame"),
        bars=image.get("bars"),
        caption=image.get("caption"),
        caption_top=image.get("caption_top"),
        subject=image.get("subject"),
        enlarged=image.get("enlarged"),
        baked_text=image.get("baked_text"),
        picture_facts=image.get("picture_facts"),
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
    # The derived form has no payload of its own, so its shape carries no measurement: it is
    # framed as whole, which a 16:9 still drawn at its own aspect satisfies.
    return sized(
        kind="video still",
        url=f"{_SITE}/{video_id}/{_STILL}",
        width=width,
        height=height,
    )


def _is_sixteen_by_nine(picture: Picture) -> bool:
    """Whether the picture the payload stated is already the paper's shape."""
    capacity = of(picture).capacity
    if capacity.px_w is None or capacity.px_h is None or capacity.px_h == 0:
        return False
    return abs(Fraction(capacity.px_w, capacity.px_h) - SIXTEEN_BY_NINE) < Fraction(1, 100)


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
        capacity = of(picture).capacity
        refusal = classify(
            picture, alt=alt_of(picture.url), maker=maker, rules=load_rules()
        ).refusal
        if refusal in ("author_image", "source_chrome", "beacon"):
            continue
        if capacity.px_w is None or capacity.px_w < CARD_MIN_WIDTH_PX:
            continue
        if capacity.px_h is not None and capacity.px_h > capacity.px_w:
            continue
        return index, picture
    return -1, None
