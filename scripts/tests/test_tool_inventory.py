"""Every make target is in the catalogue, in the kit, or on the frozen list — nowhere invisible.

A tool nobody is told about is a tool that does not exist: a lane spent **six greps** on a surface
`make find` answers in 0.2 s, another rebuilt page-crop arithmetic by hand, and
`make lanes --release` was invoked wrong twice. So the tools a lane can run are classified in
exactly three places, and this test asks the one question none of them can ask about itself — *is
every target in one of them?*

- **the catalogue** (`scripts/explain_gates.py`, read by `make explain`): every gate, with the
  decision it changes and the smallest fix. Tracked, and re-derived by `test_explain.py`.
- **the kit** (`harness-local/agent-workflow/briefs/HEAD.md`): five question → command pairs, the
  shelf a lane can actually hold. Gitignored by design, so this test skips that half in a fresh
  clone and says so rather than passing quietly.
- **`UNCLASSIFIED_TODAY`**: the frozen list of targets in neither — the debt the `catalogue-drift`
  lane is paying down. This test does not judge which of them is a gate (that is the census's job);
  it only stops the debt growing, and fails when a line here is *already* classified so it cannot
  rot.

Reverting this file leaves the tree unchanged; reverting the kit (or the catalogue entries the
frozen list excuses) makes `test_the_union_covers_every_target` or
`test_the_kit_is_five_runnable_pairs` red.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))

import explain_gates  # noqa: E402  # pyrefly: ignore[missing-import]

MAKEFILE = REPO / "Makefile"
KIT_DOC = REPO / "harness-local" / "agent-workflow" / "briefs" / "HEAD.md"


# --- the three sources, each read by its own shape ---------------------------------------------


def _targets() -> set[str]:
    """Every Makefile target that has a recipe: the universe a lane can actually type.

    Same grammar as `test_explain.py` (make's own: a conditional or comment may sit between
    recipe lines), and a target with no recipe — an alias like `docs` — is not a command.
    """
    recipe: dict[str, list[str]] = {}
    current: str | None = None
    for line in MAKEFILE.read_text().splitlines():
        if line.startswith("\t") and current:
            recipe[current].append(line.strip())
            continue
        if current and re.match(r"^(?:ifeq|ifneq|ifdef|ifndef|else|endif)\b|^\s*(?:#|$)", line):
            continue
        current = None
        match = re.match(r"^([A-Za-z0-9_.-]+)\s*:\s*(.*)$", line)
        if match:
            current = match.group(1)
            recipe.setdefault(current, [])
    return {target for target, lines in recipe.items() if lines}


def _catalogued() -> set[str]:
    """Ids the catalogue explains *and* that are make targets (`prep` entries count)."""
    return {gate.id for gate in explain_gates.GATES} & _targets()


def _kit() -> list[tuple[str, str, str]]:
    """(question, target, command) for each kit line: `- does X exist? → `make find ...``."""
    if not KIT_DOC.exists():
        return []
    pairs: list[tuple[str, str, str]] = []
    for line in KIT_DOC.read_text().splitlines():
        match = re.match(r"^- (.+?) → `(make [a-z][a-z0-9-]*[^`]*)`", line)
        if match:
            pairs.append((match.group(1), match.group(2).split()[1], match.group(2)))
    return pairs


#: Targets no tracked source classifies. Owned by the `catalogue-drift` lane: delete a line when its
#: catalogue entry or declared-non-gate line lands, and the failure below tells you which.
UNCLASSIFIED_TODAY = frozenset(
    {
        "concepts",
        "cost",
        "defect-replay",
        "dev-api",
        "dev-web",
        "dev-worker",
        "docs-validate",
        "explain",
        "faces",
        "find",
        "flake-quarantine",
        "friction",
        "lanes",
        "mem-map",
        "mttc",
        "mutation-score",
        "reel",
        "reel-serve",
        "reel-tests",
        "reel-warm",
        "setup",
        "setup-browsers",
        "setup-check",
        "test-value",
        "verdict",
        "visibility-ingest",
        "visibility-report",
    }
)


# --- the tests -----------------------------------------------------------------------------------


def test_the_frozen_list_is_exactly_what_the_catalogue_leaves_unclassified() -> None:
    """Nothing new becomes invisible, and nothing stays on the list after it is classified."""
    unclassified = _targets() - _catalogued()
    assert unclassified == UNCLASSIFIED_TODAY, (
        f"new and unclassified (add a catalogue entry, or declare it not a gate): "
        f"{sorted(unclassified - UNCLASSIFIED_TODAY)}; "
        f"classified since (delete the line from UNCLASSIFIED_TODAY): "
        f"{sorted(UNCLASSIFIED_TODAY - unclassified)}"
    )


def test_the_union_covers_every_target() -> None:
    """The rule in one line: catalogue, kit and frozen list together cover every target."""
    kit = {target for _, target, _ in _kit()}
    covered = _catalogued() | kit | UNCLASSIFIED_TODAY
    assert covered >= _targets(), f"in no source at all: {sorted(_targets() - covered)}"


def test_the_kit_is_five_runnable_pairs() -> None:
    """Five, all real targets, no repeats: a kit with a dead invocation is worse than none.

    Three wrong invocations shipped in one night (`make sabotage ARGS=`, `make lanes --release`,
    `make friction OBS=`), so a sixth pair — or a seventh — is the defect this catches before a lane
    copies it at 2 a.m.
    """
    if not KIT_DOC.exists():
        pytest.skip(f"{KIT_DOC.relative_to(REPO)} is gitignored: a fresh clone cannot see the kit")
    pairs = _kit()
    assert len(pairs) == 5, f"the kit is five pairs, not {len(pairs)}: {pairs}"
    targets, questions = [target for _, target, _ in pairs], [question for question, _, _ in pairs]
    assert len(set(questions)) == len(questions), f"one question asked twice: {questions}"
    unknown = sorted(set(targets) - _targets())
    assert not unknown, f"the kit names targets this Makefile does not have: {unknown}"
