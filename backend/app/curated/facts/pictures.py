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
(`i.ytimg.com/vi/<id>/<form>.jpg`).

A still states its **renditions**: every form YouTube offers for the video, with the pixels the
source documents for each and the content box a 4:3 form carries, smallest first (ADR-0116
amendment 01). The flow prints the smallest form whose pixels hold the printed box, so a large
plate gets `sddefault`/`maxresdefault`, a thumbnail gets `mqdefault`, and a form that is regularly
absent (`sddefault`, `maxresdefault`) is only asked for when the box needs it. A payload that
already states a 16:9 thumbnail, or the source's own list of sizes, is kept exactly as stated — a
derivation never overwrites a fact.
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
    PictureSubject,
    PxSource,
    UnmeasuredReason,
    aspect_label_of,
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
from app.curated.contracts.renditions import forms_for

from .band_shape import is_band_shape
from .chrome_pictures import (
    classify,
    load_rules,
)
from .chrome_pictures import (
    is_author_portrait as is_author_portrait,
)
from .clean import readable

# The crop law (BRIEF-SC1): one module, one responsibility. Its box is `safe_crop`, so a caller
# that has always imported `facts.pictures.safe_crop` keeps its path and its answer.
from .picture_crop import Crop as Crop
from .picture_crop import crop_of as crop_of
from .picture_crop import safe_crop as safe_crop
from .picture_crop import subject_trust as subject_trust

# The sizes a picture is offered at are one responsibility and live in their own module; a caller
# that has always imported them here keeps its path (`services/picture_sizes.py`).
from .picture_sizes import ASK_WIDTH_PX as ASK_WIDTH_PX
from .picture_sizes import MAX_FORM_PROBES as MAX_FORM_PROBES
from .picture_sizes import ask_for_width as ask_for_width
from .picture_sizes import larger_forms as larger_forms
from .picture_sizes import stated_renditions

#: A size a CDN writes into a filename: `_1200x630.jpeg`, `/1200x630/`.
_SIZE_IN_URL = re.compile(r"[_/](\d{2,4})x(\d{2,4})[._/]")

#: The size tokens a CDN writes into one file's name, so one photograph has many addresses.
_SIZE_TOKEN = re.compile(r"[-_]\d{2,4}x\d{2,4}$|[-_](?:w|h)\d{2,4}$")

#: The form every video carries, on the host the API states; its size and the ladder above it are
#: the rendition table's (`contracts/rendition_rules.json`, row `youtube-still`).
STILL_SITE = "https://i.ytimg.com/vi"
STILL_FORM = "mqdefault.jpg"

#: The ratio a still is drawn at, and the one the API's own default states.
SIXTEEN_BY_NINE = Fraction(16, 9)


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


#: The subject sources the contract states, read from its own closed set: a new measure (the
#: matte pass's `subject.mask.matte`) adds one vocabulary entry and this gate follows it, so the
#: list is written once and a second copy can never disagree with the contract.
_SUBJECT_SOURCES = frozenset(get_args(PictureSubject.model_fields["source"].annotation))


