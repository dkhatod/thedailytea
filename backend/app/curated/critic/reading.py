"""What a plan and its edition say, in the terms a rule asks about.

A rule asks three kinds of question. `geometry.py` answers "where"; this module answers
"what" — which item a primitive prints and in which group, what words a primitive prints,
what sentence a reason becomes, which three numbers the pool states, which colour the
edition chose. Those answers are the same for every rule that needs one, so they live
here once instead of in the rule that happens to read them first.

The group convention is the composer's (`group_id = "<group>:<key>"`): `body:<i>`,
`rundown:<group>`, `pairing:<feature>`, `cover:list`, `contents:list`, `numbers:<key>`.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.editorial import (
    EditorialPlan,
    Feature,
    format_minutes,
)
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Style

from .printed_policy import (
    ALSO_GROUP,
    LIST_GROUPS,
    NUMBER_KEYS,
    PAIRING_GROUP,
    ROW_GROUPS,
    Printed,
    edition_candidates,
    edition_items,
    edition_pool,
    group_of,
    printed,
    words_of,
)

__all__ = (
    "ALSO_GROUP",
    "LIST_GROUPS",
    "NUMBER_KEYS",
    "PAIRING_GROUP",
    "ROW_GROUPS",
    "Printed",
    "colour_choice",
    "computed_numbers",
    "edition_candidates",
    "edition_items",
    "edition_pool",
    "group_of",
    "in_all_line",
    "neutral",
    "printed",
    "sentences",
    "words_of",
)


def sentences(style: Style, feature: Feature) -> list[str]:
    """The reason sentences this feature's notes may print, filled with their values."""
    said: list[str] = []
    for reason in feature.reasons:
        text = style.reason_text.get(reason.code)
        if text is None:
            continue
        sentence = text.says
        for name, value in reason.params.items():
            sentence = sentence.replace("{" + name + "}", str(value))
        said.append(sentence)
    return said


def computed_numbers(editorial: EditorialPlan, facts: Mapping[str, ItemFacts]) -> dict[str, str]:
    """The three counted facts of page kit §5, from the whole pool and never a page."""
    timed: list[tuple[int, str]] = []
    for item in edition_pool(editorial):
        length = facts[item].length if item in facts else None
        if length is not None:
            timed.append((length.value, facts[item].title))
    extent = editorial.extent
    ahead = len(editorial.coming_up)
    longest = max(timed, key=lambda pair: pair[0]) if timed else None
    shortest = min(timed, key=lambda pair: pair[0]) if timed else None

    def length_line(pair: tuple[float, str]) -> str:
        value = format_minutes(pair[0])
        return f"{pair[1]}, {value} min" if value else ""

    return {
        "longest": length_line(longest) if longest else "",
        "shortest": length_line(shortest) if shortest else "",
        "in_all": in_all_line(extent.read, extent.watch, extent.listen, ahead),
    }


def in_all_line(read: float, watch: float, listen: float, coming_up: int) -> str:
    """The end panel's `In all` line, with every zero cell left out (the owner's D1).

    The cover omits a zero in its own extent line, and the owner decided on 15 November that
    `In all` follows it: `0 to listen` is not printed. The order is the page kit's — read,
    watch, listen, coming up — and an edition that counted nothing prints no line at all.
    `furniture/words.py` prints the other copy of this line; the two must say the same words.
    """
    cells = (
        (read, "to read"),
        (watch, "to watch"),
        (listen, "to listen"),
        (coming_up, "coming up"),
    )
    lines: list[str] = []
    for count, label in cells:
        value = format_minutes(count)
        if value:
            lines.append(f"{value} {label}")
    return ", ".join(lines)


def colour_choice(style: Style) -> str:
    """Which Look the style's edition is printed in, as the reader's option states it."""
    option = next((o for o in style.options if o.option_id == "look"), None) or next(
        (o for o in style.options if o.option_id == "colour"), None
    )
    return str(option.default).lower() if option is not None else "none"


def neutral(colour: str) -> bool:
    """Is this colour white, black or a grey? Page kit §6's `None`."""
    red, green, blue = (int(colour[index : index + 2], 16) for index in (1, 3, 5))
    return red == green == blue
