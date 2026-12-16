"""Every row `check.mjs` prints is accounted for, and the critic stays an outside judge.

The reference judge's rows are read out of `docs/mockups/curated-edition/check.mjs` itself,
so a row added there fails here until the engine says what holds it: a rule in
`critic.RULES`, or a named reason why the engine judges it another way. The rest of this
module is the invariants the rules' arithmetic depends on, and `check` being the rule set
and nothing else. That the critic imports no flow, facts or styles is import-linter's
row, "The curated critic reads only the contracts, never the flow" (`pyproject.toml`).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from app.curated.critic import geometry
from app.curated.critic import rules as critic
from tests.test_curated_critic_fixture import (
    FRAME,
    LEFT,
    PLENTY,
    STYLE,
    TOP,
    page,
    plenty,
    text,
    world_of,
)

# --- the mapping: every row `check.mjs` prints is accounted for ----------------------

CHECK_MJS = (
    Path(__file__).parent.parent.parent / "docs" / "mockups" / "curated-edition" / "check.mjs"
)

#: Every row `check.mjs` prints, and what holds it in the engine: a rule name in
#: `critic.RULES`, or why the engine judges it another way.
CHECK_ROWS: dict[str, str] = {
    "features": "once",
    "hole": "hole",
    "scroll": "browser",
    "frame": "frame",
    "overlap": "overlap",
    "type": "type",
    "junk": "junk",
    "refs": "refs",
    "whole": "whole",
    "reasons": "reasons",
    "orphan": "orphan",
    "air": "air",
    "edge": "browser",
    "dup": "dup",
    "rule": "rule",
    "numbers": "numbers",
    "touch": "touch",
    "leadrepeat": "leadrepeat",
    "once": "once",
    "colour": "colour",
    "picfill": "picfill",
    "slack": "slack",
    "balance": "balance",
    "scale": "retired",
    "fit": "slack",
    "special": "browser",
}

#: Why a row is not a rule on the plan. A reason is a sentence, so a reader knows
#: whether the gap is deliberate or forgotten.
NOT_PORTED: dict[str, str] = {
    "browser": (
        "the row reads a browser: a document's scroll extent, a row's text against its "
        "rule (per-line x is not on the plan), or the mockup's own source. The parity "
        "rig, tests/test_curated_parity.py, holds the drawn result against the browser's "
        "record instead."
    ),
    "retired": (
        "page kit §11: the checker's `scale` reads nothing on a two-column page, so its "
        "pass means nothing. It is not ported, and no rule replaces it."
    ),
}

#: The rules that are the product's own, beyond the reference judge: `check.mjs` never had
#: a row for them, and the sentence says what the page kit requires instead. They are rules
#: all the same — `test_every_mapped_rule_exists_and_every_rule_is_mapped` holds them to the
#: same set — so a new rule is either a ported row or a sentence here.
PRODUCT_RULES: dict[str, str] = {
    "cut": (
        "ADR-0088 amendment 13: a printed body is the editor's cut at a scored break, "
        "and its label states only the body minutes this frame printed."
    ),
    "title": "The owner requires a title before its picture when they sit beside each other.",
    "number_disagrees": "Every printed number must read the one edition ledger.",
    "minute": (
        "ADR-0088 a10 §1 and §6d: a printed minute is a quarter glyph, never a decimal, "
        "and the masthead's spelled minutes must agree with the ledger's reading minutes."
    ),
    "length": "The printed edition keeps its stated sitting, measured from actual emitted words.",
    "furniture": (
        "page kit §2: 'Nothing else may enter this band.' The running head's band and the "
        "page foot's belong to the page's own furniture, and nothing from the flow may print "
        "in them. The mockup drew both bands by hand, so `check.mjs` never had a row to catch "
        "a cover line printed over its own folio — the owner's screenshot of 15 November is "
        "the defect this rule finds. The band's promise runs the other way too (owner "
        "decision 13): a page that prints the close's mark and the folio's number prints two "
        "page numbers, and one page has one."
    ),
    "text_contrast": "ADR-0088 §6c: every word a page prints meets WCAG's 4.5:1 floor.",
    "look_contrast": "ADR-0088 §6c: a Look's accent reads on its stock and on its own sheet.",
    "stock_not_paper": "ADR-0088 §6d: every Look has two grounds, so a cover and a page differ.",
    "fill": (
        "Owner decision 13: a page whose closing field — the air between its last row and "
        "the close — passes the style's one-sixth law is a fault the gate refuses. The pour "
        "states the field; this rule judges it."
    ),
    "rhythm": (
        "The judge's eighth check, wired into the rule set by owner decision 13: a grid row "
        "that prints fewer cells than the page has columns leaves an empty cell, and an "
        "empty cell is a fault before it is a cost."
    ),
    "picture_scale": (
        "ADR-0088 amendment 17: a plan may not claim more detail than a picture's pixels hold. "
        "The critic reads the scale fact on the plan, never the drawing or a source fetch."
    ),
    "quotes": (
        "Owner ruling, 14 December 2026: a story shows two of its own quotations large and the "
        "rest in the reading measure. The parameter is the style's `quotes_displayed`, so a page that "
        "shows more is a page that disobeyed its own paper."
    ),
    "room": (
        "Page kit §7.5 and the style's own `pour.max_trailing_slack_px`: a room past the floor "
        "is a gap the reader sees, not air, so a page that leaves one owes an account. The pour "
        "already reads the number; no rule asked it until this one."
    ),
    "picture_binding": (
        "THE-PAINTING §Reading: a picture prints inside its story's block or not at all. "
        "A desk cell's picture and its own headline must share a group on the page."
    ),
}


def check_mjs_rows() -> set[str]:
    """The row ids `check.mjs` prints, read out of the file itself."""
    source = CHECK_MJS.read_text()
    return set(re.findall(r"add\((?:`|\")([a-z]+)(?=[ `\"])", source))


def test_the_mapping_names_every_row_check_mjs_prints() -> None:
    """A row added to the reference judge fails here until the engine accounts for it."""
    assert check_mjs_rows() == set(CHECK_ROWS)


def test_every_mapped_rule_exists_and_every_rule_is_mapped() -> None:
    """The map and the rules cannot drift apart, in either direction.
    A rule is either a `check.mjs` row the engine ports, or one the page kit requires and the
    reference judge never had — and it says which.
    """
    ported = {row for row in CHECK_ROWS.values() if row not in NOT_PORTED}
    assert ported | set(PRODUCT_RULES) == set(critic.RULES)
    assert not ported & set(PRODUCT_RULES), "a rule cannot be both a port and a product rule"


def test_a_product_rule_names_what_the_page_kit_requires() -> None:
    """A rule beyond `check.mjs` still has a source, and the source is named."""
    for rule, why in PRODUCT_RULES.items():
        assert rule in critic.RULES
        assert len(why) > 40, rule


def test_every_row_the_engine_does_not_port_names_why() -> None:
    """A gap without a reason is a forgotten row that looks deliberate."""
    for row, verdict in CHECK_ROWS.items():
        if verdict in NOT_PORTED:
            assert len(NOT_PORTED[verdict]) > 40, row


def test_each_rule_visits_every_page_and_names_its_own_codes() -> None:
    """A rule's codes start with its row id, so a finding always says who found it."""
    world = world_of(
        [page(1, [text(10, TOP, words="undefined"), text(LEFT, TOP, size=3)]), plenty(2)]
    )
    for rule, run in critic.RULES.items():
        for row in run(world.context):
            assert row.code.startswith(f"{rule}."), (rule, row.code)
            assert row.rule == rule
            assert row.page is None or 1 <= row.page <= len(world.plan.pages)
            assert row.finding.kind == "limit"


