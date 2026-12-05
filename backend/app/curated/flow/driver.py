"""Drive sections through a pour, applying the section tempo rule."""

from collections import deque
from collections.abc import Sequence
from dataclasses import replace
from typing import Protocol

from .section_types import Section
from .tempo import waiting_after


class SectionPour(Protocol):
    def section(
        self, section: Section, *, last: bool = False, yields: bool = False
    ) -> Section | None: ...


def _hollow(state: SectionPour) -> bool:
    """Whether the page in hand left more than a quarter of its body empty.

    A section that lost art to the picture guard leaves a hollow page. The next
    section starts on that foot instead of opening another short page.
    """
    page = getattr(state, "page", None)
    top, bottom = getattr(state, "top", 0), getattr(state, "bottom", 0)
    if (
        page is None
        or getattr(page, "air", False)
        or not getattr(page, "primitives", ())
        or bottom <= top
    ):
        return False
    deepest = max(one.y_px + one.h_px for one in page.primitives)
    return (bottom - deepest) / (bottom - top) > 0.25


def drive(state: SectionPour, sections: Sequence[Section]) -> None:
    """Place sections in order, yielding a notice run to the next section once."""
    todo = deque(sections)
    settled: set[int] = set()
    while todo:
        section = todo.popleft()
        after = list(todo)
        wait = waiting_after(section, after) if id(section) not in settled else None
        rest = state.section(section, last=not todo, yields=wait is not None)
        # A hollow page takes the next section (the fit law, §15 rule 2) - unless the next one
        # prints on its own ground: a stock plate is a page of its own by design, and sharing
        # it turned a Local page dark and drew Anime's head across the agenda's last rows
        # (1 Dec a4 p10). The ground is the page's, so the page is the section's.
        if (
            todo
            and _hollow(state)
            and getattr(todo[0], "starts_page", False)
            and not getattr(todo[0], "stock", False)
            and not todo[0].air
        ):
            todo[0] = replace(todo[0], starts_page=False)
        if rest is not None and wait is not None:
            run = [todo.popleft() for _ in range(wait + 1)]
            settled.update(id(one) for one in (rest, *run[:-1]))
            todo.extendleft(reversed([run[-1], rest, *run[:-1]]))
