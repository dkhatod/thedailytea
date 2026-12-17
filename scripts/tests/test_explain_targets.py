"""Every `make` target is classified once: a gate, an alias, or a decided non-gate.

This file guards three things: **every target has exactly one classification** (a new target with
no entry is red, and a row for a deleted target is red too); **the census is data** (the parser
agrees with this file's own parser, and a scratch target makes the count read 1 rather than 0);
and **the surface may only shrink** (targets, the deletion queue and unaudited rows are pinned,
each read through its owner in `scripts/explain_targets.py`). The parser lives in
`scripts/explain_targets.py` and this file keeps its own, because a guard that reuses the code it
guards cannot see that code break (test_explain.py re-derives the gate set the same way).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))

# Before `explain`: importing it puts `harness/bin` on sys.path, and then `import harness` finds
# `harness/bin/harness.py` instead of the package (test_explain.py's docstring, 13 Dec).
from harness.core import proc  # noqa: E402, I001 - must precede `explain`  # pyrefly: ignore[missing-import]

import explain  # noqa: E402  # pyrefly: ignore[missing-import]
import explain_gates  # noqa: E402  # pyrefly: ignore[missing-import]
import explain_targets  # noqa: E402  # pyrefly: ignore[missing-import]

MAKEFILE = REPO / "Makefile"
EXPLAIN = REPO / "scripts" / "explain.py"
GATE_IDS = frozenset(gate.id for gate in explain_gates.GATES)


# --- the census: every target, classified once -------------------------------------------------


def _real_targets() -> set[str]:
    """This file's own reading of the Makefile: a rule that is not a variable and not `.PHONY`."""
    names: set[str] = set()
    for line in MAKEFILE.read_text().splitlines():
        if line.startswith("\t"):
            continue
        match = re.match(r"^([A-Za-z0-9_.-]+)\s*:\s*(.*)$", line)
        if not match or match.group(1).startswith("."):
            continue
        rest = match.group(2)
        # `API_PORT := $(or ...)` is an assignment that the rule regex reads as `API_PORT :` + `=`.
        if rest.startswith("=") or rest.startswith(":="):
            continue
        names.add(match.group(1))
    return names


def test_every_makefile_target_has_exactly_one_classification() -> None:
    """A new target nobody classified is red; the message names the three kinds, and why."""
    targets = explain_targets.makefile_targets(MAKEFILE.read_text())
    census = explain_targets.census(targets, GATE_IDS)
    assert not census.unclassified, (
        "these make targets have no classification in scripts/explain_targets.py - decide, "
        "do not skip: a gate gets a Gate entry in scripts/explain_gates.py, an alias gets an "
        f"ALIASES row naming the gates it composes, a recipe gets a NON_GATES row: "
        f"{list(census.unclassified)}"
    )
    assert not census.duplicated, (
        "classified twice: a target is a gate *or* an alias *or* a non-gate, never two, or "
        f"`make explain ARGS=<id>` has to choose: {list(census.duplicated)}"
    )


def test_a_classification_for_a_target_nobody_has_is_red() -> None:
    """The other half of not rotting: a row for a deleted target is a dead answer (same defect)."""
    census = explain_targets.tree_census(GATE_IDS)
    declared = {row.target for row in explain_targets.NON_GATES}
    declared |= {row.target for row in explain_targets.ALIASES}
    stale = sorted(declared - set(census.targets))
    assert not stale, f"declared in scripts/explain_targets.py but not a target any more: {stale}"


def test_a_scratch_target_with_no_classification_is_counted_not_hidden() -> None:
    """The falsifier: a census that cannot count a target it does not know is the old silence."""
    scratch = MAKEFILE.read_text() + "\nscratch-target:\n\t@echo nothing is decided here\n"
    census = explain_targets.census(explain_targets.makefile_targets(scratch), GATE_IDS)
    assert census.unclassified == ("scratch-target",), census.unclassified
    assert "1 unclassified" in census.line(), census.line()


def test_the_census_parser_agrees_with_this_files_own_parser() -> None:
    """Two parsers, one answer: the module reads the Makefile for the census line, this file
    reads it to know what to demand. They disagreeing means one of them is wrong about a target,
    and a census that miscounts is worse than no census (it looks like a measurement)."""
    mine = _real_targets()
    theirs = set(explain_targets.makefile_targets(MAKEFILE.read_text()))
    assert theirs - mine == set(), f"the module sees targets this file does not: {theirs - mine}"
    assert mine - theirs == set(), f"this file sees targets the module does not: {mine - theirs}"


def test_the_census_counts_add_up_and_the_drift_is_zero() -> None:
    """One line of data, and its arithmetic is checkable: the parts sum to the total."""

    def counts(line: str) -> tuple[int, ...]:
        found = re.search(
            r"(\d+) make targets · (\d+) with an entry · (\d+) alias · "
            r"(\d+) declared non-gate · (\d+) unclassified",
            line,
        )
        assert found, f"the census line has no readable shape: {line!r}"
        return tuple(int(part) for part in found.groups())

    code, census = explain.render_census()
    assert code == 0, census
    line = next(one for one in census.splitlines() if " make targets · " in one)
    total, with_entry, aliases, non_gates, unclassified = counts(line)
    assert total == with_entry + aliases + non_gates, line
    assert unclassified == 0, line
    assert total == len(explain_targets.makefile_targets(MAKEFILE.read_text())), line


