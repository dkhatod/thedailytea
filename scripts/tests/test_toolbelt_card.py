"""The committed card is a fresh render, and every row in it resolves.

Two guards, and neither can stand alone: currency without resolution ships a page of dead
commands; resolution without currency ships a page nobody may edit. Both defects are real here —
`scripts/impact.py` promised `make impact` from the day the target was missing, and that one line
is why lanes never reached the tool.

The card is one of the three sources the *inventory* is read from, and that question ("is every
target in the catalogue, the card or the declarations?") is `test_tool_inventory.py`. This file
asks only whether the card it reads is real: the block in `HEAD.md` must equal `make card`'s
output byte for byte, and every command in that block must resolve under `make -n`.

Reverting this file leaves the tree unchanged; hand-editing the block reds the currency test, and
a row naming a target the Makefile does not have reds both the resolution test and the inventory.
"""

from __future__ import annotations

import re
import shlex
import shutil
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))

import explain_targets  # noqa: E402  # pyrefly: ignore[missing-import]
import toolbelt_card  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

MAKEFILE = REPO / "Makefile"

#: Tracked since the standard moved (owner ruling, 14 Dec 2026): the card is a page that ships
#: now, and the old `harness-local/` path is a three-line pointer that would parse as zero rows.
KIT_DOC = REPO / "docs" / "harness" / "HEAD.md"
#: Fewer rows than this and the selection is wrong, not lean: the belt a lane needs is wider than
#: the four commands every brief already named (owner's correction, 2026-12-15).
MIN_ROWS = 8


def _card() -> tuple[tuple[str, str, str], ...]:
    """(question, target, command) for each committed row; empty when the page is absent."""
    if not KIT_DOC.exists():
        return ()
    return toolbelt_card.parsed(KIT_DOC.read_text())


def _resolves(command: str) -> tuple[int, str]:
    """`(exit code, output)` for `make -n <command>`: does this line name a target that exists?

    `-n` prints the recipe instead of running it, so a green here costs a make parse, not a gate.
    Placeholders the card shows a reader (`<ref>`, `<file>`) are stood in for by a literal: the
    question is whether the *target and its arguments* resolve, not what the reader passes.
    """
    argv = [re.sub(r"<[^<>]+>", "HEAD~1", word) for word in shlex.split(command)]
    assert argv[0] == "make"
    make = shutil.which("make")
    assert make, "make is not on PATH: no card row can be checked"
    # argv is the block this repository committed, never input from a caller.
    done = proc.run([make, "--no-print-directory", "-n", *argv[1:]], cwd=REPO, timeout=60)
    return done.code, str(done.stdout) + str(done.stderr)


def test_the_card_is_runnable_rows() -> None:
    """At least eight rows, all real targets, no question asked twice: a card with a dead
    invocation is worse than no card.

    Three wrong invocations shipped in one night (`make sabotage ARGS=`, `make lanes --release`,
    `make friction OBS=`), and a fourth was a *phantom target* a docstring promised — `make
    impact` — which is why lanes never reached the tool. Eight is the floor because a card that
    only repeats what every brief already names has bought nothing (owner's correction). The cap
    is `toolbelt_card.MAX_LINES`: past it the card is a page again.
    """
    if not KIT_DOC.exists():
        pytest.skip(f"{KIT_DOC.relative_to(REPO)} is absent: nothing to read the card from")
    pairs = _card()
    assert len(pairs) >= MIN_ROWS, (
        f"the card is {len(pairs)} rows, under the {MIN_ROWS} floor: {pairs}"
    )
    targets, questions = [target for _, target, _ in pairs], [question for question, _, _ in pairs]
    assert len(set(questions)) == len(questions), f"one question asked twice: {questions}"
    known = set(explain_targets.makefile_targets(MAKEFILE.read_text()))
    unknown = sorted(set(targets) - known)
    assert not unknown, f"the card names targets this Makefile does not have: {unknown}"


def test_every_card_command_resolves() -> None:
    """Every committed row runs under `make -n`. A row nobody can type is worse than a missing one.

    This is the half a hand-written list cannot have. `scripts/impact.py`'s docstring promised
    `make impact` while no such target existed, and the sentence outlived several readers because
    nothing mechanical ever asked whether it resolved.
    """
    if not KIT_DOC.exists():
        pytest.skip(f"{KIT_DOC.relative_to(REPO)} is absent: nothing to read the card from")
    dead = {}
    for _question, _target, command in _card():
        code, output = _resolves(command)
        if code != 0:
            last = output.strip().splitlines()[-1] if output.strip() else ""
            dead[command] = f"exit {code}: {last}"
    assert not dead, f"card rows that do not resolve (edit the row, or the Makefile): {dead}"


def test_make_card_is_the_block_and_make_help_adds_exactly_one_pointer() -> None:
    """The claim is exact: `make card` stdout == the HEAD.md block; `make help` adds one line.

    The card recipe echoed its command on stdout before, so `make card` was not byte-equal to the
    block it prints; `make help` deliberately adds the inventory pointer line.
    """
    make = shutil.which("make")
    assert make, "make is not on PATH"
    block = toolbelt_card.block()

    card = proc.run([make, "card"], cwd=REPO, timeout=60)
    assert card.code == 0, card.stderr
    assert str(card.stdout) == block + "\n", f"make card stdout is not the block: {card.stdout!r}"

    door = proc.run([make, "help"], cwd=REPO, timeout=60)
    assert door.code == 0, door.stderr
    lines = str(door.stdout).splitlines()
    assert "\n".join(lines[:-1]) == block, door.stdout
    assert lines[-1].endswith("make explain ARGS=--map"), lines[-1]


def test_the_committed_card_is_a_fresh_render() -> None:
    """The block in `HEAD.md` is `make card`'s output, byte for byte: a card that is not generated
    rots silently, which is the whole reason this one is.

    The fix is `CARD_WRITE=1 make card`, never a hand edit: an edited block and the table diverge,
    and then the table's `question` rows stop being the card anybody reads.
    """
    if not KIT_DOC.exists():
        pytest.skip(f"{KIT_DOC.relative_to(REPO)} is absent: nothing to compare the card with")
    committed = toolbelt_card.extract(KIT_DOC.read_text())
    assert committed == toolbelt_card.block(), (
        "docs/harness/HEAD.md's TOOLBELT-CARD block is not `make card`'s output — "
        "run `CARD_WRITE=1 make card` (or fix the row in scripts/explain_targets.py)"
    )
    assert committed.count("\n") + 1 <= toolbelt_card.MAX_LINES, (
        f"the card is over {toolbelt_card.MAX_LINES} lines: it is a page again"
    )
