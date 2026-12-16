"""The three pages a reader reads before a gate can answer: find, measure, owns.

Split out of `explain_non_gates.py` at its 700-line ceiling (it was 699 when `owns` arrived), which
is the ceiling's own remedy: a new module with one responsibility. The three are one family: each
answers a question a lane asks in its first ten minutes, and each one's exit 2 is a refusal about
the *question* -- a missing `TERM=`, a noun nothing measures, a word nothing owns --
never a verdict on the tree. That is why all three are declared non-gates: a gate promises a red
that means the product is wrong, and none of these can print one.
"""

from __future__ import annotations

from makefile_census import NonGate  # pyrefly: ignore[missing-import]

#: Concatenated in front of `explain_non_gates.py`'s own rows, which re-export the whole table.
DISCOVERY_PAGES: tuple[NonGate, ...] = (
    NonGate(
        target="find",
        does="searches the concept index for one term (`make find TERM=card`)",
        because=("a lookup: its exit 2 is a missing TERM= argument, not a verdict on the tree"),
    ),
    NonGate(
        target="measure",
        does="what states a number about a noun, with `file:line` and one runnable command",
        because=(
            "the answer is the table, not the code: exit 2 means the noun matched none of the four "
            "derived sources, the shape `find` has; a gate would promise a red on a noun nothing "
            "measures"
        ),
    ),
    NonGate(
        target="owns",
        does=(
            "which module owns a word, under which identifier, with `file:line` and the kind of "
            "ownership (contract, check, rule, constant, test), plus the tree's own word for it "
            "when the vocabulary spells it differently"
        ),
        because=(
            "the answer is the table, not the code: exit 2 means the word matched none of the five "
            "derived sources and the page names the nearest words it does hold, the shape `find` "
            "and `measure` have. A gate would promise a red on a word nothing owns, and a word "
            "nobody owns is a legitimate state of a young module"
        ),
    ),
)
