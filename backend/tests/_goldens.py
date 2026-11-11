"""The plan goldens: what an edition prints, pinned by digest.

ADR-0071's build row 7 asks for "critic terms + goldens — the loop". This is that set, started by
accident and kept on purpose: the six digests below were taken at `1bd07a9`, **before** `Page.item`
existed, so they pin the paper as it printed rather than a shape someone wrote down afterwards.

A golden is a claim about a *whole plan*: a page count, a head, a row, a device, a reason. One row
moved changes the digest, which is the property a refactor needs and a page count cannot give.

`ONE_ITEM` is the regression net for the multi-item loop (TASK-DK0291): a material with one item
must keep printing exactly this. Four-item material gets its own digests, taken once, when the loop
is the behaviour rather than the change under test.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from typing import Any

#: One item's plan, per snapshot and shape, before the edition could print more than one.
ONE_ITEM: Mapping[tuple[str, str], str] = {
    ("long-read", "a4"): "d1563f11d1f16f06",
    ("long-read", "phone"): "2086b92dff88d382",
    ("image-heavy", "a4"): "b1454d2cdf1f14a9",
    ("image-heavy", "phone"): "cc837ae802c3e897",
    ("sparse", "a4"): "eeb7723ec1922c13",
    ("sparse", "phone"): "73fd6466de372699",
}


def digest(plan: Mapping[str, Any]) -> str:
    """The plan's digest: everything it says, key order irrelevant."""
    return hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()[:16]
