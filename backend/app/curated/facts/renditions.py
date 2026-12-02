"""The sizes one picture is offered at, read from the host rule table (ADR-0121, D164).

The table itself is `contracts/renditions.py` + `contracts/rendition_rules.json`: a host states its
sizes as data. This module is the facts layer's two uses of it — the ladder a picture is stated at,
and the larger addresses a probe may ask for — so the facts builder never learns a host's name.
"""

from __future__ import annotations

import re
from typing import Any

from pydantic import ValidationError

from app.curated.contracts.picture_facts import PictureRendition
from app.curated.contracts.renditions import forms_for

#: A CDN's width directive, which the source reads as a request for a size: `…,w_50`, `?w=480`.
#: Only the LAST directive decides the copy the CDN returns (a transform chain applies in order),
#: so a rewrite touches that one and nothing else.
_WIDTH_DIRECTIVE = re.compile(r"(?<![0-9])(?P<key>[?&,](?:w|width)[_=])(?P<width>\d{1,5})(?![0-9])")

#: The width a probe asks for: the paper's widest column, so a probe measures a copy no page
#: prints smaller than.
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

    The published ladder a host states in the address (the rule table), then a CDN width directive
    the source will honour when asked for a bigger copy. A host absent from the table states
    nothing, so no address is invented and a probe is a measurement, not a guess.
    """
    if not isinstance(url, str) or not url.strip():
        return ()
    ladder = forms_for(url)
    held = next((one for one in ladder if one.url == url), None)
    forms = [one.url for one in reversed(ladder) if held is None or one.w_px > held.w_px]
    wider = ask_for_width(url)
    if wider is not None and wider != url:
        forms.append(wider)
    return tuple(forms)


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
    "ask_for_width",
    "larger_forms",
    "stated_renditions",
]
