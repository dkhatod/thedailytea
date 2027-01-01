"""The page plan around the pages: what drew them, in what colour, in what order.

A page plan carries resolved values, so the reader loads no style (§2.10): the palette
is the colours, the provenance names the engine and every contract's version, and the
reading order is the document order a screen reader follows (§2.9).
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass

from app.curated.contracts.common import (
    SCHEMA_VERSION,
)
from app.curated.contracts.editorial import Ledger, LedgerNumber
from app.curated.contracts.faces import HOUSE_SCOPE, face_cut
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import (
    FrameBox,
    NativeFace,
    Page,
    PagePlan,
    PrimitiveRef,
    Provenance,
)

# The palette's one resolution lives with the contracts, because the judge re-reads it
# (`contracts/palette.py`); the flow keeps the import path its own callers already use.
from app.curated.contracts.palette import (  # noqa: F401 - re-exported for existing callers
    MUTED_STRENGTH,
    RULE_SHARES,
    muted_ink,
    palette,
    palette_for_look,
    rule_slots,
)
from app.curated.contracts.style import Frame, Style
from app.curated.typeset.native_face import KANA, native_face

from .picture_binding import require_proven_pictures

#: Which engine drew the plan, so an edition can be drawn again by the same one (§2.10).
ENGINE = "curated"
ENGINE_VERSION = "1"


@dataclass(frozen=True)
class Edition:
    """What the plan needs to name itself: the edition, its section and its item."""

    edition_id: str
    section: str
    item_id: str


def page_plan(
    style: Style,
    frame: Frame,
    pages: list[Page],
    edition: Edition,
    ledger: Ledger | None = None,
    facts: Mapping[str, ItemFacts] | None = None,
) -> PagePlan:
    """The plan around the pages: its provenance, its palette and its reading order.

    `facts` are what the pages name, so the plan can carry the movement's own Mincho cut to
    the native titles the pages print (art-direction §8, ADR-0088 amendment 33). A caller
    without facts keeps the movement's shipped cut: the face is absent, never guessed.
    """
    plan = PagePlan(
        schema_version=SCHEMA_VERSION,
        edition_id=edition.edition_id,
        frame_id=frame.frame_id,
        frame_box=FrameBox(width_px=frame.width_px, height_px=frame.height_px),
        style_id=style.name,
        provenance=Provenance(
            engine=ENGINE,
            engine_version=ENGINE_VERSION,
            style_name=style.name,
            style_version=style.version,
            contract_versions={
                "facts": SCHEMA_VERSION,
                "editorial": SCHEMA_VERSION,
                "style": SCHEMA_VERSION,
                "page_plan": SCHEMA_VERSION,
            },
        ),
        palette=palette(style),
        pages=stamp_desks(pages),
        reading_order=[
            PrimitiveRef(page_n=page.n, index=index)
            for page in pages
            for index in range(len(page.primitives))
        ],
        ledger=ledger,
        native_face=_native_face(style, pages, facts),
    )
    if facts is not None:
        require_proven_pictures(plan, facts)
    return _stamp_numbers(plan, ledger) if ledger is not None else plan


#: The group ids a desk's own primitives carry: its front's, and each of its rows'.
DESK_GROUPS = ("desk:", "rundown:desk:")


def stamp_desks(pages: list[Page]) -> list[Page]:
    """State the one desk a page prints for, from the groups the page's own ink carries.

    A page belongs to a desk when every desk-named group on it names that desk. A page two
    departments share (and the front matter, More and the colophon) states none, so no form
    repaints it and no composition replaces it: the ambiguity is answered, not guessed.
    """
    out: list[Page] = []
    for page in pages:
        if page.desk:
            out.append(page)
            continue
        desks = {desk_of_group(one.group_id or "") for one in page.primitives} - {""}
        out.append(page.model_copy(update={"desk": desks.pop()}) if len(desks) == 1 else page)
    return out


def desk_of_group(group_id: str) -> str:
    """The desk a primitive's group names, or empty when it names none."""
    for prefix in DESK_GROUPS:
        if group_id.startswith(prefix):
            rest = group_id[len(prefix) :]
            return rest.split(":", 1)[0]
    return ""


def _native_face(
    style: Style, pages: list[Page], facts: Mapping[str, ItemFacts] | None
) -> NativeFace | None:
    """The Mincho cut to the native titles these pages print, or None when they print none.

    A page prints a native title when a primitive the plan addresses to an item draws a
    character of that item's stated native title that the shipped kana cut cannot: the
    trigger is the printed ink, never the fact alone, so an edition whose shapes print only
    the display title carries no face. The face extends the cut the ink is set in — the
    movement's own `scope` row — so one rule serves a second movement's Mincho. One face
    serves the whole frame, because a title is set in one hand.
    """
    if not facts:
        return None
    scope, titles = _native_ink(style, pages, facts)
    if not titles:
        return None
    if face_cut(style.faces, "native", scope) is None:
        # The movement states no native cut: its titles print in its display cut and no
        # face is carried. A face is never invented for a movement that ships none.
        return None
    return native_face(style, titles, scope=scope)


def _native_ink(
    style: Style, pages: list[Page], facts: Mapping[str, ItemFacts]
) -> tuple[str, list[str]]:
    """The movement the pages' native ink is set in, and the titles drawn, once each."""
    scope = HOUSE_SCOPE
    out: list[str] = []
    for page in pages:
        for primitive in page.primitives:
            item = facts.get(primitive.item_id or "")
            native = item.native_title if item is not None else None
            if not native or native in out:
                continue
            ink = "".join(line.text for line in primitive.lines)
            if any(char in ink for char in native if ord(char) not in KANA):
                if not out:
                    row = style.fonts.get(primitive.cut or "")
                    scope = row.scope if row is not None else HOUSE_SCOPE
                out.append(native)
    return scope, out


def _stamp_numbers(plan: PagePlan, ledger: Ledger) -> PagePlan:
    """Bind every remaining printed figure to the ledger value it came from.

    A primitive that already states its numbers carries them from the builder, so this
    pass leaves it alone: the key came from the value, not from parsing the text. For the
    surfaces not yet keyed at build time, the composer's words are matched to the ledger;
    a figure that matches no ledger value stays unkeyed, so the critic's number rule can
    refuse it instead of silently accepting a stale number. An item's keys are only
    offered to a primitive that names that item; a desk's keys only to its own head.
    """
    numbers = {**ledger.numbers, ledger.sitting.key: ledger.sitting}
    tokens = {key: number.display() for key, number in numbers.items()}
    pages: list[Page] = []
    for page in plan.pages:
        primitives = []
        for primitive in page.primitives:
            if primitive.numbers:
                primitives.append(primitive)
                continue
            text = " ".join(line.text for line in primitive.lines).lower()
            if not text:
                primitives.append(primitive)
                continue
            keys = _candidate_keys(ledger, page.role, primitive.item_id, primitive.group_id, text)
            found = [
                numbers[key] for key in keys if _appears(numbers[key], text, tokens.get(key, ""))
            ]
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


def _appears(value: LedgerNumber, text: str, token: str | None = None) -> bool:
    """Whether this value prints in this line, with the context its key requires."""
    token = value.display() if token is None else token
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
