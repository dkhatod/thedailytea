"""The gate over the names nothing calls (ADR-0077).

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
import textwrap
from collections.abc import Mapping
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
    # S2 rehomed five shared modules to app/core (40 -> 35 files, ~146 names here);
    # the floor still catches an empty or misrooted sweep.
    assert len(defined) > 140, f"the sweep read {len(defined)} names: is TREE still the tree?"
    assert "PageGeometry" not in {definition.name for definition in report}, (
        "`plan.PageGeometry` has dozens of readers; a sweep that calls it dead cannot see uses"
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
            "defect this gate exists for (ADR-0077).",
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
        path=root,
        name="diagnose",
        line=1,
        end_line=1,
        exported=False,
        used_at=used_by_a_test,
        tree=ROOT / "backend/app/composition",
    )
    nobody = only_a_test._replace(used_at={})
    assert only_a_test.kind.startswith("test-only") and not sweep.is_gated(only_a_test)
    assert nobody.kind.startswith("dead") and sweep.is_gated(nobody)


# --- What the sweep resolves, and what it cannot -----------------------------
#
# The reviewer's three cases (Q101, `docs/adr/0077-amendment-01`). Each builds a two-file tree:
# `tree/rules.py` defines the names, and a reader imports them. The red before the fix is the
# report itself: a name that is *used* came back dead, or a name that is *not* used came back read.


@pytest.fixture()
def project(tmp_path: Path) -> Path:
    """A throwaway tree: `tree/` holds the definitions, the root holds the readers."""
    (tmp_path / "tree").mkdir()
    return tmp_path


def _report(sweep: Any, project: Path, files: Mapping[str, str]) -> dict[str, str]:
    """name -> kind, for every name the sweep reports over a tree built from `files`."""
    for relative, source in files.items():
        path = project / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(source).lstrip(), encoding="utf-8")
    return {
        definition.name: definition.kind
        for definition in sweep.sweep(tree=project / "tree", roots=(("production", project),))
    }


RULES = """
    def target() -> int:
        return 1

    def unused_rule() -> int:
        return 2
"""


def test_a_local_import_that_is_never_read_is_not_a_consumer(sweep: Any, project: Path) -> None:
    """Q101 §1: `from ... import x` inside a function is a binding, not a reader."""
    report = _report(
        sweep,
        project,
        {
            "tree/rules.py": RULES,
            "reader.py": """
                def caller() -> None:
                    from tree.rules import unused_rule  # imported and never read
            """,
        },
    )

    assert report["unused_rule"].startswith("dead"), report


def test_a_local_import_that_is_read_is_a_consumer(sweep: Any, project: Path) -> None:
    """The other half: the binding *is* read after the import, so the name has a reader."""
    report = _report(
        sweep,
        project,
        {
            "tree/rules.py": RULES,
            "reader.py": """
                def caller() -> int:
                    from tree.rules import unused_rule

                    return unused_rule()
            """,
        },
    )

    assert "unused_rule" not in report, report


def test_a_call_through_an_alias_is_a_consumer(sweep: Any, project: Path) -> None:
    """Q101 §2: the worst failure — a live function reported dead invites its deletion."""
    report = _report(
        sweep,
        project,
        {
            "tree/rules.py": RULES,
            "reader.py": """
                from tree.rules import target as shortcut

                def caller() -> int:
                    return shortcut()
            """,
        },
    )

    assert "target" not in report, report


def test_an_alias_that_is_never_read_is_not_a_consumer(sweep: Any, project: Path) -> None:
    """`import target as shortcut` with no use of `shortcut` leaves `target` unreferenced."""
    report = _report(
        sweep,
        project,
        {
            "tree/rules.py": RULES,
            "reader.py": """
                from tree.rules import target as shortcut

                def caller() -> int:
                    return 1
            """,
        },
    )

    assert report["target"].startswith("dead"), report


def test_an_alias_read_in_another_module_is_a_consumer(sweep: Any, project: Path) -> None:
    """The alias travels: this module binds it, the next one reads it by that name."""
    report = _report(
        sweep,
        project,
        {
            "tree/rules.py": RULES,
            "naming.py": "from tree.rules import target as shortcut\n",
            "reader.py": """
                from naming import shortcut

                def caller() -> int:
                    return shortcut()
            """,
        },
    )

    assert "target" not in report, report


def test_a_name_reached_through_getattr_is_uncertain_not_dead(sweep: Any, project: Path) -> None:
    """Q101 §3: resolution cannot see through a string, so it says so instead of guessing."""
    report = _report(
        sweep,
        project,
        {
            "tree/rules.py": RULES,
            "reader.py": """
                from tree import rules

                def caller() -> int:
                    return getattr(rules, "unused_rule")()
            """,
        },
    )

    assert report["unused_rule"].startswith("uncertain"), report


def test_a_name_used_as_a_dict_key_is_uncertain_not_dead(sweep: Any, project: Path) -> None:
    report = _report(
        sweep,
        project,
        {
            "tree/rules.py": RULES,
            "reader.py": """
                REGISTRY = {"unused_rule": "the entries a composer may reach by name"}
            """,
        },
    )

    assert report["unused_rule"].startswith("uncertain"), report


def test_uncertain_is_printed_and_not_gated(sweep: Any, project: Path) -> None:
    """The tool stops forcing a binary it cannot support: a string may be a reader."""
    files = {
        "tree/rules.py": RULES,
        "reader.py": """
            from tree import rules

            def caller() -> int:
                return getattr(rules, "unused_rule")()
        """,
    }
    _report(sweep, project, files)
    report = sweep.sweep(tree=project / "tree", roots=(("production", project),))
    uncertain = [definition for definition in report if definition.name == "unused_rule"]

    assert uncertain and not sweep.is_gated(uncertain[0])
    gated = [definition.name for definition in sweep.unexplained(report)]
    assert gated == ["target"], f"only the unreferenced name fails, not the uncertain one: {gated}"


def test_a_docstring_is_not_a_dynamic_reference(sweep: Any, project: Path) -> None:
    """Prose names a name without reaching it: a docstring is not a lookup."""
    report = _report(
        sweep,
        project,
        {
            "tree/rules.py": RULES,
            "reader.py": '''
                def caller() -> None:
                    """`unused_rule` is mentioned here and nowhere else."""
            ''',
        },
    )

    assert report["unused_rule"].startswith("dead"), report


def test_an_alias_in_one_module_does_not_rename_a_name_elsewhere(sweep: Any, project: Path) -> None:
    """The regression a tree-wide alias map caused: `import A4 as box`, and every `box` became A4.

    The real tree reported `geometry.box` dead the first time this resolved aliases, because one
    test module wrote `from ... import A4 as box`. Aliases belong to the module that declares them.
    """
    report = _report(
        sweep,
        project,
        {
            "tree/rules.py": """
                def box() -> int:
                    return 1

                def target() -> int:
                    return 2
            """,
            "elsewhere.py": """
                from tree.rules import target as box
            """,
            "reader.py": """
                from tree.rules import box

                def caller() -> int:
                    return box()
            """,
        },
    )

    assert "box" not in report, f"the function has a reader: {report}"
    assert report["target"].startswith("dead"), f"aliasing is not reading: {report}"
