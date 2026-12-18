"""One picture's stated facts from its own bytes: the decode half of `picture_sizes`.

`measure_body` is the pure half of a decode — no network, no allowance, safe in a worker thread.
`picture_sizes` calls it from `_measured`, and the owed slice (`picture_slice`) calls it directly
from bytes it fetched, so a batch of pictures is measured in threads without an event loop each.
"""

from __future__ import annotations

from typing import Any

from app.core.picture_quality import measure
from app.services.picture_passes import DecodePasses


def measure_body(
    picture: dict[str, Any],
    body: bytes,
    *,
    url: str,
    form_url: str | None = None,
    passes: DecodePasses | None = None,
    lead: bool = True,
) -> tuple[dict[str, Any], bool]:
    """One picture's stated facts from its own bytes, and whether it stated any.

    The pure half of a decode: no network, no allowance, safe to run in a worker thread. The
    address's facts are written to the store **after** every pass has spoken, because the store
    is what the page reads: a picture fact stored before the subject, the cut-out and the
    enlargement landed would state the pixels and silently drop what the models measured (measured
    2026-12-17: eight pictures paid four mattes and a page that saw none of them).
    """
    # Imported from the owner at call time: `picture_sizes` imports this module's `measure_body`
    # at import time, so a top-level import back into it would be a cycle for no reason.
    from app.services.picture_passes import _state_subject
    from app.services.picture_sizes import (
        _remember_facts,
        _state_cutout,
        _state_enlargement,
        _state_size,
        facts_payload,
    )

    quality = measure(body) if body else None
    if quality is None:
        # The address answered and holds no readable picture: no bytes, a page where an image
        # should be, or a file Pillow refuses. That is a fact the page must have: a frame that
        # will never fill is worse than the space it takes.
        picture["missing"] = True
        picture["unmeasured_reason"] = "absent"
        return picture, False
    if form_url is not None:
        # The probe's form is the file we measured, so it is the address we hold from here on:
        # the payload states one address and one set of measurements, and they are about each
        # other. This comes BEFORE the passes below because they record the address they read
        # (`_state_cutout` names the plate's source): a plate named against the thumbnail would
        # name a picture the item does not state, and the serving route is then a 404.
        picture["url"] = form_url
        picture.pop("best_form", None)
    picture["sharpness"] = round(quality.sharpness, 3)
    picture["contrast"] = round(quality.contrast, 3)
    picture["focus_x"] = round(quality.focus_x, 3)
    picture["focus_y"] = round(quality.focus_y, 3)
    picture["ink"] = round(quality.ink, 3)
    picture["flat"] = round(quality.flat, 3)
    picture["edge"] = round(quality.edge, 3)
    if quality.colour is not None:
        picture["colour"] = quality.colour
    picture["palette"] = quality.palette
    picture["picture_facts"] = facts_payload(quality, url=url).model_dump(mode="json")
    _state_subject(picture, body, passes.subject if passes is not None else None)
    _state_cutout(picture, body, passes, lead=lead)
    if passes is None or passes.enlarge:
        _state_enlargement(
            picture,
            body,
            passes.subject if passes is not None else None,
            width=quality.px_w,
            height=quality.px_h,
        )
    _state_size(picture, quality, url)
    _remember_facts(picture["picture_facts"], url, body)
    return picture, True
