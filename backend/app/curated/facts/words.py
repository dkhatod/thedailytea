"""How many words an item carries, and how long it takes to read them.

One number the paper states, cited so a later reader can move it: **238 words a
minute**, the meta-analytic mean for silent reading of English prose
(Brysbaert, "How many words do we read per minute? A review and meta-analysis of
reading rate", *Journal of Memory and Language* 109, 2019). The paper prints a
whole number of minutes, so a count becomes minutes by rounding **up**: a length
states how much of a sitting an item spends, and a part minute still spends one.
Overstating a length leaves a page short; understating it overfills a sitting.

A count is a count of whitespace-separated tokens. A script written without
spaces would be one token per paragraph, so a CJK body has no reading time under
this rule; no corpus item is one (`harness-local/agent-workflow/evidence/dk0371`).
That limit is stated rather than guessed at with a per-script table nobody has
measured here.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

#: Silent reading of English prose, words per minute (Brysbaert 2019).
READING_WORDS_PER_MINUTE = 238

#: Larger measurements are extraction or stream artefacts, not useful lengths.
MAX_READING_MINUTES = 180
MAX_STATED_MINUTES = 360

#: The block kinds whose words a reader reads as prose (`contracts.common.BlockKind`).
PROSE_KINDS = frozenset({"paragraph", "heading", "quote", "code", "list"})


def count_words(*parts: str | Sequence[str] | None) -> int:
    """The words in a text, in a list's items, or in any number of them together."""
    total = 0
    for part in parts:
        if part is None:
            continue
        if isinstance(part, str):
            total += len(part.split())
        else:
            total += sum(len(str(item).split()) for item in part)
    return total


def block_words(kind: str, text: str | None, items: Iterable[str] | None = None) -> int:
    """The words of one body block: its text, or a list's items, or nothing."""
    if kind not in PROSE_KINDS:
        return 0
    return count_words(text, list(items) if items else None)


def reading_minutes(words: int) -> int | None:
    """Minutes to read `words`, rounded up; `None` when there is nothing to read."""
    if words <= 0 or words > MAX_READING_MINUTES * READING_WORDS_PER_MINUTE:
        return None
    return -(-words // READING_WORDS_PER_MINUTE)


def stated_minutes(seconds: int | None) -> int | None:
    """A length the source states in seconds, in whole minutes, rounded up."""
    if seconds is None or seconds <= 0 or seconds > MAX_STATED_MINUTES * 60:
        return None
    return -(-seconds // 60)
