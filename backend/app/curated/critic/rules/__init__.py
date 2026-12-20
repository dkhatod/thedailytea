"""The critic's rule set, by family: space, text and membership.

`check()` runs every rule in the reference judge's order. The families are here only so a
reader can find a rule by what it is about: `space` is where the boxes are, `text` is what
the words say, `membership` is whether the edition printed what it said it would. The key
of each rule is the `check.mjs` row it ports, and `tests/test_curated_critic_mapping.py`
proves every row the reference prints is either here or named there as the browser's.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Style

from .. import contrast, fill
from . import (
    cuts,
    length,
    membership,
    minute,
    picture_pixels,
    printed_ledger,
    rhythm_variety,
    space,
    text,
)
from .rule_finding import Context, RuleRow

#: Every rule the critic runs, in the reference judge's own order.
RULES = {
    "length": length.length,
    "title": text.title,
    "frame": space.frame,
    "furniture": space.furniture,
    "overlap": space.overlap,
    "type": text.type_,
    "junk": text.junk,
    "refs": membership.refs,
    "whole": membership.whole,
    "quotes": membership.quotes,
    "cut": cuts.cut,
    "reasons": membership.reasons,
    "orphan": text.orphan,
    "air": space.air,
    "dup": text.dup,
    "rule": space.rule,
    "numbers": membership.numbers,
    "touch": space.touch,
    "leadrepeat": text.leadrepeat,
    "once": membership.once,
    "colour": membership.colour,
    "picfill": membership.picfill,
    "slack": space.slack,
    # Page kit §7.5: a room past the style's floor owes an account, and this rule asks.
    "room": space.room,
    "balance": space.balance,
    "hole": space.hole,
    "fill": fill.closing_fields,
    # ADR-0113 §4: the grid's empty cell, and two neighbours that are one page.
    "rhythm": rhythm_variety.rhythm,
    "minute": minute.printed_minute,
    "number_disagrees": printed_ledger.number_disagrees,
    # ADR-0088 §6c and §6d: a word meets its floor, a Look's accent meets it on both
    # grounds, and a Look's cover and inner page are never one ground.
    "text_contrast": contrast.text_contrast,
    "look_contrast": contrast.look_contrast,
    "stock_not_paper": contrast.stock_not_paper,
    # ADR-0088 amendment 17: the plan states a picture's scale; this reads it.
    "picture_scale": picture_pixels.scale,
    # THE-PAINTING §Reading: a picture prints inside its story's block or not at all.
    "picture_binding": picture_pixels.binding,
}


def rule_of(code: str) -> str:
    """The registered rule that raised a row: its code's first word, or the ledger rule for the
    codes that rule names by the lie it found (`printed_ledger.CODES`)."""
    head = code.split(".")[0]
    return "number_disagrees" if head in printed_ledger.CODES else head


def check(
    plan: PagePlan,
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
) -> list[RuleRow]:
    """Every finding this plan earns, in the reference judge's order.

    The plan and the style are the whole input. `editorial` and `facts` are there for the
    rules that ask whether the page prints what the edition decided — never for geometry.
    """
    ctx = Context.of(plan, editorial, facts, style)
    return [row for rule in RULES.values() for row in rule(ctx)]


__all__ = ["RULES", "Context", "RuleRow", "check", "rule_of"]
