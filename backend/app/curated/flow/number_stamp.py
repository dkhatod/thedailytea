"""Bind the printed figures the builder did not key to the ledger value each came from.

Split out of `flow/plan.py` (which sat at its recorded budget): the composer's words are
matched to the ledger once per page, and a figure that matches no ledger value stays unkeyed
so the critic's number rule can refuse it instead of silently accepting a stale number.
"""

from __future__ import annotations

import re

from app.curated.contracts.editorial import Ledger, LedgerNumber
from app.curated.contracts.page_plan import PagePlan


def _stamp_numbers(plan: PagePlan, ledger: Ledger) -> PagePlan:
    """Bind every remaining printed figure to the ledger value it came from.

    A primitive that already states its numbers carries them from the builder, so this
    pass leaves it alone: the key came from the value, not from parsing the text. An item's
    keys are only offered to a primitive that names that item; a desk's keys only to its own
    head.
    """
    pages = []
    for page in plan.pages:
        primitives = []
        for primitive in page.primitives:
            if primitive.numbers:
                primitives.append(primitive)
                continue
            text = " ".join(line.text for line in primitive.lines).lower()
            keys = _candidate_keys(ledger, page.role, primitive.item_id, primitive.group_id, text)
            found = [ledger.number(key) for key in keys if _appears(ledger.number(key), text)]
            primitives.append(
                primitive.model_copy(update={"numbers": found}) if found else primitive
            )
        pages.append(page.model_copy(update={"primitives": primitives}))
    return plan.model_copy(update={"pages": pages})


def _candidate_keys(
    ledger: Ledger,
    role: str,
    item_id: str | None,
    group_id: str | None,
    text: str,
) -> list[str]:
    """The keys this primitive may print, in the ledger's own stable order."""
    if (group_id or "").startswith("tail"):
        # A cut label carries its keys from PrintedBody. Text matching must never
        # turn an unkeyed tail into the frame's whole-item figure.
        return []
    keys: list[str] = []
    if role == "cover" and "minutes for" in text:
        keys.append(ledger.sitting.key)
    if item_id:
        keys.extend(
            key
            for key in (f"item.{item_id}.printed", f"item.{item_id}.source", f"item.{item_id}.more")
            if key in ledger.numbers
        )
    if group_id and group_id.startswith("desk:"):
        desk_id = group_id.removeprefix("desk:")
        keys.extend(
            key
            for key in (
                f"desk.{desk_id}.held",
                f"desk.{desk_id}.printed",
                f"desk.{desk_id}.left",
                f"desk.{desk_id}.room",
            )
            if key in ledger.numbers
        )
    elif "min of the sitting" in text:
        keys.extend(key for key in ledger.numbers if key.endswith(".room"))
    keys.extend(
        key
        for key in ("edition.read", "edition.watch", "edition.listen", "edition.items")
        if key in ledger.numbers
    )
    return list(dict.fromkeys(keys))


def _appears(value: LedgerNumber, text: str) -> bool:
    """Whether this value prints in this line, with the context its key requires."""
    token = value.display()
    if not token or token not in text:
        return False
    if not re.search(rf"(?<![0-9.]){re.escape(token)}(?![0-9.])", text):
        return False
    if value.key == ledger_sitting_key(text):
        return True
    if value.unit == "minutes" and "min" not in text:
        return False
    key = value.key
    if key in ("edition.read", "edition.watch", "edition.listen") and not any(
        word in text
        for word in ("min to read now", "min to watch later", "min to listen later", "to read")
    ):
        return False
    if key.endswith(".more") and "more" not in text:
        return False
    if key.endswith(".source") and "min" not in text:
        return False
    if key.endswith(".printed"):
        if key.startswith("desk."):
            if "min" not in text or not any(
                word in text for word in ("stories", "briefs", "features")
            ):
                return False
        elif "min read" not in text:
            return False
    if key.endswith(".room") and "min of the sitting" not in text:
        return False
    if key.endswith((".held", ".left", ".features", ".rundown", ".items")):
        return any(
            word in text for word in ("stories", "briefs", "features", "items", "more", "desks")
        )
    return True


def ledger_sitting_key(text: str) -> str:
    """The sitting is spelled on the cover; its numeric value still names its key."""
    return "edition.sitting" if "minutes for" in text else ""
