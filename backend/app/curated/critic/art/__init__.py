"""The art judge: the paper's own law, measured on the plan the reader draws.

`docs/art-direction.md` is the law and `curated-edition-design.md` §13 is the bar. The law
names eleven checks; each is one module here, in the law's own order. The page kit's own
invariant — nothing prints outside the page — is the twelfth, and D40 keeps it report-only
until the page-shapes fit law lands:

| rule | the law | the page it refuses |
|---|---|---|
| `ghost` | §1 the ghost test | furniture that moves or changes face between pages |
| `lineage` | §2 colour lineage | a colour that traces to nothing on the page |
| `legible` | §2, §8 readable type | a run under 4.5:1 (3:1 display) on its measured ground |
| `ma` | §6, §13 planned air | an undeclared empty region over its share of the page |
| `numeral` | §3 the signature's ration | two numerals a spread, or a numeral with no fact |
| `native` | §8 one native title | two native titles on one page |
| `dominant` | §6 one dominant | two pieces at one size, so no entry point |
| `fitted` | §8 a title fits | a title stopped with an ellipsis |
| `hidden` | §5 nothing hides the subject | type over an unmasked figure |
| `stills` | §8 a still shows its subject whole | a crop that cuts the subject |
| `movements` | §4 the edition is in movements | a dark run interrupted by cream pages |
| `off_page` | §6 nothing prints outside the page | ink standing below the page's own foot |

ORDER.md Layer 2 puts this judge before the shapes it judges, so a shape is built against the
law instead of being retrofitted to it. Nothing here refuses a paper yet: every finding states
its `severity` (`styles/magazine/art.json`), and the set that makes one a refusal flips that
row. Every finding reaches the reader through the one carrier (C2): `Judge.axis_findings`
hands these reasons to the composed plan's `findings`, which the review page and the colophon
read.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Style

from ..rules.base import Context, RuleRow
from . import depth, ghost, lineage, ma, movements, off_page, ration, subject
from .legible import legible

#: Every art rule, keyed by the name its findings carry, in the law's order. A new rule is
#: one entry here and one row of severity in `art.json`; no caller changes.
ART_RULES: dict[str, Callable[[Context], list[RuleRow]]] = {
    "ghost": ghost.ghost,
    "lineage": lineage.lineage,
    "legible": legible,
    "ma": ma.ma,
    "numeral": ration.numeral,
    "native": ration.native,
    "dominant": ration.dominant,
    "fitted": subject.fitted,
    "hidden": subject.hidden,
    "stills": subject.stills,
    "movements": movements.movements,
    "off_page": off_page.off_page,
    "depth": depth.title_covered,
}


def check(
    plan: PagePlan,
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
) -> list[RuleRow]:
    """Every finding this page plan earns from the art law, in the law's order."""
    ctx = Context.of(plan, editorial, facts, style)
    return [row for rule in ART_RULES.values() for row in rule(ctx)]


def reasons(
    plan: PagePlan,
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
) -> tuple[Reason, ...]:
    """The same findings as the reasons the plan carries (C2), page included in `params`."""
    return tuple(row.finding for row in check(plan, editorial, facts, style))


#: The art rules whose findings the colophon's reason counts can read: the ones whose codes
#: carry a `colophon.reason.<code>` label in the style (`colophon_facts._reasons` counts only
#: labelled codes with a printed item). A settled pass that hands the colophon these four
#: rules' findings prints the same colophon as the full law — the rest of the art judge is
#: only read on the paper the reader gets.
COLOPHON_RULES: tuple[str, ...] = ("legible", "fitted", "hidden", "stills")


def colophon_reasons(
    plan: PagePlan,
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
) -> tuple[Reason, ...]:
    """The findings the colophon's reason counts read, from `COLOPHON_RULES` alone."""
    ctx = Context.of(plan, editorial, facts, style)
    return tuple(
        row.finding
        for name in COLOPHON_RULES
        for rule in (ART_RULES[name],)
        for row in rule(ctx)
        if f"colophon.reason.{row.finding.code}" in style.labels
    )


__all__ = ["ART_RULES", "check", "reasons"]
