"""The critic's number rule: a printed figure must be the ledger's figure.

The page plan states the key and the value of every number it prints. This rule reads
those keys, never a prose assumption: a hand-broken value, a stale key from another
edition, or a number that lost its key is refused with one structured reason.
"""

from __future__ import annotations

import re

from app.curated.contracts.common import Reason

from .base import Context, RuleRow

#: A figure followed by a minute word is a printed number even if it lost its key.
MINUTE_TEXT = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?)\s*min\b", re.I)


def number_disagrees(ctx: Context) -> list[RuleRow]:
    """Refuse any keyed number that does not read the edition's ledger."""
    ledger = ctx.plan.ledger or ctx.editorial.ledger
    if ledger is None or not ledger.numbers:
        return []
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        for primitive in page.primitives:
            text = " ".join(line.text for line in primitive.lines)
            for printed in primitive.numbers:
                expected = (
                    ledger.sitting
                    if printed.key == ledger.sitting.key
                    else ledger.numbers.get(printed.key)
                )
                if expected is None:
                    # A key the ledger does not hold carries no authority: refuse it
                    # as unkeyed, rather than emit a null into a JsonScalar param.
                    rows.append(_unkeyed(printed.value, page.n))
                elif (
                    printed.value,
                    printed.unit,
                    printed.sitting_minutes,
                ) != (
                    expected.value,
                    expected.unit,
                    expected.sitting_minutes,
                ):
                    rows.append(
                        RuleRow(
                            Reason(
                                kind="critic",
                                code="number_disagrees",
                                params={
                                    "key": printed.key,
                                    "printed": printed.value,
                                    "ledger": expected.value,
                                },
                            ),
                            page.n,
                        )
                    )
            for match in MINUTE_TEXT.finditer(text):
                token = match.group(1)
                if any(number.display() == token for number in primitive.numbers):
                    continue
                rows.append(_unkeyed(float(token), page.n))
    return rows


def _unkeyed(printed: float, page: int) -> RuleRow:
    """A printed number without a ledger key is itself a refusal."""
    return RuleRow(
        Reason(
            kind="critic",
            code="number_unkeyed",
            params={"printed": printed},
        ),
        page,
    )
