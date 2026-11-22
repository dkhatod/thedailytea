"""Drive sections through a pour, applying the section tempo rule."""

from collections import deque
from collections.abc import Sequence
from typing import Protocol

from .section_types import Section
from .tempo import waiting_after


class SectionPour(Protocol):
    def section(
        self, section: Section, *, last: bool = False, yields: bool = False
    ) -> Section | None: ...


def drive(state: SectionPour, sections: Sequence[Section]) -> None:
    """Place sections in order, yielding a notice run to the next section once."""
    todo = deque(sections)
    settled: set[int] = set()
    while todo:
        section = todo.popleft()
        after = list(todo)
        wait = waiting_after(section, after) if id(section) not in settled else None
        rest = state.section(section, last=not todo, yields=wait is not None)
        if rest is not None and wait is not None:
            run = [todo.popleft() for _ in range(wait + 1)]
            settled.update(id(one) for one in (rest, *run[:-1]))
            todo.extendleft(reversed([run[-1], rest, *run[:-1]]))
