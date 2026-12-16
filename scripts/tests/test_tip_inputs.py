"""What a wall reads: derived from the command it runs, united with the table, never substituted.

`tip_audit.certs` compares a content digest of a wall's input set, so this module decides whether a
red wall keeps a green stamp. A hand-written table is a second opinion about a command that nobody
measures: `WALLS` listed the two modules `parameter-proofs` runs and not `scripts/size_budgets.json`,
which those modules *count*, so the file whose change moved the number did not move the stamp.

The derivation fixes that where it was written. It is **not** a substitute for the table, and the
tests below are the measurement that settles it: on the two walls it was not written against it
loses five of the fifteen declared inputs, by two different mechanisms (a dispatch table a static
import graph cannot follow, and a *directory* that `_narrow` deletes). So `wall_inputs` returns
`declared | derived`, and forgetting an input is impossible while losing one is also impossible.

Each falsifier here is written to **fail if the derivation improves**, not only if it regresses: a
lane that teaches the graph to see `harness/bin/harness.py`'s dispatch, or `_narrow` to tell a
fixture-set directory from a constant's half, will turn a red here into the signal that the union
may be revisited. That is the honest direction for a tripwire to point.
"""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import tip_audit  # noqa: E402  # pyrefly: ignore[missing-import]
import tip_inputs  # noqa: E402  # pyrefly: ignore[missing-import]

#: `parity`'s command as `WALLS` declares it: the two harness test modules the print runs.
PARITY = (
    "uv run pytest harness/tests/test_selftest.py harness/tests/test_primitive_duplication.py -q"
)
#: The three modules `parity` watches that no import edge reaches.
DISPATCHED = (
    "scripts/explain_gates.py",
    "scripts/explain_provenance.py",
    "scripts/explain_non_gates.py",
)
#: The two directories `scenarios` is judged by: the corpus, and the instruments it judges.
JUDGED = ("harness/scenarios/", "harness/bin/tdt_test_visibility/")


def _declared(name: str) -> tuple[str, ...]:
    """The table as `WALLS` declares it, so a test asserts about today's numbers, not a copy."""
    return next(wall.declared for wall in tip_audit.WALLS if wall.name == name)


def _carried(one: str, tracked: frozenset[str]) -> bool:
    """Does `HEAD` carry this path? A directory is carried when any file under it is."""
    return one.rstrip("/") in tracked or (
        one.endswith("/") and any(other.startswith(one) for other in tracked)
    )


def test_the_budget_file_parameter_proofs_counts_is_one_of_its_inputs() -> None:
    """The bug the lane was opened for: a file the proof modules *count*, derived not tabulated.

    `parameter_inputs.py` reads `scripts/size_budgets.json` by path, so a change to a budget moves the
    number `parameter-proofs` prints -- and the declared table did not name it, which is how a red wall
    kept a green certificate.
    """
    assert "scripts/size_budgets.json" in tip_inputs.inputs_for("make parameter-proofs")


def test_a_constant_directory_half_does_not_put_the_whole_tree_in_every_stamp() -> None:
    """`SCRIPTS = ROOT / "scripts"` is half of `SCRIPTS / "size_budgets.json"`, and a walk that
    keeps both makes every wall stale on every commit -- a warning that always fires is silence."""
    derived = tip_inputs.inputs_for("make parameter-proofs")
    assert "scripts/" not in derived, [one for one in derived if one.endswith("/")]
    assert "scripts/size_budgets.json" in derived
    assert not any(one.startswith(".") for one in derived), derived


def test_inputs_are_derived_from_the_command_and_its_import_closure(tmp_path: Path) -> None:
    """The mechanism, on a tree small enough to check by eye: recipe, script, import, data."""
    (tmp_path / "Makefile").write_text("wall:\n\tuv run python a.py\n", encoding="utf-8")
    (tmp_path / "a.py").write_text("import b\n\nprint(b.rows())\n", encoding="utf-8")
    (tmp_path / "b.py").write_text(
        "from pathlib import Path\n\nROOT = Path(__file__).parent\n"
        'BUDGETS = ROOT / "data" / "budgets.json"\n\n\n'
        "def rows():\n    return BUDGETS.read_text()\n",
        encoding="utf-8",
    )
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "budgets.json").write_text("{}\n", encoding="utf-8")
    (tmp_path / "unrelated.py").write_text("x = 1\n", encoding="utf-8")
    derived = tip_inputs.inputs_for("make wall", tmp_path)
    assert {"Makefile", "a.py", "b.py", "data/budgets.json"} <= set(derived), derived
    assert "unrelated.py" not in derived, derived


def test_the_parity_wall_keeps_watching_the_modules_the_graph_cannot_see() -> None:
    """Falsifier one: an import graph answers "what does this import", and dispatch is not that.

    `harness/bin/harness.py` reaches `explain_*.py` through a table, so no import edge exists and
    the derivation returns none of them. The declared table knew. Replacement would stop watching
    three modules a census registry row lives in, so the union is what keeps this true.
    """
    derived = set(tip_inputs.inputs_for(PARITY))
    assert not derived & set(DISPATCHED), (
        "the derivation now reaches the dispatched modules, so the union may be revisited: "
        f"{sorted(derived & set(DISPATCHED))}"
    )
    assert set(DISPATCHED) <= set(tip_inputs.wall_inputs(PARITY, _declared("parity")))


