"""Two style values that used to fail silently, and now say so (G26).

A block's own text or rule states a `style` and a `tone`. Two values in that vocabulary
belong to the page's furniture rather than to a block, and the reader resolves them without
telling anybody:

1. **A content block whose text takes a furniture type role.** `"style": "folio"` on a block's
   own text resolves to the reader's `folio` role, so the page's folio pass treats the block's
   words as the page's number: `flow/folios.py::refolio` replaces them, and the words never
   print (`EXTENSIBILITY-GAPS.md` G26).
2. **A rule whose `tone` is not a rule tone.** `"tone": "paper"` has no rule slot, so the
   reader's `ruleTone` (`frontend/src/lib/curated/page-plan.ts`) falls back to `ink`: the rule
   draws in a tone the designer did not choose, and nothing says so.

Both are checked here, once, from the one vocabulary each states — and the rule tones are
asserted against the reader's own list by a test, so the two statements of that one fact
cannot drift apart.
"""

from __future__ import annotations

from collections.abc import Iterator

from app.curated.contracts.block_language import Block, Primitive
from app.curated.contracts.common import Reason
from app.curated.contracts.style import Style

#: The tones a `rule` may draw in: the reader's `RULE_TONES`, stated once for the loader.
#: `hair` separates rows, `mid` divides a group, `head` opens a desk (§ tokens `rule`);
#: `soft`/`accent`/`mat`/`stock` are the palette's own slots, and `chalk` is the palette's light
#: ink — a cream rule on a dark ground. A tone outside these draws ink and lies about the
#: designer's choice.
RULE_TONES: tuple[str, ...] = (
    "soft",
    "accent",
    "mat",
    "hair",
    "mid",
    "head",
    "stock",
    "chalk",
)

#: The type roles the page's furniture owns. A block's own words may take a role the reader
#: reads (`body`, `title`, …) and never one the furniture places: `folio` is the page number
#: the folio pass rewrites, so a block that takes it loses its words.
FURNITURE_ROLES: tuple[str, ...] = ("folio",)

#: The style names that resolve to a furniture role (`flow/block_parts.py::ROLE_BY_TYPE`), and the
#: block that draws each one: the block named for the role IS the furniture, so its own text
#: takes it on purpose.
FURNITURE_TYPES: tuple[str, ...] = tuple(name for name in ("folio",) if name in FURNITURE_ROLES)

#: The tone the reader falls back to for a rule: naming it draws exactly what an unknown tone
#: would, so it is not a silent change — every other unknown tone draws something else.
FALLBACK_TONE = "ink"

#: The two codes the checks state.
FURNITURE_IN_A_BLOCK = "style.furniture_role_in_a_block"
UNKNOWN_RULE_TONE = "style.rule_tone_not_a_rule_tone"


def check(style: Style) -> tuple[Reason, ...]:
    """Every block value that would print nothing, or print something nobody chose.

    One reason per offending node, naming the block and the role or tone: a designer reads the
    block's name, not a page number, because the row is what is wrong.
    """
    findings: list[Reason] = []
    for name, block in style.blocks.items():
        for node in _nodes(block):
            if node.type == "text" and node.style in FURNITURE_TYPES and name != node.style:
                findings.append(
                    Reason(
                        kind="layout",
                        code=FURNITURE_IN_A_BLOCK,
                        params={"block": name, "style": node.style or "", "role": "folio"},
                    )
                )
            if (
                node.type == "rule"
                and node.tone is not None
                and node.tone not in RULE_TONES
                and node.tone != FALLBACK_TONE
            ):
                findings.append(
                    Reason(
                        kind="layout",
                        code=UNKNOWN_RULE_TONE,
                        params={"block": name, "tone": node.tone},
                    )
                )
    return tuple(findings)


def _nodes(block: Block) -> Iterator[Primitive]:
    """One block's primitives, depth first: a branch's children are the same vocabulary."""
    pending = list(block.primitives)
    while pending:
        node = pending.pop()
        yield node
        pending.extend(node.children or ())
