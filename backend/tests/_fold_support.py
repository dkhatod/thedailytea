"""The fixtures the fold proves itself on: one page stated as it prints, and a thin one.

Moved out of `test_composition_fold.py` unchanged (TASK-DK0286: that file is at its ceiling). These
are helpers, not tests: the pages a fold is given, stated the way the pass states them.
"""

from __future__ import annotations

from typing import Any

from app.composition.intent.folding import PageIdentity, candidate_key, text_digest
from app.composition.intent.geometry import A4
from app.composition.intent.pagination import Fitted, PageFit
from app.composition.intent.terms import Reason

__all__ = ["fit_with", "fold_key", "folded", "owners", "stated", "stated_fold", "thin"]


def owners(*kinds: str, story: str = "lead") -> dict[int, tuple[str, str, str | None]]:
    """The owner map `contract._story_key` builds: one story, one kind per block."""
    return {block: (story, kind, None) for block, kind in enumerate(kinds)}


def stated(
    blocks: tuple[int, ...],
    *,
    box: Any = A4,
    words: str = "the printed words",
    fragments: tuple[tuple[int, int, int], ...] = (),
    devices: tuple[str, ...] = (),
    role: str = "reading",
    furniture: tuple[str, ...] = (),
    head: tuple[str, ...] = (),
    stubs: tuple[int, ...] = (),
) -> PageIdentity:
    """One page stated as it prints: a digest per block, and what the page adds around them.

    Every field is a keyword so a test can change one input and keep the rest — that is the shape
    of this section: same indices, same box, one different fact. `stubs` is the blocks a front
    page prints as note rows; a reading page prints the same rows as body. `head` is the three text
    digests the page prints above its body, taken from `head_digests` so a test states the head the
    way the pass does.
    """
    printed = tuple((block, text_digest(words)) for block in blocks)
    return PageIdentity(
        blocks=printed,
        fragments=fragments,
        devices=devices,
        role=role,
        furniture=furniture,
        head=head,
        stubs=stubs,
        box=box.as_dict(),
    )


def fold_key(*pages: PageIdentity) -> str:
    """The key a fold of these pages is filed under, built the way `earn_pages` builds it."""
    merged = pages[0]
    for page in pages[1:]:
        merged = merged.merged_with(page)
    return candidate_key(merged)


def stated_fold(**overrides: Any) -> dict[int, PageIdentity]:
    """The two pages `fit_with` describes, stated: page 1 holds blocks 0 and 1, page 2 holds 2."""
    return {1: stated((0, 1), **overrides), 2: stated((2,), **overrides)}


def fit_with(pages: tuple[float, ...], *, reason: str = "break.capacity") -> PageFit:
    """A full first page, then one thin page per number: the shape the fold pass is given."""
    rows = [Fitted(1, (0, 1), A4.capacity(1) - 40.0, 0.0, Reason("break", reason, {}))]
    for number, used in enumerate(pages, start=2):
        rows.append(Fitted(number, (number,), used, 0.0, Reason("break", reason, {})))
    return PageFit(tuple(rows), ())


def folded(earned: PageFit) -> list[Any]:
    return [finding for finding in earned.findings if finding.code == "page.folded"]


def thin(earned: PageFit) -> list[Any]:
    return [finding for finding in earned.findings if finding.code.startswith("page.thin")]
