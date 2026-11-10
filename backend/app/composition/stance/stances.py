"""The stance: the model of one paper's voice.

Docs: `docs/paper-stance-build.md` §"The stance file" and §"2. Resolve the
stance". ADR: `docs/adr/0072-composition-architecture-draft.md` §6, milestone
F1. This module is the type; `stance_file` is the TOML it is written in.

A stance says what ink, what type, what measure, which pages, which devices and
how much gesture this paper may spend today. The engine reads stances as data:
adding a stance is a file, not a code path.

The two registries below are the closed set of what a stance may name. A typo
must not pass as a default (the plugin manifest sets the same rule), so the
loader refuses a name it does not recognise instead of guessing.

A stance may permit a device that no renderer draws yet. The registry records
what the *paper* can print, not what today's renderer happens to implement;
refusing an unimplemented device here would mean editing every stance file when
a renderer lands, which is data churn for a code fact. F5 refuses to draw it.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

from app.composition.stance.typography import SCALE_CODES, Measure, Scale

# The seven page archetypes and what earns each (docs/paper-pages.md). F2 owns
# their furniture and refusals; naming them here is what lets a stance say
# which pages it may print, and lets the loader refuse a page that does not
# exist. Adding an eighth archetype is a deliberate act.
ARCHETYPES: Final[Mapping[str, str]] = {
    "front": "page one: one lead, a deck, a rail of the day, at most one figure",
    "feature": "a read that deserves a page, with a plate or a pull quote",
    "reading": "a continuation with enough text to hold the measure",
    "catch-up": "two or more stories in flight, continuations only",
    "briefs": "five or more short items, or a digest",
    "department": "a block with a media scope: tiles, a count, one line of context",
    "close": "the last page: an end mark, what was spent, what was held",
}

# The closed set of devices a page may carry. A banker (F3) may offer only
# these; a stance decides which of them this paper's voice will use.
DEVICES: Final[Mapping[str, str]] = {
    "band": "the reversed band that carries one sentence",
    "placard_index": "the placard index at the foot: what else is on the sheet",
    "pull_quote": "a sentence from the story set across the measure",
    "statistic": "one figure the story states, lifted out with its unit",
    "margin_note": "a note in the outer margin, beside the text it serves",
    "picture": "a photograph inside the measure",
    "plate": "a photograph that fills the measure",
    "photo_essay": "a page whose reading is its pictures",
    "cover_rack": "a rack of small covers, for a day of many sources",
}

# The stance file has two gesture keys, `gestures_up_to_6_pages` and
# `gestures_up_to_16`, so where a short edition becomes a long one is part of
# the file format, not a per-stance setting.
SHORT_EDITION_PAGES: Final = 6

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

    def permits(self, device: str) -> bool:
        """True if this stance's voice uses `device`."""
        return device in self.devices
