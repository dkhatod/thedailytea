"""One floor for every reader that counts what it sees in source text.

A reader that finds nothing and a reader that is blind print the same sentence. This tree has paid
for that twice: the suppression counter anchored its first match at the `#`, and 466 of its 477
sites are spelled `# noqa: E402  # pyrefly: ignore[...]`, so it was blind to the house pattern and
passed every refusal; `scripts/tests/test_check_doc_citations.py` records the mirror case, where
`grep -r '\b'` ignored the bound on BSD and "confirmed" a false claim.

So a reader states, beside the rule it uses, the count this tree holds under that same rule, and
refuses by name and count when it sees fewer. `blind` is the one shape of that refusal, so a gate
that goes blind exits non-zero instead of printing what a clean tree prints.

**One floor per population, never one sum over all of them.** `check_doc_citations.seen()` was a
single total over `root/`, `docs/` and `scripts/`, and the 15 Dec review proved what that costs:
it blinded the two citations one doc page held, added three citation-shaped comments to
`scripts/vocab.py`, and the gate read the same total and printed the same sentence. Blindness in
one population and noise in another cancel inside a single sum, and the same is true of every
total-shaped floor here -- scrub's files, discovery's guards, the vocabulary's claims, the card's
rows. A population is real when the tree holds it under a different rule: a page renamed `.mdx`
leaves `docs/` alone, a `def test_` moved into a class leaves the Makefile's checks alone, a
docstring that stops giving a command leaves the pages alone. Where a reader has no second
population to be blinded apart from, it keeps one floor and says so.

**The slack policy: a number per population, below the smallest blindness it must catch.** Each
floor sits just under the count measured on the commit that writes it, and the slack is written
beside it with its reason. Slack is not a share, because a share cannot be both kinds at once: it
has to be at least as large as the smallest blindness the floor exists for, or it passes it -- the
reviewer's blinder removed two citations from one page and hid them behind three, so a slack of two
would pass the exact experiment -- and it has to be large enough that an ordinary honest edit stays
green, which for a 3,200-file scrub is more than one file. Where the blindness is one item (a guard,
a card row, one citation) the slack is at most one; where it is total (a walk that reads
nothing) the slack is a few percent. It was zero on the citation sweep's single total on 15 Dec,
when the tip-audit land de-cited two fixtures and the refusal read as an invitation to lower the
floor.
That cost is paid in the refusal now: it names the population that fell and says that lowering a
floor belongs in the commit that deletes, with the deletion named, never in one that only moved a
spelling. The next lane is told which of the two it is looking at.

A floor is a constant, not a second scan: a floor computed by the same walk would agree with a
blinded counter and say nothing. Each reader's comment names the spelling change its floor is there
to catch -- if no spelling change can lower the count, the reader gets no floor.
"""

from __future__ import annotations

from collections.abc import Mapping

#: The refusal's exit code. `2` matches this tree's `NOT MEASURED` convention (`vocab.py`): below a
#: floor nothing was measured, which is not the `1` a reader that measured and found something bad.
NOT_MEASURED = 2

#: The one sentence every refusal ends with, so the policy is read where it is enforced.
POLICY = (
    "Floors are per population, each just below the count of the commit that set it: one total "
    "lets a page going blind sit inside another population's growth, and the slack beside a floor "
    "is smaller than the smallest blindness that floor must catch. If the commit that made this "
    "number fall deleted what the population reads, lower that population's floor in the same "
    "commit and name what left; a fall with no such deletion is the reader going blind — fix the "
    "spelling above, never the floor."
)


def blind(
    name: str, seen: Mapping[str, int], floors: Mapping[str, int], spelling: str
) -> str | None:
    """The refusal when a population read fewer than its floor, or `None` when all read enough.

    `seen` and `floors` are keyed by population (`docs/`, `scripts/`, `tracked`, `read`): each is
    compared on its own, so a population that went blind cannot be masked by another that grew.
    A population the reader did not report at all read 0, which is the blindness this is for.

    `spelling` is the change to the tree that would blind the reader, in one clause, so the floor is
    argued for rather than merely raised.
    """
    fallen = [one for one in floors if seen.get(one, 0) < floors[one]]
    if not fallen:
        return None
    lines = [
        f"{name}: the {one} population read {seen.get(one, 0)} where this tree holds at least "
        f"{floors[one]} — a spelling moved under the reader ({spelling}), so it is blind, not "
        "green."
        for one in fallen
    ]
    counts = ", ".join(f"{one} {seen.get(one, 0)}/{floors[one]}" for one in floors)
    lines.append(f"{name}: populations read (seen/floor): {counts}.")
    lines.append(POLICY)
    return "\n".join(lines)
