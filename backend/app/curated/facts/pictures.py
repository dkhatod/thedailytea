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
from fractions import Fraction
from typing import Any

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
    if pixels is None:
        return Picture(kind=kind, url=url, label=words)
    return Picture(
        kind=kind,
        url=url,
        px_w=pixels[0],
        px_h=pixels[1],
        aspect=aspect_of(*pixels),
        label=words,
    )


def lead_picture(payload: Any) -> Picture | None:
    """The item's lead picture: `payload.image`, sized as far as it is stated."""
    if not isinstance(payload, dict):
        return None
    image = payload.get("image")
    if not isinstance(image, dict):
        return None
    return sized(url=_text(image.get("url")), width=image.get("width"), height=image.get("height"))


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