# --- the classification itself ------------------------------------------------------------------


def test_an_alias_names_only_parts_that_have_an_entry() -> None:
    """An alias's parts must be explained: a gate's entry or a declared non-gate's line."""
    unknown = {
        (row.target, part)
        for row in explain_targets.ALIASES
        for part in row.composes
        if part not in GATE_IDS and explain_targets.non_gate(part) is None
    }
    assert not unknown, f"aliases composing ids with no entry: {sorted(unknown)}"


def test_a_declared_non_gate_states_what_it_does_and_why_it_is_not_a_gate() -> None:
    """The line has to be a decision: what it does instead, and the fact that settled it."""
    thin = [
        row.target
        for row in explain_targets.NON_GATES
        if not (row.does and row.because) or len(row.because.split()) < 6
    ]
    assert not thin, f"declared non-gates whose line decides nothing: {thin}"


def test_the_concepts_row_names_the_writing_form_and_the_default() -> None:
    """`make concepts` bare CHECKS the ledger since c1e96b9b5; the row said it regenerates.

    A reader who lands on the row has already typed the target that failed, so the answer that
    helps is the form that writes. Two lanes took the row's word for it and followed the loop.
    """
    row = next(one for one in explain_targets.NON_GATES if one.target == "concepts")
    assert "ARGS=--write" in row.does, f"the row never names the writing form: {row.does!r}"
    assert "default" in row.does, f"the row does not say which form runs bare: {row.does!r}"
    assert "--check" in row.does, f"the row does not name the judging form: {row.does!r}"


def test_the_five_gates_this_lane_added_state_a_fix_path_and_a_reproduce() -> None:
    """`fix` must name something real and `reproduce` must be a target: the two promises an
    entry makes. A gate this lane catalogued with neither would be a row, not an answer."""
    added = ("docs-validate", "mttc", "reel-tests", "test-value", "verdict")
    broken = [
        name
        for name in added
        if (
            (gate := next((one for one in explain_gates.GATES if one.id == name), None)) is None
            or not re.search(r"\w+\.(?:py|toml|json|sh)\b", gate.fix)
            or not gate.reproduce.startswith(f"make {name}")
        )
    ]
    assert not broken, (
        f"missing, or without a real path in `fix`, or reproduced by another id: {broken}"
    )


def test_a_gate_whose_exit_code_is_a_verdict_states_what_each_code_means() -> None:
    """`mttc` and `verdict` overload 0/1/2/3; a reader who assumes red/green mis-reads both."""
    silent = [
        name
        for name in ("mttc", "verdict", "observe", "verify-fast")
        if not next(one for one in explain_gates.GATES if one.id == name).exits
    ]
    assert not silent, f"gates with an overloaded exit code and no table: {silent}"


# --- the door: `make explain ARGS=<a name a stranger typed>` ------------------------------------


def test_a_declared_non_gate_is_answered_instead_of_called_unknown() -> None:
    """`make lanes` is in AGENTS.md and answers "unknown id" today; the census said so."""
    told = proc.run([sys.executable, str(EXPLAIN), "lanes"])
    assert told.code == 0, told.stdout + told.stderr
    assert "declared non-gate" in told.stdout, told.stdout
    assert "advisory" in told.stdout, told.stdout


def test_an_alias_is_answered_with_the_parts_it_composes() -> None:
    """`make docs` is the target a newcomer types first, and it is not itself a gate."""
    told = proc.run([sys.executable, str(EXPLAIN), "docs"])
    assert told.code == 0, told.stdout + told.stderr
    assert "alias" in told.stdout, told.stdout
    assert "docs-validate" in told.stdout and "docs-openapi" in told.stdout, told.stdout


def test_the_map_names_every_declared_non_gate_so_the_census_is_visible() -> None:
    """Declared is not enough: the page must show the other 22 were decided, not forgotten."""
    mapped = explain.render_map()
    missing = [row.target for row in explain_targets.NON_GATES if row.target not in mapped]
    assert not missing, f"declared non-gates the map never mentions: {missing}"
    assert "docs\t" in mapped, "the alias row is missing from the map"


# --- the surface ratchet: the three counts may only shrink --------------------------------------
#: One owner; each count is read through its owner in `explain_targets`, never re-derived here.
SURFACE_PINS: dict[str, int] = {"targets": 109, "deletion_queue": 31, "unaudited": 1}


def test_the_surface_may_only_shrink() -> None:
    """Growth reds and names the way out; the pins are data, the counts come from their owners."""
    census = explain_targets.tree_census(GATE_IDS)
    rows = explain_targets.PROVENANCE
    counts = {
        "targets": len(census.targets),
        "deletion_queue": len(explain_targets.deletion_queue(rows)),
        "unaudited": sum(1 for row in rows if row.unaudited),
    }
    over = {name: (counts[name], pin) for name, pin in SURFACE_PINS.items() if counts[name] > pin}
    assert not over, (
        "the surface may only shrink: pair the add with a queued deletion (a manual, readers-0 "
        "row on the DELETION QUEUE printed by `make explain ARGS=--map`) and bump the pin in "
        f"SURFACE_PINS in the same commit - (measured, pin): {over}"
    )