# --- the invariants a reader cannot see but the numbers depend on --------------------


def test_the_slack_limit_is_one_sixth_of_the_flow_area() -> None:
    """Page kit §8's `one sixth of a page` and the style's number must not drift."""
    flow = FRAME.height_px - FRAME.margin_top_px - FRAME.margin_bottom_px
    assert STYLE.fit.slack_max_px == flow // 6 == 152


def test_the_hole_limits_are_page_kit_s() -> None:
    """Page kit §8: the rectangle that counts as a hole is 160 by 120."""
    assert (geometry.HOLE_MAX.w, geometry.HOLE_MAX.h) == (160, 120)


def test_check_returns_the_union_of_the_rules() -> None:
    """`check` is the rule set and nothing else: no rule is skipped and none runs twice."""
    world = world_of([page(1, [text(10, TOP, words="undefined")]), plenty(2)])
    rows = critic.check(world.plan, world.editorial, world.facts, world.style)
    expected = [row for rule in critic.RULES.values() for row in rule(world.context)]
    assert [(row.code, row.page) for row in rows] == [(row.code, row.page) for row in expected]


def test_an_unknown_frame_is_a_named_error() -> None:
    """A frame the style does not hold is the caller's mistake, and it says so."""
    world = world_of(PLENTY)
    broken = world.plan.model_copy(update={"frame_id": "schoolbook"})
    with pytest.raises(KeyError):
        critic.Context.of(broken, world.editorial, world.facts, world.style)
