"""The product harness README tells a contributor how to file friction and carry the tool traps.

The tracked product page is the one home for that instruction; private workflow documents are
not product inputs, so this test reads only the tracked harness page.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TRACKED = REPO / "harness" / "README.md"

COMMAND = re.compile(r"make friction OBS=")
SHAPE = "obstacle → cost → smallest fix"


def _section(text: str, heading_prefix: str) -> str:
    """One heading's body: the line after it, up to the next heading at its depth or above."""
    lines = text.splitlines()
    start = next(
        (i for i, line in enumerate(lines) if line.strip().startswith(heading_prefix)),
        None,
    )
    assert start is not None, f"heading {heading_prefix!r} is gone"
    depth = len(lines[start].strip()) - len(lines[start].strip().lstrip("#"))
    body: list[str] = [lines[start]]
    for line in lines[start + 1 :]:
        stripped = line.lstrip()
        if stripped.startswith("#") and len(stripped) - len(stripped.lstrip("#")) <= depth:
            break
        body.append(line)
    return "\n".join(body)


def test_tracked_home_names_the_friction_command() -> None:
    section = _section(
        TRACKED.read_text(encoding="utf-8"), "## Report friction without creating work"
    )
    assert COMMAND.search(section), (
        "a fresh clone must carry the one pathless command, not only a path an agent must remember"
    )
    assert SHAPE in section
    assert "final report" in section, "the instruction says when to file, not only how"


def test_tracked_home_carries_the_known_traps() -> None:
    text = TRACKED.read_text(encoding="utf-8")
    for trap in ("no:cacheprovider", "PATH=<module>", "memguard.sh", "sed -n", "uv sync"):
        assert trap in text, (
            f"the trap that cost a contributor time is gone from the tracked home: {trap}"
        )
