"""One hash for the material a plan was cut from: its content, and nothing about the pass.

A page height is a fact about *a material printed on a sheet*. The sheet is stated by the page's
`PageIdentity` and the box; the material is stated here. Those two can move independently, and one
of them did (Q61): a block edited in memory kept its index, the plan and the DOM were untouched, so
every page still matched — and the browser's heights were filed under material nobody had drawn.
The plan now records the digest of the material it was cut from, and a pass that composes another
material refuses that plan's pages instead of filing them.

**It covers** everything the material says: the material's own name and schema, each item's id,
title, deck, byline, kind, source and picture, and every body row in source order with its kind
and its content (text, list items, picture URL). It is `sha256` over canonical JSON — sorted keys,
no insignificant whitespace — so a reformatted file is the same material. A field added to the
material later is covered without a change here, which is the point: a projection would cover the
fields its author remembered, and the one it forgot is exactly the one that would move a height.

**It does not cover**, deliberately, because each of these has its own hash or its own refusal:

* the **plan** — the DOM records `plan_sha256`, and a second digest over the same file would be
  two authors for one fact;
* the **geometry** — the plan states its own `geometry`, and a page cut in another box is refused
  on that field, not on this one;
* the **surface** — `probe-dom.mjs` records `surface_sha256`;
* the **measured inputs**, block heights and picture shapes — they have their own stores and
  derivations, and folding them in would make this hash move while the material stood still.

No clock and no file path: the same material read from a freeze directory or from a fixture
hashes the same. That is what lets both ends of the seam compute it and agree.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from typing import Any


def material_sha256(material: Mapping[str, Any]) -> str:
    """The digest of one material: `sha256` over its canonical JSON.

    `default=str` keeps a value the caller happened to leave in the material from raising here.
    The digest then states that value by its text, which is still a statement about this material
    rather than a guess about it — and a digest that raises is a refusal nobody can read.
    """
    canonical = json.dumps(
        material, sort_keys=True, separators=(",", ":"), ensure_ascii=True, default=str
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
