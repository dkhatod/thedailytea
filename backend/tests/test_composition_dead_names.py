"""The gate over the names nothing calls (`docs/studies/composition-decisions.md`).

`allowed_looks` was defined, exported and called by nobody, and the suite was green. The same class
produced the drawer's page copy and `plan_sequence`: a name that reads as a safeguard the tree does
not have. This file is the mechanical form of the review question that caught them, over every
module-level `def`, `class` and `Final` constant in `backend/app/composition`: **does anything
outside its own definition read it?**

The sweep and its register are `scripts/check_dead_names.py`, which prints the triage table
(`uv run python scripts/check_dead_names.py`), so a red here reads as work rather than as a number.

Three findings the sweep keeps apart, because a naive one conflates them:

* **dead** — nothing can call it: delete it, or wire it. Gated here.
* **test-only** — a test is the falsifier, not the caller (`diagnose_overflow` explains an overflow
  that no path asks about). Printed, not gated: whether the path or the test is wrong is a question
  a sweep cannot answer.
* **public** — kept on purpose for a caller that does not exist yet: a register row names it.

The audit's eleven are the cross-check. Its own script swept `intent/` only, so the sweep found
those eleven plus four outside that directory. The four are gone: `pointer_headline` was the right
rule with no caller, and `look_measure.pointer_entries` calls it now
(`test_composition_pointer_lines.py` pins it); `DEFAULT_MEASURE`, `SHAPES` and `decided` were
deleted (TASK-DK0253).
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]


def load_sweep() -> Any:
    """`scripts/check_dead_names.py` is a script, not a package module: load it by path."""
    spec = importlib.util.spec_from_file_location(
        "check_dead_names_under_test", ROOT / "scripts" / "check_dead_names.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def sweep() -> Any:
    """The script under test: one load for the file, not one per test."""
    return load_sweep()


@pytest.fixture(scope="module")
def report(sweep: Any) -> list[Any]:
    """One parse of the tree, about 0.7 s, shared by every test here."""
    return sweep.sweep()


def test_the_sweep_reads_the_tree(sweep: Any, report: list[Any]) -> None:
    """Positive control: a collector that finds nothing is green forever, and worthless.

    `definitions()` must see the tree (a wrong path returns `[]` silently), and a name with a
    hundred readers must not be reported — so the test proves the sweep can see a use, not only a
    definition.
    """
    defined = {definition.name for definition in sweep.definitions()}
    assert len(defined) > 200, f"the sweep read {len(defined)} names: is TREE still the tree?"
    assert "Finding" not in {definition.name for definition in report}, (
        "`terms.Finding` has dozens of readers; a sweep that calls it dead cannot see uses"
    )


def test_no_name_in_the_tree_is_defined_and_unconsumed(sweep: Any, report: list[Any]) -> None:
    """The gate. Every dead name needs a register row that says who it is for, or it goes."""
    unregistered = sweep.unexplained(report)
    assert not unregistered, "\n".join(
        [
            f"{len(unregistered)} name(s) in backend/app/composition that nothing can call:",
            *(
                f"  {definition.module}:{definition.line}  {definition.name}  ({definition.kind})"
                for definition in unregistered
            ),
            "",
            "Delete it, wire it, or add a row to REGISTER in scripts/check_dead_names.py naming",
            "the caller it is for. A name that reads as a safeguard it does not have is the",
            "defect this gate exists for (`docs/studies/composition-decisions.md`).",
        ]
    )


def test_every_register_row_says_who_reads_it(sweep: Any) -> None:
    """A row is a claim with an owner: a verdict, and a reason a reviewer can check."""
    for key, row in sweep.REGISTER.items():
        verdict, _, why = row.partition(" — ")
        assert verdict in sweep.VERDICTS, f"{key}: {verdict!r} is not one of {sweep.VERDICTS}"
        assert len(why) > 40, f"{key}: a row says who reads the name, and {why!r} does not"


def test_a_name_only_a_test_calls_is_reported_not_gated(sweep: Any) -> None:
    """The class distinction, on the rule rather than on the tree.

    `diagnose_overflow` has four test calls and no caller: the finding is that the verdict path
    should ask it, and that is a decision. Gating it would report a tree that runs its tests as
    broken.
    """
    root = ROOT / "backend/app/composition/intent/terms.py"
    used_by_a_test = {"test": [(root, 9)]}
    only_a_test = sweep.Defined(
        path=root, name="diagnose", line=1, end_line=1, exported=False, used_at=used_by_a_test
    )
    nobody = only_a_test._replace(used_at={})
    assert only_a_test.kind.startswith("test-only") and not sweep.is_gated(only_a_test)
    assert nobody.kind.startswith("dead") and sweep.is_gated(nobody)
