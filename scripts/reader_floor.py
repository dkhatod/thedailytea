"""One floor for every reader that counts what it sees in source text.

A reader that finds nothing and a reader that is blind print the same sentence. This tree has paid
for that twice: the suppression counter anchored its first match at the `#`, and 466 of its 477
sites are spelled `# noqa: E402  # pyrefly: ignore[...]`, so it was blind to the house pattern and
passed every refusal; `scripts/tests/test_check_doc_citations.py` records the mirror case, where
`grep -r '\b'` ignored the bound on BSD and "confirmed" a false claim.

So a reader states, beside the rule it uses, the count this tree holds under that same rule, and
refuses by name and count when it sees fewer. `blind` is the one shape of that refusal, so a gate
that goes blind exits non-zero instead of printing what a clean tree prints.

A floor is a constant, not a second scan: a floor computed by the same walk would agree with a
blinded counter and say nothing. Each reader's comment names the spelling change its floor is there
to catch -- if no spelling change can lower the count, the reader gets no floor.
"""

from __future__ import annotations

#: The refusal's exit code. `2` matches this tree's `NOT MEASURED` convention (`vocab.py`): below a
#: floor nothing was measured, which is not the `1` a reader that measured and found something bad.
NOT_MEASURED = 2


def blind(name: str, seen: int, floor: int, spelling: str) -> str | None:
    """The refusal when `name` read fewer than `floor`, or `None` when it read enough.

    `spelling` is the change to the tree that would blind the reader, in one clause, so the floor is
    argued for rather than merely raised.
    """
    if seen >= floor:
        return None
    return (
        f"{name}: read {seen} where this tree holds at least {floor} — a spelling moved under the "
        f"reader ({spelling}), so it is blind, not green. Read what it misses before lowering "
        "the floor."
    )