def _subject_box(stated: Any) -> Any:
    """A measured subject, when its box is four shares and its source names one we draw."""
    if not isinstance(stated, dict):
        return None
    source = _text(stated.get("source"))
    if source not in _SUBJECT_SOURCES:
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
    return aspect_label_of(width, height)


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
    renditions: Any = None,
    forms_absent: Any = None,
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
    # The sizes this picture is offered at: the source's own list when the payload states one (the
    # API's `snippet.thumbnails`), else the ladder the host's rule row publishes for this address
    # (ADR-0121: a new host is a row of `contracts/rendition_rules.json`, never an engine line).
    offered = stated_renditions(renditions) or forms_for(url)
    # A form ingest asked for and got nothing back is not offered: the page never prints a file
    # that is not there. The dropped forms stay on the record, at the pixels the ladder states for
    # them, so the plan can say which one fell out (`rendition.fallback {from, to, status}`, D187).
    absent_urls = {one for one in (forms_absent or ()) if isinstance(one, str)}
    absent = tuple(one for one in offered if one.url in absent_urls)
    ladder = tuple(one for one in offered if one.url not in absent_urls)
    if facts is not None:
        capacity = facts.capacity
        if capacity.shape is None:
            capacity = capacity.model_copy(update={"shape": shape_of(capacity)})
            facts = facts.model_copy(update={"capacity": capacity})
        if ladder or absent:
            facts = facts.model_copy(update={"renditions": ladder, "absent": absent})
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
        renditions=ladder,
        absent=absent,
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
        renditions=image.get("renditions"),
        forms_absent=image.get("forms_absent"),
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
    """A video's still, with every size YouTube offers for it.

    `payload.image` is usually the API's `hqdefault` (480x360, letterboxed). It is kept when it is
    already 16:9 and rebuilt from the video id when it is not, so the picture the page holds is
    always the 16:9 shape. Either way its `renditions` state every form the source offers, so the
    flow prints the smallest one whose pixels hold the box it is given (ADR-0116 amendment 01):
    a source's own list (the plugin writes the API's `snippet.thumbnails`) wins, and a still that
    states none keeps the four documented forms at the video id its address already names.
    """
    image = lead_picture(payload)
    stated = image.facts.picture_sizes if image is not None else ()
    if image is not None and _is_sixteen_by_nine(image):
        return image.model_copy(
            update={
                "kind": "video still",
                "facts": image.facts.model_copy(
                    update={"renditions": stated or forms_for(image.url)}
                ),
            }
        )
    video_id = _text(video.get("id")) if isinstance(video, dict) else None
    if video_id is None:
        return image.model_copy(update={"kind": "video still"}) if image is not None else None
    url = f"{_still_base(image, video_id)}/{STILL_FORM}"
    ladder = forms_for(url)
    width, height = (ladder[0].w_px, ladder[0].h_px) if ladder else (320, 180)
    rebuilt = sized(
        kind="video still",
        url=url,
        width=width,
        height=height,
        # The stated sizes and the sizes that fell out are one ladder: `sized` drops the absent
        # ones and keeps them for the reason (D187), so the plate that fell back can say why.
        renditions=((*stated, *image.facts.absent) if image is not None and stated else ladder),
        forms_absent=tuple(one.url for one in image.facts.absent) if image is not None else (),
    )
    pillar = _pillar_of(image)
    if pillar is None or rebuilt is None:  # `sized` refuses only an empty url; this one is set
        return rebuilt
    facts = rebuilt.facts
    capacity = facts.capacity.model_copy(update={"frame": pillar, "bars": "pillar"})
    return rebuilt.model_copy(update={"facts": facts.model_copy(update={"capacity": capacity})})


def _pillar_of(image: Picture | None) -> tuple[float, float, float, float] | None:
    """The pillar a measured still states, as it stands in the 16:9 form the page rebuilds.

    A short is portrait inside its video, so the pillar belongs to the video and not to the file.
    `hqdefault` is 4:3 with the 16:9 frame letterboxed inside it, so its columns are a share of a
    narrower frame: they are rescaled about the centre to the 16:9 width, and the rows are the
    whole frame. A still measured without a pillar offers none.
    """
    if image is None:
        return None
    capacity = of(image).capacity
    if capacity.frame is None or capacity.bars not in ("pillar", "both"):
        return None
    x0, _y0, x1, _y1 = capacity.frame
    if capacity.px_w and capacity.px_h and capacity.px_w / capacity.px_h < 16 / 9 - 0.05:
        scale = (capacity.px_w / capacity.px_h) / (16 / 9)
        x0, x1 = 0.5 + (x0 - 0.5) * scale, 0.5 + (x1 - 0.5) * scale
    return (round(x0, 3), 0.0, round(x1, 3), 1.0)


def _still_base(image: Picture | None, video_id: str | None) -> str:
    """The host and path a video's still lives under: the payload's host, the video's own id.

    One base for one picture: the picture's address, its rendition ladder and the forms ingest
    recorded as absent must name the same host, or a fallback would point at another address's
    file. The payload states `https://i2.ytimg.com/vi/<id>/hqdefault.jpg`; a still rebuilt at 16:9
    is the same id on the same host.

    The id is the video's, not the one the payload's address happens to spell: a payload whose
    still names another file (a channel's placeholder art, a stale id) would otherwise rebuild a
    16:9 address that is not this video's still — and would carry that file's own words, such as
    `placeholder`, into the page's picture where the furniture rule refuses it.
    """
    still = image.url if image is not None and isinstance(image.url, str) else None
    if still is not None and "/vi/" in still:
        host = still.rsplit("/vi/", 1)[0]
        return f"{host}/vi/{video_id}" if video_id else still.rsplit("/", 1)[0]
    return f"{STILL_SITE}/vi/{video_id}" if video_id else STILL_SITE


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
        if refusal in ("author_image", "source_chrome", "promotional_mark", "beacon"):
            continue
        if capacity.px_w is None or capacity.px_w < CARD_MIN_WIDTH_PX:
            continue
        if capacity.px_h is not None and capacity.px_h > capacity.px_w:
            continue
        return index, picture
    return -1, None
