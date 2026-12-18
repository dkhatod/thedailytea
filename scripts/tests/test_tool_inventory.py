"""Every make target is in the catalogue or in the declarations — nowhere invisible.

A tool nobody is told about is a tool that does not exist: a lane spent **six greps** on a surface
`make find` answers in 0.2 s, another rebuilt page-crop arithmetic by hand, and
`make lanes --release` was invoked wrong twice. So the tools a lane can run are classified in
exactly two places, and this test asks the one question none of them can ask about itself — *is
every target in one of them?*

- **the catalogue** (`scripts/explain_gates.py`, read by `make explain`): every gate, with the
  decision it changes and the smallest fix. Tracked, and re-derived by `test_explain.py`.
- **the declarations** (`scripts/explain_targets.py`): every other target, as an alias that
  composes gates or a non-gate whose line says what it does and why it decides nothing. The
  `catalogue-drift` lane classified all 27 that were only on the frozen list, so the list is now
  empty and this test is the door a *new* target lands on: it is named until somebody decides.

`UNCLASSIFIED_TODAY` is the only frozen part left. Empty is the state to keep: a new target that
nobody classified fails by name, which is the debt growing — the one thing this test exists to
stop. It does not judge which of them is a gate (that is the census's job, in
`scripts/tests/test_explain_targets.py`).

`test_first_minute` asks the one question the two sources cannot: whether the door a cold export
opens onto (`make help`) is a static echo of the four agent verbs, one inventory pointer and the
question router, and names nothing that does not resolve.

Reverting this file leaves the tree unchanged; reverting a declaration makes
`test_the_union_covers_every_target` red. A `make help` that stops printing the door reds
`test_first_minute` by name.
"""

from __future__ import annotations

import re
import shlex
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import explain_gates  # noqa: E402  # pyrefly: ignore[missing-import]
import explain_targets  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

MAKEFILE = REPO / "Makefile"


# --- the two sources, each read by its own shape ----------------------------------------------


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
    """The rule in one line: catalogue and declarations together cover every target."""
    covered = _catalogued() | _declared() | UNCLASSIFIED_TODAY
    assert covered >= _targets(), f"in no source at all: {sorted(_targets() - covered)}"


# --- the first minute: the door, and what it must not become ------------------------------------

#: The one line the door adds for the inventory. `--map` is part of the pointer: `make explain`
#: alone prints the brief (counts, four exit codes, the doors), and a door naming the brief as
#: "every target" is the door pointing at the wrong page.
INVENTORY = "make explain ARGS=--map"
#: A door that repeats one verb has bought nothing, and a door with a dead row is worse than none.
MIN_COMMANDS = 3
#: The static door is six lines: four agent verbs, the inventory pointer and the question router.
MAX_LINES = 6


def _resolves(command: str) -> tuple[int, str]:
    """`(exit code, output)` for `make -n <command>`: does this line name a target that exists?

    `-n` prints the recipe instead of running it, so a green here costs a make parse, not a gate.
    Placeholders the door shows a reader (`<ref>`, `<file>`) are stood in for by a literal: the
    question is whether the *target and its arguments* resolve, not what the reader passes.
    """
    argv = [re.sub(r"<[^<>]+>", "HEAD~1", word) for word in shlex.split(command)]
    assert argv[0] == "make"
    make = shutil.which("make")
    assert make, "make is not on PATH: no door row can be checked"
    # argv is the block this repository committed, never input from a caller.
    done = proc.run([make, "-n", *argv[1:]], cwd=REPO, timeout=60)
    return done.code, str(done.stdout) + str(done.stderr)


def test_first_minute() -> None:
    """`make help` exits 0, prints the static door, and every command in it resolves.

    Measured on a cold export before this test existed: `make` ran `scripts/setup.sh` and stopped
    at rc 2, `make help` was `No rule to make target 'help'`, and `make explain` — the full
    inventory, and excellent — was announced by nothing. So the first reflex of every developer
    and most agents failed, and the door was only found by choosing to read a page.

    Both halves are held here and neither stands alone. A door naming a phantom is worse than no
    door (`scripts/impact.py` promised `make impact` from the day the target was missing, which is
    the story this file exists for), and a door that lists everything is the 116-line tooling page
    that failed — so the output is capped at the static six lines. The generated card this door
    used to print was a third router and was deleted by the owner's ruling (16 Dec); the door now
    echoes the four agent verbs, `make explain ARGS=--map` and `docs/harness/README.md`.
    """
    make = shutil.which("make")
    assert make, "make is not on PATH: the door cannot be opened, which is the finding"
    done = proc.run(
        [make, "--no-print-directory", "help"], cwd=REPO, timeout=120
    )  # a fixed argv, never a caller's: the door is ours
    assert done.code == 0, (
        f"`make help` exits {done.code}, so the first minute is a refusal:\n"
        f"{done.stdout}{done.stderr}"
    )
    lines = str(done.stdout).splitlines()
    assert any(INVENTORY in line for line in lines), (
        f"the door points at no inventory: no line names {INVENTORY!r}"
    )
    assert len(lines) <= MAX_LINES, (
        f"the door is {len(lines)} lines: the static echo is capped at {MAX_LINES}, and past it "
        f"this is the page that failed\n" + "\n".join(lines)
    )
    commands = re.findall(r"`(make [^`]+)`", done.stdout)
    resolved = {command: _resolves(command) for command in commands}
    dead = {command: output for command, (code, output) in resolved.items() if code}
    assert not dead, f"the door names commands that do not resolve: {dead}"
    assert len(resolved) >= MIN_COMMANDS, (
        f"the door offers {len(resolved)} command(s), under the {MIN_COMMANDS} floor: {lines}"
    )
