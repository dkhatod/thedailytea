"""The shared selection value returned by the python and frontend impact selectors."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field, replace

from . import selector_closure
from .obligations import Evaluation


@dataclass(frozen=True)
class Selection:
    """What a branch's change selects, and -- the honest half -- when it cannot be attributed.

    One value, two renderings: `impact-base` prints it and `verify-changed` runs it, so the command
    a lane is shown and the command a gate runs cannot disagree.
    """

    base: str
    changed: tuple[str, ...]
    tests: tuple[str, ...]
    universe: int
    importers: int
    cap_hit: tuple[str, ...] = ()
    fallback: str = ""
    rule: str = ""
    removed: tuple[str, ...] = ()
    data: tuple[str, ...] = ()
    runner: str = "pytest"
    obligation_eval: Evaluation = field(default_factory=Evaluation)
    reasons: tuple[tuple[str, str], ...] = ()

    def cap_cost(self) -> str:
        """The depth cap's cost in the words the verdict line prints, including a zero.

        A bound that is not printed reads as a proof: `tests 12 selected of 753` with 40 files
        dropped at the cap is a smaller claim than it looks, and the reader must be able to see it
        and the dropped files it names (bounded here; the full frontier is `cap_hit`).
        """
        if not self.cap_hit:
            return f"depth ≤ {selector_closure.MAX_TEST_DEPTH} dropped 0 file(s)"
        shown = ", ".join(self.cap_hit[:8])
        more = f" …and {len(self.cap_hit) - 8} more" if len(self.cap_hit) > 8 else ""
        return (
            f"depth ≤ {selector_closure.MAX_TEST_DEPTH} dropped {len(self.cap_hit)} file(s):"
            f" {shown}{more}"
        )

    def files_arg(self) -> str:
        """`make`'s `FILES=` argument as an argv word: `verify-changed` hands it to make directly.

        The quotes matter and they are *not* here on purpose: a child started without a shell takes
        `FILES="a b"` literally, quotes included, so the unquoted form is the one that runs.
        """
        return "FILES=" + " ".join(self.tests)

    def drop_owned(self, files: Sequence[str]) -> tuple[Selection, tuple[str, ...]]:
        """The selection without stage-owned test files, and the dropped paths."""
        drop = frozenset(files)
        dropped = tuple(path for path in self.tests if path in drop)
        if not dropped:
            return self, ()
        kept = tuple(path for path in self.tests if path not in drop)
        reasons = tuple((path, rule) for path, rule in self.reasons if path not in drop)
        return replace(self, tests=kept, reasons=reasons), dropped

    def command(self) -> str:
        """The same selection as the line a lane types, or `""` when it is empty.

        One join, two presentations: a shell strips the quotes, so the *printed* form carries them
        and the executed one does not. Two joins would be two renderings, and the day they
        disagreed a lane would be shown a command that is not the gate.
        """
        target = "tests-fe" if self.runner == "frontend" else "tests"
        return f'make {target} FILES="' + " ".join(self.tests) + '"' if self.tests else ""
