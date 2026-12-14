"""Every make target is in the catalogue, in the kit, or on the frozen list — nowhere invisible.

A tool nobody is told about is a tool that does not exist: a lane spent **six greps** on a surface
`make find` answers in 0.2 s, another rebuilt page-crop arithmetic by hand, and
`make lanes --release` was invoked wrong twice. So the tools a lane can run are classified in
exactly three places, and this test asks the one question none of them can ask about itself — *is
every target in one of them?*

- **the catalogue** (`scripts/explain_gates.py`, read by `make explain`): every gate, with the
  decision it changes and the smallest fix. Tracked, and re-derived by `test_explain.py`.
- **the kit** (`docs/harness/HEAD.md`): five question → command pairs, the
  shelf a lane can actually hold. Tracked since 14 Dec, so a fresh clone reads the same five
  pairs a lane does.
- **the declarations** (`scripts/explain_targets.py`): every other target, as an alias that
  composes gates or a non-gate whose line says what it does and why it decides nothing. The
  `catalogue-drift` lane classified all 27 that were only on the frozen list, so the list is now
  empty and this test is the door a *new* target lands on: it is named until somebody decides.

`UNCLASSIFIED_TODAY` is the only frozen part left. Empty is the state to keep: a new target that
nobody classified fails by name, which is the debt growing — the one thing this test exists to
stop. It does not judge which of them is a gate (that is the census's job, in
`scripts/tests/test_explain_targets.py`).

Reverting this file leaves the tree unchanged; reverting the kit (or a declaration) makes
`test_the_union_covers_every_target` or `test_the_kit_is_five_runnable_pairs` red.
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
import explain_targets  # noqa: E402  # pyrefly: ignore[missing-import]

MAKEFILE = REPO / "Makefile"
#: Tracked since the standard moved (owner ruling, 14 Dec 2026): the kit is a page that ships now,
#: and the old `harness-local/` path is a three-line pointer that would parse as zero pairs.
KIT_DOC = REPO / "docs" / "harness" / "HEAD.md"


# --- the three sources, each read by its own shape ---------------------------------------------


def _targets() -> set[str]:
    """Every Makefile target a lane can type: recipes and prerequisite-only aliases alike.

    The parser is `explain_targets.makefile_targets` — one owner for what a target is, so this
    inventory and the census cannot disagree about the universe they cover.
    """
    return set(explain_targets.makefile_targets(MAKEFILE.read_text()))


def _catalogued() -> set[str]:
    """Ids the catalogue explains *and* that are make targets (`prep` entries count)."""
    return {gate.id for gate in explain_gates.GATES} & _targets()


def _declared() -> set[str]:
    """Targets `explain_targets.py` classified without a catalogue entry: aliases and non-gates."""
    declared = {row.target for row in explain_targets.NON_GATES}
    return declared | {row.target for row in explain_targets.ALIASES}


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


#: Targets no tracked source classifies. Empty is the state to keep: every target this repository
#: can run is a gate in the catalogue, an alias, or a declared non-gate in
#: `scripts/explain_targets.py`. A new target lands HERE or in that module, and the failure below
#: names it either way — the debt may shrink, but it can never grow back silently.
UNCLASSIFIED_TODAY: frozenset[str] = frozenset()


# --- the tests -----------------------------------------------------------------------------------


def test_the_frozen_list_is_exactly_what_the_catalogue_leaves_unclassified() -> None:
    """Nothing new becomes invisible, and nothing stays on the list after it is classified."""
    unclassified = _targets() - _catalogued() - _declared()
    assert unclassified == UNCLASSIFIED_TODAY, (
        f"new and unclassified (add a catalogue entry, or declare it not a gate): "
        f"{sorted(unclassified - UNCLASSIFIED_TODAY)}; "
        f"classified since (delete the line from UNCLASSIFIED_TODAY): "
        f"{sorted(UNCLASSIFIED_TODAY - unclassified)}"
    )


def test_the_union_covers_every_target() -> None:
    """The rule in one line: catalogue, kit and declarations together cover every target."""
    kit = {target for _, target, _ in _kit()}
    covered = _catalogued() | kit | _declared() | UNCLASSIFIED_TODAY
    assert covered >= _targets(), f"in no source at all: {sorted(_targets() - covered)}"


def test_the_kit_is_five_runnable_pairs() -> None:
    """Five, all real targets, no repeats: a kit with a dead invocation is worse than none.

    Three wrong invocations shipped in one night (`make sabotage ARGS=`, `make lanes --release`,
    `make friction OBS=`), so a sixth pair — or a seventh — is the defect this catches before a lane
    copies it at 2 a.m.
    """
    if not KIT_DOC.exists():
        pytest.skip(f"{KIT_DOC.relative_to(REPO)} is absent: nothing to read the kit from")
    pairs = _kit()
    assert len(pairs) == 5, f"the kit is five pairs, not {len(pairs)}: {pairs}"
    targets, questions = [target for _, target, _ in pairs], [question for question, _, _ in pairs]
    assert len(set(questions)) == len(questions), f"one question asked twice: {questions}"
    unknown = sorted(set(targets) - _targets())
    assert not unknown, f"the kit names targets this Makefile does not have: {unknown}"