def test_the_corpus_wall_keeps_watching_the_directory_it_judges() -> None:
    """Falsifier two, a different mechanism: `scenarios` is judged by two *directories*.

    `_narrow` drops a directory that is a prefix of any file in the same set, so the derivation
    narrows the corpus to the files it happened to walk -- and a *new* case file then stops moving
    the stamp. That is the same bug this module exists to fix, one wall over.
    """
    derived = set(tip_inputs.inputs_for("make scenarios"))
    assert not derived & set(JUDGED), (
        "the derivation now keeps these directories, so the union may be revisited: "
        f"{sorted(derived & set(JUDGED))}"
    )
    assert set(JUDGED) <= set(tip_inputs.wall_inputs("make scenarios", _declared("scenarios")))


def test_replacement_is_refused_on_measurement_not_on_taste() -> None:
    """The rival design, kept as a test: it is more elegant and it loses five declared inputs.

    Substituting the derivation for the table leaves one owner (the command) and no table to
    drift. Against the four walls that costs 2 of `scenarios`' 2 declared inputs and 3 of
    `parity`'s 7 -- with no cheap fix, because `parity` needs a second closure over
    `harness/bin/harness.py`'s dispatch and `scenarios` needs a `_narrow` that can tell a
    fixture-set directory from a constant's half.
    """
    lost = [
        one
        for wall in tip_audit.WALLS
        for one in wall.declared
        if one not in tip_inputs.inputs_for(wall.command)
    ]
    assert sorted(lost) == sorted(JUDGED + DISPATCHED), (
        "the derivation's blind spots have changed -- re-measure before trusting the union: "
        f"{sorted(lost)}"
    )


def test_a_certificate_never_names_a_path_the_commit_does_not_carry() -> None:
    """`git ls-tree` cannot see an untracked path, so it would be a count that never moves.

    The derivation asks the *working tree* (`Path.is_file`) and it collects `harness-local/corpus/`
    -- manager-owned working protocol, 0 tracked files. A certificate is about a commit.
    """
    assert "harness-local/corpus/" in tip_inputs.inputs_for("make scenarios"), (
        "the filter is load-bearing only while the derivation over-collects; re-measure otherwise"
    )
    tracked = tip_inputs._tracked(tip_audit.ROOT)  # the guarantee is its output
    for wall in tip_audit.WALLS:
        got = tip_inputs.wall_inputs(wall.command, wall.declared)
        outside = [one for one in got if not _carried(one, tracked)]
        assert outside == [], f"{wall.name} would watch path(s) HEAD does not carry: {outside}"


def test_a_hand_table_that_forgets_an_input_cannot_keep_a_green_stamp(
    tmp_path: Path, monkeypatch
) -> None:
    """The lane's whole purpose, end to end: forget an input on purpose, and the stamp must move.
    A wall whose declared table names only the script it runs while that script *counts* a budget
    file: read green at one tree, then the budget moves and the merge must refuse -- on the table
    alone this stays green, which is the bug.
    """
    root = tmp_path / "repo"
    (root / "scripts").mkdir(parents=True)
    (root / "Makefile").write_text("wall:\n\tuv run python scripts/wall.py\n", encoding="utf-8")
    (root / "scripts" / "wall.py").write_text(
        "from pathlib import Path\n"
        "ROOT = Path(__file__).resolve().parents[1]\n"
        'BUDGETS = ROOT / "scripts" / "size_budgets.json"\n'
        "def count() -> int:\n"
        "    return len(BUDGETS.read_text().split())\n",
        encoding="utf-8",
    )
    (root / "scripts" / "size_budgets.json").write_text('{"a": 1}\n', encoding="utf-8")
    for args in (("init", "-q"), ("config", "user.email", "a@b.c"), ("config", "user.name", "t")):
        tip_audit.git(*args, root=root)
    _commit(root, "the wall and the budget it counts")

    # The declared table forgets the budget on purpose: that is the defect, reproduced.
    monkeypatch.setattr(
        tip_audit,
        "WALLS",
        (tip_audit.Wall("wall", "a number", ("scripts/wall.py",), "make wall"),),
    )
    monkeypatch.setattr(tip_audit.tip_stamps, "STAMPS", tmp_path / "tip_stamps.json")
    assert tip_audit.tip_stamps.record(root) == 2  # a hand signature cannot sign a moved wall
    assert tip_audit.tip_stamps.record(root, states={"wall": "green"}) == 0
    assert _refusals(root) == [], "a certificate read at this tree must pass on this tree"

    (root / "scripts" / "size_budgets.json").write_text('{"a": 1, "b": 2}\n', encoding="utf-8")
    _commit(root, "a budget moved and the wall was not re-read")

    red = _refusals(root)
    assert len(red) == 1, red
    assert red[0].startswith("wall:"), red[0]
    assert "1 of 3 input(s)" in red[0], f"the refusal must quantify what moved: {red[0]}"
    assert "scripts/size_budgets.json" in red[0], f"and name it: {red[0]}"


def _commit(root: Path, message: str) -> None:
    """Stage everything and commit: a `--record` refuses a dirty tree, so every step is a commit."""
    for args in (("add", "-A"), ("commit", "-qm", message)):
        assert tip_audit.git(*args, root=root) is not None


def _refusals(root: Path) -> list[str]:
    """What the merge step says about `root`: the refusal lines only, `wall: why`."""
    audit = tip_audit.Audit()
    audit.walls = tip_audit.walls(root)
    tip_audit.certs(audit, root)
    return [f"{one.subject}: {one.why}" for one in audit.failures]
