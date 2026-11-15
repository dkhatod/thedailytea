"""The font width table the composer measures with (plan §2.6, interface item 3).

A table states the advance of every codepoint in **font units**, the em they divide,
and the file they were read from. Font units, not thousandths of an em: the font
scout measured the rounding at 0.6-0.7 px per title line, most of step 1's 1 px
budget before kerning (`harness-local/agent-workflow/evidence/dk0370/font-cuts.md`).
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

#: Where the committed tables live: one JSON file per cut, named by cut id.
TABLES = Path(__file__).parent / "metrics"


class MetricsError(ValueError):
    """A cut cannot be measured: no table, or no advance for a codepoint."""


@dataclass(frozen=True)
class Cut:
    """One static font file's advances, and the em they are stated in.

    A cut may name a `fallback`: the table that measures a character this one lacks. The
    chain is short and it is data, because the reader's `@font-face` stack names the same
    fallback, and one file decides both (§2.6).
    """

    cut: str
    upem: int
    advances: Mapping[int, int]
    source: str
    sha256: str
    fallback: Cut | None = None

    def advance(self, char: str) -> float:
        """The advance of one character in *this* table's units, from the first table that has it.

        A fallback table states units in its own em, so its advance is converted here: the
        chain sums in one em, or two fonts with different upems would add nonsense.
        """
        if ord(char) in self.advances:
            return float(self.advances[ord(char)])
        if self.fallback is not None:
            return self.fallback.advance(char) * self.upem / self.fallback.upem
        raise MetricsError(f"cut `{self.cut}` has no advance for {char!r} (U+{ord(char):04X})")

    def has(self, char: str) -> bool:
        """Whether some table in this chain measures `char`."""
        return ord(char) in self.advances or (self.fallback is not None and self.fallback.has(char))


@cache
def load_cut(cut_id: str, directory: Path = TABLES) -> Cut:
    """Read the committed table for `cut_id`, or raise `MetricsError`.

    A cut the style names and no table measures is an error, never a fallback
    (§2.6): the server must measure the file the reader draws.
    """
    return _load(cut_id, directory, seen=())


def _load(cut_id: str, directory: Path, seen: tuple[str, ...]) -> Cut:
    """Read one table, and the table it falls back to, refusing a loop when it loads."""
    if cut_id in seen:
        raise MetricsError(f"fallback loop: {' -> '.join((*seen, cut_id))}")
    path = directory / f"{cut_id}.json"
    if not path.is_file():
        raise MetricsError(f"no width table for cut `{cut_id}`: expected {path}")
    return _read(path, cut_id, directory, (*seen, cut_id))


def _read(path: Path, cut_id: str, directory: Path, seen: tuple[str, ...]) -> Cut:
    """Validate one table file. A malformed table is refused when it loads."""
    raw: dict[str, Any] = json.loads(path.read_text())
    missing = {"cut", "upem", "advances", "source", "sha256"} - set(raw)
    if missing:
        raise MetricsError(f"{path.name} lacks {sorted(missing)}")
    if raw["cut"] != cut_id:
        raise MetricsError(f"{path.name} states the cut `{raw['cut']}`, not `{cut_id}`")
    upem = raw["upem"]
    if not isinstance(upem, int) or upem <= 0:
        raise MetricsError(f"{path.name} has no usable upem: {upem!r}")
    advances = {int(codepoint): int(units) for codepoint, units in raw["advances"].items()}
    if not advances:
        raise MetricsError(f"{path.name} measures no codepoint")
    fallback = raw.get("fallback")
    return Cut(
        cut=cut_id,
        upem=upem,
        advances=advances,
        source=str(raw["source"]),
        sha256=str(raw["sha256"]),
        fallback=_load(str(fallback), directory, seen) if fallback else None,
    )
