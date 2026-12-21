"""One parser for test identity: the pytest node id, split where pytest splits it.

Twenty-one files re-derived this, and the re-derivations disagree. `nodeid.split("::")` looks
obviously right and is wrong twice over:

- a parametrised id keeps its parameters verbatim, and a parameter may contain anything the test
  author wrote -- including `::` -- so the separator to split on is the *last* one outside
  brackets, never every one (`test_one[1-a::b]` is one test, not three);
- the file is everything before the first separator, so an id that names only a file (how pytest
  reports a collection error: `ERROR tests/test_x.py - TypeError`) addresses no test at all, and a
  tool that assumes otherwise attributes a failure to the wrong test.

Vitest's row identity is *not* here yet. Its facts live in
`harness/bin/tdt_test_visibility/vitest_identity.py` with the package that ingests them, and a
copy here would be a second implementation with no importer until that package moves.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

__all__ = ["NodeId", "file_of", "parse", "spotted_nodeids"]

#: How pytest's short summary names what it found: `FAILED path::test`, `ERROR path`.
_SPOTTED = re.compile(r"^(?:FAILED|ERROR)\s+(\S+)", re.M)


@dataclass(frozen=True)
class NodeId:
    """One node id, in the three parts a tool ever needs from it."""

    file: str
    classes: tuple[str, ...]
    #: The last separator-segment verbatim: the test's name and any parameters pytest appended.
    name: str

    @property
    def address(self) -> str:
        """Everything after the file; `""` for an id that names only a file."""
        return "::".join((*self.classes, self.name))


def parse(nodeid: str) -> NodeId:
    """`"a/test_x.py::TestDesk::test_one[1-2]"` -> the file, the classes, the name as written."""
    parts = _split(nodeid.strip())
    if len(parts) == 1:
        return NodeId(parts[0], (), "")
    *classes, name = parts[1:]
    return NodeId(parts[0], tuple(classes), name)


def file_of(nodeid: str) -> str:
    """The path part of a node id."""
    return parse(nodeid).file


def spotted_nodeids(output: str) -> list[str]:
    """Every identity pytest's short summary named, in the order it named them."""
    return _SPOTTED.findall(output)


def _split(nodeid: str) -> list[str]:
    """`::`-separated segments, split only outside `[...]` so parameters stay one piece."""
    segments: list[str] = []
    start = 0
    index = 0
    depth = 0
    while index < len(nodeid):
        char = nodeid[index]
        if char == "[":
            depth += 1
        elif char == "]" and depth:
            depth -= 1
        elif depth == 0 and char == ":" and nodeid.startswith("::", index):
            segments.append(nodeid[start:index])
            index += 2
            start = index
            continue
        index += 1
    segments.append(nodeid[start:])
    return segments
