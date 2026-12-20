"""The critic's number rule: a printed figure must be the ledger's figure.

The page plan states the key and the value of every number it prints. This rule reads
those keys, never a prose assumption: a hand-broken value, a stale key from another
edition, or a number that lost its key is refused with one structured reason.

A furniture page also prints counts, and a count lies in more ways than a minute does
(ADR-0088 amendment 10 §1, §8): it can lose its key, it can disagree in number ("1
stories"), it can print a zero cell the owner's rule of 15 November omits, and a minute
word can stand with no number in front of it ("· min ·"). Each is its own code here.
"""

from __future__ import annotations

import re

from app.curated.contracts.common import Reason

from .rule_finding import Context, RuleRow

#: Every code this one rule emits. The rule is registered as `number_disagrees`, but its rows
#: name the lie (a count that lost its key, a zero cell, a wordless minute), so a caller that
#: asks which rule raised a row asks `critic.rules.rule_of`, never the code's first word.
CODES = frozenset(
    {"number_disagrees", "number_unkeyed", "number_zero", "count_disagrees", "minute_wordless"}
)

#: A figure followed by a minute word is a printed number even if it lost its key.
#: The figure can be a typographic fraction, printed alone (`¾ min`) or after a whole
#: (`33½ min`): `format_minutes` prints the ledger's quarter-minutes that way, so a
#: pattern that read only ASCII digits could not see the paper's own minute figures.
MINUTE_TEXT = re.compile(r"(?<![\d.¼½¾])(\d+(?:\.\d+)?[¼½¾]?|[¼½¾])\s*min\b", re.I)

#: A minute word with no figure in front of it: a slot the builder left empty.
WORDLESS_MINUTE = re.compile(r"(?<![\d.\w¼½¾])min\b", re.I)

#: A count a furniture page prints: a figure and the noun it counts.
COUNT_TEXT = re.compile(
    r"(?<![\d.])(\d+)\s+(more|stories|story|items?|features?|briefs?|desks?|videos?|episodes?)\b",
    re.I,
)

#: The nouns that take a plural form: a count of one must never print one of these.
PLURAL_NOUNS = frozenset({"stories", "items", "features", "briefs", "desks", "videos", "episodes"})


#: The fraction glyphs `format_minutes` prints, and the value each one states.
FRACTIONS = {"¼": 0.25, "½": 0.5, "¾": 0.75}


def _printed_value(token: str) -> float:
    """A printed minute token as its value: `¾` is 0.75 and `33½` is 33.5."""
    if token and token[-1] in FRACTIONS:
        return float(token[:-1] or 0) + FRACTIONS[token[-1]]
    return float(token)


def number_disagrees(ctx: Context) -> list[RuleRow]:
    """Refuse any keyed number that does not read the edition's ledger, and any count that lies."""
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
            minutes = {number.display() for number in primitive.numbers if number.unit == "minutes"}
            for match in MINUTE_TEXT.finditer(text):
                token = match.group(1)
                if token in minutes:
                    continue
                rows.append(_unkeyed(_printed_value(token), page.n))
            if _item_words(primitive):
                # A title's digits are the source's words, not the edition's figures.
                continue
            rows.extend(_count_rows(primitive, page.n, text))
            if not MINUTE_TEXT.search(text) and WORDLESS_MINUTE.search(text):
                rows.append(
                    RuleRow(
                        Reason(kind="critic", code="minute_wordless", params={"page": page.n}),
                        page.n,
                    )
                )
    return rows


def _item_words(primitive: object) -> bool:
    """Whether the primitive prints an item's own words (a title's figures are the source's)."""
    item_id = getattr(primitive, "item_id", None)
    group = str(getattr(primitive, "group_id", "") or "")
    # The end panel's computed lines print an item's title beside its keyed minutes: the
    # title's own digits are still the source's, so the counts rule leaves that row alone.
    return item_id is not None or group.startswith("numbers:")


def _count_rows(primitive: object, page: int, text: str) -> list[RuleRow]:
    """One row per printed count that lost its key, disagrees in number, or prints a zero."""
    keyed = {
        number.display(): number
        for number in getattr(primitive, "numbers", [])
        if number.unit == "items"
    }
    rows: list[RuleRow] = []
    for match in COUNT_TEXT.finditer(text):
        token, noun = match.group(1), match.group(2).lower()
        number = keyed.get(token)
        if number is None:
            rows.append(_unkeyed(float(token), page))
            continue
        if token == "0":  # noqa: S105 - a printed digit, not a credential
            # The owner's rule (15 November): a zero cell is not printed.
            rows.append(
                RuleRow(
                    Reason(kind="critic", code="number_zero", params={"key": number.key}),
                    page,
                )
            )
        if token == "1" and noun in PLURAL_NOUNS:  # noqa: S105 - a printed digit
            rows.append(
                RuleRow(
                    Reason(
                        kind="critic",
                        code="count_disagrees",
                        params={"printed": token, "noun": noun, "key": number.key},
                    ),
                    page,
                )
            )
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
