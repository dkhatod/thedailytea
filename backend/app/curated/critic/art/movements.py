"""Movements are contiguous: a dark run does not interleave with the paper's cream pages.

`docs/art-direction.md` §4: "A dark-stock run is one movement. It does not interleave with
paper pages." The 1 December 2026 paper broke it: pages 9 to 11 print the Watching flag, and
pages 10 and 11 came out cream, repeating rows the dark page already carried (the manager's
morning review).

The rule reads what the page prints, never a section id: a page's **flag** is the words its
running head or its movement opener sets (`head:*` group, or the `masthead` role). Pages that
print one flag are one movement, and the rule asks two questions of the group — one ground,
and one run — so a new section is a new flag and no new code.
"""

from __future__ import annotations

from collections.abc import Iterator

from app.curated.contracts.page_plan import Page

from ..rules.rule_finding import Context, RuleRow
from .art_finding import row, words_of
from .ghost import FLAG_ROLE, HEAD_STEMS


def flag_of(ctx: Context, page: Page) -> str | None:
    """The words a page sets as its flag: its running head, or a movement opener's own name.

    Two rows print a flag, and both are stated on the plan: the running head, which the
    compositor stamps with a `head:*` group (`critic.piece.FURNITURE_GROUPS`), and a movement
    opener's name, which prints in the `masthead` role. A desk's meta line also carries
    `label` and is not a flag, which is why the group stamp and the role decide it, never the
    words themselves.
    """
    del ctx  # the flag is what the plan stamps, not what the frame says
    words: list[str] = []
    for primitive in page.primitives:
        if primitive.type not in ("text", "rows"):
            continue
        stamped = (primitive.group_id or "").split(":", 1)[0] in HEAD_STEMS
        if not stamped and primitive.role != FLAG_ROLE:
            continue
        text = words_of(primitive)
        if text:
            words.append(text)
    return " ".join(words).strip().casefold() or None


def movements(ctx: Context) -> list[RuleRow]:
    """Every movement whose pages print on two grounds, and every movement another one breaks."""
    rows: list[RuleRow] = []
    groups: dict[str, list[Page]] = {}
    for page in ctx.plan.pages:
        flag = flag_of(ctx, page)
        if flag is not None:
            groups.setdefault(flag, []).append(page)
    for flag, pages in sorted(groups.items()):
        if len(pages) < 2:
            continue
        if len({page.stock for page in pages}) > 1:
            wanted = _ground_of(pages)
            for page in pages:
                if page.stock == wanted:
                    continue
                rows.append(
                    row(
                        ctx,
                        "movements.stock_breaks",
                        page.n,
                        flag=flag,
                        expected="stock" if wanted else "paper",
                        observed="stock" if page.stock else "paper",
                    )
                )
    for flag, page in _interrupted(groups):
        rows.append(row(ctx, "movements.interrupted", page.n, flag=flag))
    return rows


def _ground_of(pages: list[Page]) -> bool:
    """The ground a movement prints on: its opener's, because the opener states the movement.

    Art-direction §4 gives each movement one stock, and the page that opens it is the page
    that says which. A movement whose later pages leave the ground has not "voted" for a new
    one: pages 10 and 11 of 1 December are cream because a continuation ignored the run, not
    because the run turned light.
    """
    return pages[0].stock


def _interrupted(groups: dict[str, list[Page]]) -> Iterator[tuple[str, Page]]:
    """Every page whose movement a page of another movement stands before.

    The plan is one order. A movement is interrupted when a page of a *different* movement
    sits between two of its pages: the later page reopens the run, and it is the page the
    reader has to re-read. A page that states no flag at all is not an interruption —
    `ghost.absent` already names a page with no running head — so the gap is charged once.
    """
    owner: dict[int, str] = {}
    for flag, pages in groups.items():
        for page in pages:
            owner[page.n] = flag
    for flag, pages in sorted(groups.items()):
        previous: int | None = None
        for page in pages:
            if previous is not None and page.n != previous + 1:
                between = range(previous + 1, page.n)
                if any(owner.get(number) not in (None, flag) for number in between):
                    yield flag, page
            previous = page.n


__all__ = ["flag_of", "movements"]
