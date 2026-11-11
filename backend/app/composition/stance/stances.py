"""The stance: the model of one paper's voice.

Docs: `docs/paper-stance-build.md` §"The stance file" and §"2. Resolve the
stance". ADR: `docs/adr/0072-composition-architecture-draft.md` §6, milestone
F1. This module is the type; `stance_file` is the TOML it is written in.

A stance says what ink, what type, what measure, which pages, which devices and
how much gesture this paper may spend today. The engine reads stances as data:
adding a stance is a file, not a code path.

The closed sets a stance may name — the page archetypes, the devices, the
short-edition cut — are `registry`, not this module: they are what the paper can
print, and a stance chooses from them. This module is the chosen result.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from app.composition.stance.measure import Measure
from app.composition.stance.registry import SHORT_EDITION_PAGES
from app.composition.stance.typography import SCALE_CODES, Scale

# The closed set of codes the loader raises. The typography codes from
# `SCALE_CODES` pass through unchanged, so a stance below the floor is refused
# with `below_floor` and not with a stance-shaped paraphrase of it.
_OWN_CODES: Final[frozenset[str]] = frozenset(
    {
        "unreadable",
        "missing_key",
        "unknown_key",
        "bad_value",
        "bad_text",
        "bad_ink",
        "unknown_archetype",
        "unknown_refusal",
        "unknown_device",
        "contradiction",
        "name_mismatch",
    }
)
STANCE_CODES: Final[frozenset[str]] = _OWN_CODES | SCALE_CODES


@dataclass(frozen=True)
class StanceError(Exception):
    """A refused stance, as data. Never a bare message.

    Same shape as every other reason in the paper — `{kind, code, params}` — so
    a build log, a test and a reader-facing message can all come from one
    object. `code` is in `STANCE_CODES`; `params` names the file key or the
    step, so the refusal points at one place in one file.
    """

    code: str
    params: dict[str, object]
    kind: str = "stance"

    @property
    def reason(self) -> dict[str, object]:
        """The refusal as a plain dict, for a build log or an API body."""
        return {"kind": self.kind, "code": self.code, "params": dict(self.params)}

    def __str__(self) -> str:
        return f"{self.kind}/{self.code}: {self.params}"


@dataclass(frozen=True, slots=True)
class GestureBudget:
    """How many gestures an edition of a given length may spend.

    A gesture is one loud page: the turn, a plate, a display lead. The budget
    grows with the length of the edition and then stops, because surprise on
    every page is the same as none (docs/paper-north-star.md, beat 4).
    """

    short: int
    long: int

    def gestures(self, pages: int) -> int:
        """The budget for an edition of `pages` pages. `pages` is at least 1."""
        return self.short if pages <= SHORT_EDITION_PAGES else self.long


@dataclass(frozen=True, slots=True)
class Stance:
    """One paper's voice. Immutable: a re-roll produces another `Stance`."""

    name: str
    label: str
    thesis: str
    ink: str
    paper: str
    accent: str
    scale: Scale
    measure: Measure
    pages: tuple[str, ...]
    refuses: tuple[str, ...]
    devices: frozenset[str]
    air: GestureBudget
    # The two facts a voice carries that no size can: the head's face and the column's
    # alignment. Both are declared in the file — `[type] title_italic`, `[measure] justify` —
    # and both are read by the renderer, which sets `font-style` and `text-align` from them.
    # A stance that says nothing is roman and justified, the paper's craft rule.
    #
    # They live here and not in `Scale`/`Measure` because neither is validated the way a size
    # or a floor is: they choose, they are not checked (docs/studies/directions-scale.html
    # sheet 4, lines 86-87).
    title_italic: bool = False
    justify: bool = True

    def permits(self, device: str) -> bool:
        """True if this stance's voice uses `device`."""
        return device in self.devices
