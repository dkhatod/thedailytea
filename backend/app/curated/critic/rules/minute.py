"""The critic's minute rule: printed glyphs, and the masthead's spelled minutes.

ADR-0088 amendment 10 §1 and the owner's 23 November ruling: a printed minute is a
quarter glyph (`¾ min`, `4½ min`), never a decimal, and an item under a quarter
carries no length. The masthead states the reading minutes in words (§6d); the words
and the ledger value behind them must agree or the paper says two things at once.
"""

from __future__ import annotations

import re

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import spelled_extent

from .rule_finding import Context, RuleRow

#: A decimal followed by a minute word, with no dependency on the key that printed it.
DECIMAL_MINUTE = re.compile(r"(?<![\d.])(\d+\.\d+)\s*min\b", re.I)
#: The masthead's spelling, singular or plural, in the paper's own upper case.
SPELLED_MASTHEAD = re.compile(r"minutes? (?:for|today)", re.I)


def printed_minute(ctx: Context) -> list[RuleRow]:
    """Refuse a decimal minute or a masthead whose spelled minutes leave the ledger."""
    return decimal_minute(ctx) + spelled_minute(ctx)


def decimal_minute(ctx: Context) -> list[RuleRow]:
    """Refuse a decimal minute wherever a reader can see it."""
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        for primitive in page.primitives:
            text = " ".join(line.text for line in primitive.lines)
            for match in DECIMAL_MINUTE.finditer(text):
                rows.append(
                    RuleRow(
                        Reason(
                            kind="critic",
                            code="minute.decimal",
                            params={"printed": match.group(1)},
                        ),
                        page.n,
                    )
                )
    return rows


def spelled_minute(ctx: Context) -> list[RuleRow]:
    """Refuse a masthead whose spelled minutes disagree with `edition.read`."""
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        for primitive in page.primitives:
            text = " ".join(line.text for line in primitive.lines)
            for number in primitive.numbers:
                if number.key != "edition.read":
                    continue
                if not SPELLED_MASTHEAD.search(text):
                    continue
                expected = f"{spelled_extent(number.value).capitalize()} "
                if text.lower().startswith(expected.lower()):
                    continue
                rows.append(
                    RuleRow(
                        Reason(
                            kind="critic",
                            code="minute.spelled_disagrees",
                            params={"key": number.key, "ledger": number.value},
                        ),
                        page.n,
                    )
                )
    return rows
