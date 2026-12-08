"""The font width table the composer measures with (plan §2.6, interface item 3).

A table states the advance of every codepoint in **font units**, the em they divide,
and the file they were read from. Font units, not thousandths of an em: the font
scout measured the rounding at 0.6-0.7 px per title line, most of step 1's 1 px
budget before kerning (`harness-local/agent-workflow/evidence/dk0370/font-cuts.md`).
"""

from __future__ import annotations

import copy
import json
from collections.abc import Mapping
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any, NamedTuple

from app.curated.errors import Refusal

#: Where the committed tables live: one JSON file per cut, named by cut id.
TABLES = Path(__file__).parent / "metrics"

#: The last resort every cut ends at: the reader's system emoji and CJK faces, at one em.
#: It is not a shipped file, so nothing measures it from a font; the convention is the
#: measurement (page kit §3, and the owner's rule that a refusal names what it lacked).
WIDE = "wide"


class MetricsError(Refusal):
    """A cut cannot be measured: no table, or no advance for a codepoint."""


class Span(NamedTuple):
    """A run of codepoints that all take one advance: how a table states a whole script.

    A system face we do not ship has no file to read advances from, so the table states the
    convention instead: every emoji is one em wide, every ideograph is one em square. That
    is a measurement with a reason, not a guess, and it is one line per run rather than
    forty thousand lines of the same number.
    """

    first: int
    last: int
    advance: int


@dataclass(frozen=True)
class Cut:
    """One width table's advances, and the em they are stated in.

    A cut read from a shipped font states `advances`, the file and its hash. A cut that
    measures a face we do not ship — the reader's own emoji and CJK faces — states `spans`
    instead: whole runs of codepoints at one advance, with no file to hash.

    A cut may name a `fallback`: the table that measures a character this one lacks. The
    chain is short and it is data, because the reader's `@font-face` stack names the same
    fallback, and one file decides both (§2.6). Every chain ends at `wide`, the system's
    own emoji and CJK faces: a title with a bell composes instead of refusing.
    """

    cut: str
    upem: int
    advances: Mapping[int, int]
    source: str
    sha256: str = ""
    cap_height: int | None = None
    """The face's cap height in font units, read from the file's OS/2 `sCapHeight`: a
    typographer's drop cap is sized by it, never by a literal ratio (NR1d item 0b). None on
    a table generated before the metric existed."""
    fallback: Cut | None = None
    spans: tuple[Span, ...] = ()

    @property
    def cap_ratio(self) -> float | None:
        """The cap height as a share of the em, or None when the table states none."""
        if self.cap_height is None or self.upem <= 0:
            return None
        return self.cap_height / self.upem

    def advance(self, char: str) -> float:
        """The advance of one character in *this* table's units, from the first table that has it.

        A fallback table states units in its own em, so its advance is converted here: the
        chain sums in one em, or two fonts with different upems would add nonsense.
        """
        units = self._units(char)
        if units is not None:
            return float(units)
        if self.fallback is not None:
            return self.fallback.advance(char) * self.upem / self.fallback.upem
        if self.cut != WIDE:
            # `_cut`, not `load_cut`: the chain's own lookups must not pay a copy, and nothing
            # here mutates the table it reads.
            wide = _cut(WIDE)
            return wide.advance(char) * self.upem / wide.upem
        # Nothing in the chain measures it (a code snippet's `\u21a9`, an uncommon arrow): a
        # real paper may not refuse over one character. It is set at one em - a documented
        # assumption, not a guess - and `break_lines` records the character as a reason, so a
        # reader sees why the glyph is a box.
        return float(self.upem)

    def has(self, char: str) -> bool:
        """Whether some table in this chain measures `char`."""
        if self._units(char) is not None:
            return True
        if self.fallback is not None and self.fallback.has(char):
            return True
        return self.cut != WIDE and _cut(WIDE).has(char)

    def _units(self, char: str) -> int | None:
        """This table's own advance for `char`, from its codepoints and then its spans."""
        codepoint = ord(char)
        if codepoint in self.advances:
            return self.advances[codepoint]
        for span in self.spans:
            if span.first <= codepoint <= span.last:
                return span.advance
        return None


@cache
def _cut(cut_id: str, directory: Path = TABLES) -> Cut:
    """The committed table itself, as the cache keeps it: one object per cut."""
    return _load(cut_id, directory, seen=())


def load_cut(cut_id: str, directory: Path = TABLES) -> Cut:
    """Read the committed table for `cut_id`, or raise `MetricsError`.

    A cut the style names and no table measures is an error, never a fallback
    (§2.6): the server must measure the file the reader draws.

    A caller gets its own copy. `Cut` is frozen, but its `advances` are a dict, and this is a
    process-wide cache: a caller that edited one advance (a test breaking one on purpose)
    would change every line measured after it, so the suite would pass alone and fail in a
    shuffled order (round 7). A caller that needs many measures caches its own cuts and pays
    for the copy once.
    """
    return copy.deepcopy(_cut(cut_id, directory))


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
    missing = {"cut", "upem", "source"} - set(raw)
    if missing:
        raise MetricsError(f"{path.name} lacks {sorted(missing)}")
    if raw["cut"] != cut_id:
        raise MetricsError(f"{path.name} states the cut `{raw['cut']}`, not `{cut_id}`")
    upem = raw["upem"]
    if not isinstance(upem, int) or upem <= 0:
        raise MetricsError(f"{path.name} has no usable upem: {upem!r}")
    advances = {int(codepoint): int(units) for codepoint, units in raw.get("advances", {}).items()}
    spans = _spans(path, raw.get("ranges", []))
    if not advances and not spans:
        raise MetricsError(f"{path.name} measures no codepoint and states no range")
    # A table read from a file states the file's hash, so an edit to either cannot pass
    # unseen. A table that states a convention has no file to hash: the numbers are the file.
    if not spans and not str(raw.get("sha256", "")).strip():
        raise MetricsError(f"{path.name} names a font file but states no sha256")
    fallback = raw.get("fallback")
    return Cut(
        cut=cut_id,
        upem=upem,
        advances=advances,
        source=str(raw["source"]),
        sha256=str(raw.get("sha256", "")),
        cap_height=int(raw["cap_height"]) if raw.get("cap_height") is not None else None,
        fallback=_load(str(fallback), directory, seen) if fallback else None,
        spans=spans,
    )


def _spans(path: Path, raw: Any) -> tuple[Span, ...]:
    """The runs of codepoints a table states, refusing one that could never match."""
    if not isinstance(raw, list):
        raise MetricsError(f"{path.name} states ranges that are not a list")
    spans: list[Span] = []
    for entry in raw:
        if not isinstance(entry, list) or len(entry) != 3:
            raise MetricsError(f"{path.name} states a range that is not [first, last, advance]")
        first, last, advance = (int(value) for value in entry)
        if not 0 <= first <= last <= 0x10FFFF or advance < 0:
            raise MetricsError(f"{path.name} states the range {entry} it could never measure")
        spans.append(Span(first, last, advance))
    return tuple(spans)
