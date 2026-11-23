"""The page plan around the pages: what drew them, in what colour, in what order.

A page plan carries resolved values, so the reader loads no style (§2.10): the palette
is the colours, the provenance names the engine and every contract's version, and the
reading order is the document order a screen reader follows (§2.9).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.curated.contracts.common import SCHEMA_VERSION, contrast_ratio
from app.curated.contracts.editorial import Ledger, LedgerNumber
from app.curated.contracts.page_plan import (
    Page,
    PagePlan,
    Palette,
    PrimitiveRef,
    Provenance,
)
from app.curated.contracts.style import Frame, Style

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
) -> PagePlan:
    """The plan around the pages: its provenance, its palette and its reading order."""
    plan = PagePlan(
        schema_version=SCHEMA_VERSION,
        edition_id=edition.edition_id,
        frame_id=frame.frame_id,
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
        pages=pages,
        reading_order=[
            PrimitiveRef(page_n=page.n, index=index)
            for page in pages
            for index in range(len(page.primitives))
        ],
        ledger=ledger,
    )
    return _stamp_numbers(plan, ledger) if ledger is not None else plan


def _stamp_numbers(plan: PagePlan, ledger: Ledger) -> PagePlan:
    """Bind every remaining printed figure to the ledger value it came from.

    A primitive that already states its numbers carries them from the builder, so this
    pass leaves it alone: the key came from the value, not from parsing the text. For the
    surfaces not yet keyed at build time, the composer's words are matched to the ledger;
    a figure that matches no ledger value stays unkeyed, so the critic's number rule can
    refuse it instead of silently accepting a stale number. An item's keys are only
    offered to a primitive that names that item; a desk's keys only to its own head.
    """
    pages: list[Page] = []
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
    if not token or not re.search(rf"(?<![0-9.]){re.escape(token)}(?![0-9.])", text):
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


#: The strength the muted ink keeps of the page's own ink (ADR-0088 §6c): 0.62 composited
#: to 4.34:1 on the cream sheet, under the 4.5 floor; 0.68 composites to 5.26:1.
MUTED_STRENGTH = 0.68


def muted_ink(ink: str, ground: str) -> str:
    """The ink muted over its ground, as the browser would composite it, above the floor.

    The plan states this colour instead of leaving the reader to derive it, so a critic can
    measure the muted type a reader actually sees. `Page.svelte` uses the stated colour on
    the paper and `muted_stock` on a stock. The strength starts at `MUTED_STRENGTH` and
    steps up until the mute clears 4.5:1 on this ground: Daylight's sand needs more ink
    than the cream sheet does, and a mute that fails the floor is not a mute, it is a
    defect (ADR-0088 §6c).
    """
    for step in range(round(MUTED_STRENGTH * 100), 100, 2):
        share = step / 100
        channels = [
            round(int(ink[at : at + 2], 16) * share + int(ground[at : at + 2], 16) * (1 - share))
            for at in (1, 3, 5)
        ]
        colour = "#" + "".join(f"{channel:02x}" for channel in channels)
        if contrast_ratio(colour, ground) >= 4.5:
            return colour
    return ink


def palette(style: Style) -> Palette:
    """The colours the edition prints in, resolved ONCE from the reader's Look (§2.10).

    The Look is data: its ground, its type, its accents and its second picture colour fill
    the stock, chalk, accent, accent_paper and soft slots. A Look may print its body pages
    on its own paper (`Look.paper`, ADR-0088 §6d: every Look has two grounds); a Look that
    names none uses the style's `paper` token. A style that names no Looks keeps the old
    colour-option resolution, so the fields are additive and no stored plan changes shape.
    """
    tokens = style.tokens.colours
    look = style.chosen_look()
    if look is not None:
        paper = look.paper or tokens.get("paper", "#ffffff")
        ink = tokens.get("ink", "#000000")
        return Palette(
            stock=look.stock,
            accent=look.accent,
            accent_paper=look.accent_paper or look.accent,
            paper=paper,
            ink=ink,
            chalk=look.ink,
            soft=muted_ink(ink, paper),
            muted_stock=muted_ink(look.ink, look.stock),
        )
    option = next((o for o in style.options if o.option_id == "colour"), None)
    chosen = str(option.default).lower() if option else "none"
    accent = tokens.get(f"{chosen}-accent", tokens.get("ink", "#000000"))
    return Palette(
        stock=tokens.get(f"{chosen}-stock", tokens.get("paper", "#ffffff")),
        accent=accent,
        accent_paper=tokens.get(f"{chosen}-accent-paper", accent),
        paper=tokens.get("paper", "#ffffff"),
        ink=tokens.get("ink", "#000000"),
        chalk=tokens.get("chalk", "#ffffff"),
        soft=tokens.get("soft", tokens.get("ink", "#000000")),
    )
