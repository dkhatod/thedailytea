"""The brief tells a lane how to file friction, and a fresh clone carries it.

Six lanes hit real obstacles in one night and every complaint arrived in a chat
message: the inbox existed, no brief named it. The line lives in a gitignored
brief block, so this file parses that block, and the tracked home, and fails if
either stops naming the one pathless command.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
TRACKED = REPO / "harness" / "README.md"
BRIEF = REPO / "harness-local" / "agent-workflow" / "agent-protocol.md"
HYGIENE = REPO / "harness-local" / "agent-workflow" / "PIONEER-STANDARD.md"

# The command a brief carries: one line, no path, the observation as a variable.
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


def _require(path: Path) -> str:
    if not path.exists():
        pytest.skip(f"{path.name} is gitignored; the tracked home is held to it separately")
    return path.read_text(encoding="utf-8")


def test_brief_block_names_the_friction_command() -> None:
    block = _section(_require(BRIEF), "## Brief block")
    assert COMMAND.search(block), (
        "the brief block must name `make friction OBS='obstacle → cost → smallest fix'`"
    )
    assert SHAPE in block, "the command must carry the shape, so the first try is readable"
    assert "final report" in block, "a complaint saved for the final report is unowned"


def test_pioneer_brief_hygiene_names_the_friction_command() -> None:
    hygiene = _section(_require(HYGIENE), "### Brief hygiene")
    assert COMMAND.search(hygiene), (
        "the brief hygiene list must tell the manager to carry the friction command"
    )
    assert SHAPE in hygiene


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
        assert trap in text, f"the trap that cost a lane time is gone from the tracked home: {trap}"
