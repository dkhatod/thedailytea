"""The sizes one picture is offered at: the ladder its source states, and its larger addresses.

A picture is regularly published at several sizes of one shot. Two shapes of that ladder live
here, and they are one responsibility — what other files the same photograph can be had as:

- **a still's documented forms.** YouTube documents one size per form at the video id the address
  already names (`i.ytimg.com/vi/<id>/<form>.jpg`), and two of the four carry the 16:9 picture
  letterboxed inside a 4:3 file. A rendition states that content box, so a page prints the picture
  and never the bars (ADR-0116 amendment 01).
- **a larger address the same source offers.** AniList's `cover/large` beside `cover/medium`, and
  a CDN width directive the source will honour when asked for a bigger copy (`ask_for_width`).
  A family absent from the address states nothing, so no address is invented and a probe is a
  measurement, not a guess.

The facts builder and the flow read these; the plugin states its own list and never imports this
module (the plugin boundary: the SDK only).
"""

from __future__ import annotations

import re
from typing import Any

from pydantic import ValidationError

from app.curated.contracts.picture_facts import PictureRendition

#: YouTube's still for a video, in the form every video carries, and its pixels.
STILL_SITE = "https://i.ytimg.com/vi"
STILL_FORM = "mqdefault.jpg"
STILL_PX = (320, 180)

#: YouTube's still forms, **smallest first**, with the pixels YouTube documents for each and the
#: content box a 4:3 form carries: `hqdefault` (480x360) and `sddefault` (640x480) hold the 16:9
#: picture between two 45 px bands of a 360-high file, so a page prints the content box.
YT_STILL_RENDITIONS: tuple[tuple[str, int, int, tuple | None], ...] = (
    ("mqdefault.jpg", 320, 180, None),
    ("hqdefault.jpg", 480, 360, (0.0, 0.125, 1.0, 0.875)),
    ("sddefault.jpg", 640, 480, (0.0, 0.125, 1.0, 0.875)),
    ("maxresdefault.jpg", 1280, 720, None),
)

#: YouTube's still forms on the host the API states, largest first — the order a probe asks in.
YT_STILL = re.compile(r"^(?P<base>https?://[^/]*ytimg\.com/vi/[^/]+)/(?P<form>[a-z]+default\.jpg)$")
YT_STILL_FORMS = tuple(form for form, *_ in reversed(YT_STILL_RENDITIONS))

#: A CDN's width directive, which the source reads as a request for a size: `…,w_50`, `?w=480`.
#: Only the LAST directive decides the copy the CDN returns (a transform chain applies in order),
#: so a rewrite touches that one and nothing else.
_WIDTH_DIRECTIVE = re.compile(r"(?<![0-9])(?P<key>[?&,](?:w|width)[_=])(?P<width>\d{1,5})(?![0-9])")

#: The width a rewrite asks for: the paper's widest column, so no page ever upscales a picture.
ASK_WIDTH_PX = 1600

#: How many larger addresses one picture may cost a range read each (the bounded probe).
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
    still = YT_STILL.match(url)
    if still is not None:
        held = still.group("form")
        # Only the forms larger than the one we hold: asking for a smaller copy is not an upgrade.
        larger = YT_STILL_FORMS[: YT_STILL_FORMS.index(held)] if held in YT_STILL_FORMS else ()
        forms = [f"{still.group('base')}/{form}" for form in larger]
    elif "/cover/medium/" in url:
        forms = [url.replace("/cover/medium/", "/cover/large/")]
    wider = ask_for_width(url)
    if wider is not None and wider != url:
        forms.append(wider)
    return tuple(forms)


def still_renditions(still: str | None) -> tuple[PictureRendition, ...]:
    """The four forms YouTube documents for a still, at the video id the address names.

    YouTube documents one size per form (`YT_STILL_RENDITIONS`) and every video id carries the
    four addresses, so a payload that states one size still tells us the ladder. A form that turns
    out absent is the warm step's report (`scripts/edition_reel/warm.mjs`), never a silent smaller
    file: an address this function does not hold states no rendition at all.
    """
    match = YT_STILL.match(still) if isinstance(still, str) else None
    if match is None:
        return ()
    return tuple(
        PictureRendition(
            url=f"{match.group('base')}/{form}",
            w_px=width,
            h_px=height,
            content_box=box,
        )
        for form, width, height, box in YT_STILL_RENDITIONS
    )


def stated_renditions(stated: Any) -> tuple[PictureRendition, ...]:
    """The sizes a payload states, in the contract's shape; one bad entry states none of them."""
    if not isinstance(stated, list | tuple):
        return ()
    kept: list[PictureRendition] = []
    for one in stated:
        try:
            kept.append(PictureRendition.model_validate(one))
        except ValidationError:
            continue
    return tuple(kept)


__all__ = [
    "ASK_WIDTH_PX",
    "MAX_FORM_PROBES",
    "STILL_FORM",
    "STILL_PX",
    "STILL_SITE",
    "YT_STILL_FORMS",
    "YT_STILL_RENDITIONS",
    "ask_for_width",
    "larger_forms",
    "stated_renditions",
    "still_renditions",
]
