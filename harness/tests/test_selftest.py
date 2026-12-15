"""Selftest: does the instrument set still answer, still refuse, and is it invoked?

Every test here names the accident it makes impossible. Three of them happened tonight and stayed
live for hours because **no gate ever ran the instruments**:

| rule | the accident it prevents |
| ---- | ------------------------ |
| dash | `capacity-report` printing `—` with **exit 0** — a brochure that looks like a measurement |
| crash | an `AttributeError` traceback passing as a "refusal", because a non-zero exit was enough |
| no-invoker | an instrument routed by nothing: 0 hits in `Makefile`, `harness.toml`, CI |
| unregistered | the eighth instrument hiding in `harness/` with no manifest row |
| required | a missing manifest field defaulting to something, instead of being a config error |
| empty-reason | `exit 1` with no line saying what is missing — indistinguishable from a crash |
| dirty | a gate vouching for a tree it did not measure (exit 2, like `report --check`) |
| budget | a 90 s gate that quietly becomes ten minutes |
| capacity | the one instrument here: it must answer a priced row **and** refuse an empty lake |

The tests drive the runner in-process (`audit`) against a sandbox tree of shell one-liners, except
where the subject *is* a real row (`test_the_capacity_report_row_*`, `test_every_entry_point_*`):
those read `harness/selftest.toml` from this checkout and are the reason a reintroduced defect is
red on the next run rather than on the owner's read.
"""

from __future__ import annotations

import ast
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from harness.core.selftest import (  # pyrefly: ignore[missing-import]
    MANIFEST,
    ConfigError,
    Manifest,
    audit,
    classify_tree,
    discover_entry_points,
    grade_answer,
    grade_refusal,
    load_manifest,
    main,
    render,
)

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "harness" / "bin"))

from tdt_test_visibility import home  # noqa: E402

from harness.core.registry import dead_recipe_scripts, script_commands  # noqa: E402


def _run(code: int, out: str = "", err: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(args=["sh"], returncode=code, stdout=out, stderr=err)


# --- the three accidents, as graders ---------------------------------------------------------


def test_a_dash_with_exit_0_is_not_an_answer() -> None:
    """The exact sin this gate exists to stop: `—` and exit 0 read as a measurement."""
    answered, detail = grade_answer(_run(0, "class n peak\nother — —\n"), "row")
    assert answered is False
    assert "dash" in detail, detail


def test_a_traceback_is_a_crash_not_a_refusal() -> None:
    """`AttributeError` on its way out is a crash: it proves nothing about the input refused."""
    refused, detail = grade_refusal(
        _run(
            1,
            "",
            "Traceback (most recent call last):\n  File \"x\", line 1\nAttributeError: 'NoneType'"
            " object has no attribute 'get'\n",
        )
    )
    assert refused is False
    assert "crash" in detail, detail


def test_exit_0_when_asked_to_refuse_is_a_red() -> None:
    refused, detail = grade_refusal(_run(0, "studies: []\n"))
    assert refused is False
    assert "exit 0" in detail, detail


def test_exit_2_with_a_named_absence_is_a_refusal() -> None:
    refused, detail = grade_refusal(
        _run(2, "", "capacity: measured nothing — no receipt row in /tmp/x/receipts.jsonl\n")
    )
    assert refused is True
    assert "exit 2" in detail, detail


def test_not_measured_at_exit_0_is_a_refusal_because_it_names_the_absence() -> None:
    """The repo's own pattern: `NOT MEASURED (…)` is a line a reader can act on, not a value."""
    refused, detail = grade_refusal(_run(0, "who: NOT MEASURED (no edge in the import graph)\n"))
    assert refused is True
    assert "NOT MEASURED" in detail, detail


def test_exit_1_with_no_line_is_a_red_not_a_refusal() -> None:
    refused, detail = grade_refusal(_run(1, "", ""))
    assert refused is False
    assert "no reason" in detail, detail


def test_a_row_with_a_number_is_an_answer() -> None:
    answered, detail = grade_answer(_run(0, "class n peak\nother 2 118 MB\n"), "row")
    assert answered is True
    assert detail == "1 row(s)", detail


def test_text_expect_accepts_a_line_without_numbers() -> None:
    answered, _ = grade_answer(_run(0, "everything is fine\n"), "text")
    assert answered is True
    answered, _ = grade_answer(_run(0, "\n\n"), "text")
    assert answered is False


def test_a_failed_command_is_never_an_answer() -> None:
    answered, detail = grade_answer(_run(2, "rows\n"), "text")
    assert answered is False
    assert "exit 2" in detail


# --- the dirty tree --------------------------------------------------------------------------


def test_a_dirty_tree_is_named_path_by_path_and_empty_is_clean() -> None:
    """Exit 2 exists because the gate cannot vouch for a tree it did not measure."""
    assert classify_tree("") == ()
    assert classify_tree(" M Makefile\n?? harness/probe/\n") == ("Makefile", "harness/probe/")


# --- registration: a missing field is a config error, never a default -----------------------


def _manifest(tmp: Path, body: str) -> Path:
    path = tmp / "selftest.toml"
    path.write_text(body, encoding="utf-8")
    return path


PROBE = '''#!/usr/bin/env python3
"""A sandbox instrument: answers with a priced row, refuses --bad by naming the absence."""

import os
import sys
import time


def main() -> int:
    if "--bad" in sys.argv:
        lake = os.environ.get("VISIBILITY_HOME", "?")
        print(f"probe: measured nothing - no input row in {lake}/receipts.jsonl", file=sys.stderr)
        return 2
    if "--dash" in sys.argv:
        print("class n peak")
        print("\u2014 \u2014 \u2014")
        return 0
    if "--crash" in sys.argv:
        raise AttributeError("'NoneType' object has no attribute 'get'")
    if "--sleep" in sys.argv:
        time.sleep(5)
    print("other 2 118 MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
'''


def _body(root: Path, invoker: str = '"manual: the sandbox has no Makefile"') -> str:
    probe = root / "harness" / "probe" / "main.py"
    return f'''
[[instrument]]
name = "probe"
entry = "harness/probe/main.py"
command = "{probe}"
timeout = 5
invoker = {invoker}
valid = {{ args = [], expect = "row" }}
invalid = {{ args = ["--bad"], expect = "refuses" }}
'''


GOOD = _body


def test_a_missing_field_is_a_config_error_naming_it(tmp_path: Path) -> None:
    body = _body(tmp_path).replace("timeout = 5\n", "")
    with pytest.raises(ConfigError) as excinfo:
        load_manifest(_manifest(tmp_path, body))
    assert "timeout" in str(excinfo.value)


def test_a_missing_args_field_is_a_config_error(tmp_path: Path) -> None:
    body = _body(tmp_path).replace(
        'valid = { args = [], expect = "row" }', 'valid = { expect = "row" }'
    )
    with pytest.raises(ConfigError) as excinfo:
        load_manifest(_manifest(tmp_path, body))
    assert "args" in str(excinfo.value)


def test_an_unknown_expect_is_a_config_error(tmp_path: Path) -> None:
    body = _body(tmp_path).replace('expect = "row"', 'expect = "looks_nice"')
    with pytest.raises(ConfigError) as excinfo:
        load_manifest(_manifest(tmp_path, body))
    assert "looks_nice" in str(excinfo.value)


def test_manual_invoker_without_a_reason_is_a_config_error(tmp_path: Path) -> None:
    """`manual` is allowed only with a written reason — otherwise it is the bug it reports."""
    body = _body(tmp_path, invoker='"manual"')
    with pytest.raises(ConfigError) as excinfo:
        load_manifest(_manifest(tmp_path, body))
    assert "reason" in str(excinfo.value)


# --- the run over a sandbox tree -------------------------------------------------------------


def _sandbox(tmp_path: Path, *extra: str) -> Path:
    """A tree with one real entry point and one real command, so the kill-path is exercised."""
    (tmp_path / "harness" / "probe").mkdir(parents=True)
    script = tmp_path / "harness" / "probe" / "main.py"
    script.write_text(PROBE, encoding="utf-8")
    script.chmod(0o755)
    if extra:
        (tmp_path / "Makefile").write_text("\n".join(extra) + "\n", encoding="utf-8")
    return tmp_path


def test_a_row_that_answers_and_refuses_is_green(tmp_path: Path) -> None:
    root = _sandbox(tmp_path, "probe.sh:")
    manifest = load_manifest(_manifest(root, _body(root)))
    report = audit(manifest, root=root, allow_dirty=True)
    row = report.rows[0]
    assert (row.answer, row.refuse) == (True, True), render(report)
    assert report.exit_code() == 0, render(report)


def test_a_command_that_prints_a_dash_with_exit_0_is_a_red_page(tmp_path: Path) -> None:
    """The real thing, end to end: the defect shows up as a red row and exit 1."""
    root = _sandbox(tmp_path, "probe.sh:")
    body = _body(root).replace('args = [], expect = "row"', 'args = ["--dash"], expect = "row"')
    report = audit(load_manifest(_manifest(root, body)), root=root, allow_dirty=True)
    assert report.rows[0].answer is False
    assert "dash" in render(report), render(report)
    assert report.exit_code() == 1


def test_a_crashing_invalid_input_is_red_end_to_end(tmp_path: Path) -> None:
    root = _sandbox(tmp_path, "probe.sh:")
    body = _body(root).replace('args = ["--bad"]', 'args = ["--crash"]')
    report = audit(load_manifest(_manifest(root, body)), root=root, allow_dirty=True)
    assert report.rows[0].refuse is False
    assert "crash" in render(report), render(report)


def test_an_entry_point_in_no_row_is_unregistered_and_red(tmp_path: Path) -> None:
    """The eighth instrument cannot hide: `harness/extra/main.py` is on disk and named nowhere."""
    root = _sandbox(tmp_path, "probe.sh:")
    (root / "harness" / "extra").mkdir()
    (root / "harness" / "extra" / "main.py").write_text(
        "if __name__ == '__main__':\n    pass\n", encoding="utf-8"
    )
    report = audit(load_manifest(_manifest(root, _body(root))), root=root, allow_dirty=True)
    assert report.unregistered == ("harness/extra/main.py",), render(report)
    assert report.exit_code() == 1
    assert "UNREGISTERED" in render(report)


def test_an_entry_point_named_in_registered_is_not_unregistered(tmp_path: Path) -> None:
    root = _sandbox(tmp_path, "probe.sh:")
    body = (
        _body(root) + '\n[[registered]]\nentry = "harness/probe/main.py"\nwhy = "the row runs it"\n'
    )
    report = audit(load_manifest(_manifest(root, body)), root=root, allow_dirty=True)
    assert report.unregistered == (), render(report)


def test_a_command_nothing_invokes_is_red(tmp_path: Path) -> None:
    root = _sandbox(tmp_path)
    body = _body(root).replace('"manual: the sandbox has no Makefile"', '"nobody"')
    report = audit(load_manifest(_manifest(root, body)), root=root, allow_dirty=True)
    row = report.rows[0]
    assert row.invoked is None
    assert "no invoker" in " ".join(row.reds), render(report)
    assert report.exit_code() == 1


def test_an_invoker_in_the_search_paths_is_found(tmp_path: Path) -> None:
    root = _sandbox(tmp_path, "REPORT = harness/probe/main.py ARGS=--md")
    body = _body(root).replace('"manual: the sandbox has no Makefile"', '"the Makefile"')
    row = audit(load_manifest(_manifest(root, body)), root=root, allow_dirty=True).rows[0]
    assert row.invoked == "Makefile", render(row.reds)


def test_a_setup_that_provisions_the_answer_cannot_answer_the_refusal(tmp_path: Path) -> None:
    """Each input gets its own lake: this bug made the gate report `refuse ✗ exit 0` on day one."""
    root = _sandbox(tmp_path, "probe.sh:")
    body = _body(root).replace(
        'valid = { args = [], expect = "row" }',
        "valid = { args = [], setup = 'echo 2 > \"$VISIBILITY_HOME/receipts.jsonl\"', "
        'expect = "row" }',
    )
    manifest = load_manifest(_manifest(root, body))
    report = audit(manifest, root=root, allow_dirty=True)
    assert report.rows[0].answer is True, render(report)
    assert report.rows[0].refuse is True, render(report)


# A row's lake is where the CONSUMER says, never where the exporter thinks it said.
#
# The knob has one reader -- `home.run_root()` -- and it used to know one spelling while this
# module exported another, so `make selftest` printed "all green" and wrote every row's lake into
# the SHARED runs dir (measured 14 Dec: six empty `/tmp/selftest-*/lake` dirs and one shared run,
# `20261214T204413-5ef373c343`). No fixture here names the variable: the probe asks the owner.
PROBE_FROM_THE_CONSUMER = '''#!/usr/bin/env python3
"""An instrument that writes its run where the owner of the knob says, and nowhere else."""

import sys

sys.path.insert(0, {bin_dir!r})

from tdt_test_visibility import home  # noqa: E402


if "--bad" in sys.argv:
    print(
        f"probe: measured nothing - no input row in {{home.run_root()}}/receipts.jsonl",
        file=sys.stderr,
    )
    sys.exit(2)

runs = home.run_root()
(runs / {run!r}).mkdir(parents=True, exist_ok=True)
print(f"wrote 1 run into {{runs}}")
'''

PROBE_RUN = "20261214T000000-probe"


def _entries(path: Path) -> int:
    return len(list(path.iterdir())) if path.is_dir() else 0


def test_a_rows_lake_is_the_directory_the_consumer_reads(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A green page is not the proof: the lake must land under TMPDIR and the shared dir not move.

    The falsifier is the shared entry count. With the export named anything `home.run_root()` does
    not read, the row still answers and still refuses -- both grades are computed from the process
    exit code -- while its run lands in the shared lake. So this test counts directories in the
    shared runs root before and after, and looks for the lake under the caller's clean TMPDIR.
    """
    scratch = tmp_path / "scratch-tmp"
    scratch.mkdir()
    # `tempfile` caches its base dir on the first call in a process; the clean TMPDIR must win.
    monkeypatch.setattr(tempfile, "tempdir", None)
    monkeypatch.setenv("TMPDIR", str(scratch))
    monkeypatch.delenv(home.HOME_ENV, raising=False)

    shared_runs = home.run_root()
    before = _entries(shared_runs)

    root = _sandbox(tmp_path, "probe.sh:")
    (root / "harness" / "probe" / "main.py").write_text(
        PROBE_FROM_THE_CONSUMER.format(bin_dir=str(ROOT / "harness" / "bin"), run=PROBE_RUN),
        encoding="utf-8",
    )
    try:
        report = audit(load_manifest(_manifest(root, _body(root))), root=root, allow_dirty=True)
        row = report.rows[0]
        assert (row.answer, row.refuse) == (True, True), render(report)

        lakes = sorted(scratch.glob("selftest-probe-answer-*"))
        assert len(lakes) == 1, f"expected one lake under {scratch}, got {[p.name for p in lakes]}"
        assert (lakes[0] / "lake" / PROBE_RUN).is_dir(), (
            f"the row's run is not in its own lake: {sorted(p.name for p in lakes[0].rglob('*'))}"
        )
        assert _entries(shared_runs) == before, (
            f"the row wrote into the shared runs root {shared_runs} "
            f"({before} entries before, {_entries(shared_runs)} after)"
        )
    finally:
        # The red run of this test dirties the owner's lake by exactly this one named directory;
        # a regression must not leave anything behind it (the lake is not the test's to keep).
        shutil.rmtree(shared_runs / PROBE_RUN, ignore_errors=True)


def test_an_over_budget_entry_is_a_finding_not_a_skip(tmp_path: Path) -> None:
    root = _sandbox(tmp_path, "probe.sh:")
    body = (
        _body(root)
        .replace("timeout = 5", "timeout = 1")
        .replace('args = [], expect = "row"', 'args = ["--sleep"], expect = "row"')
    )
    report = audit(load_manifest(_manifest(root, body)), root=root, allow_dirty=True)
    row = report.rows[0]
    assert row.answer is False
    assert "timeout" in row.answer_detail, render(report)


def test_the_page_carries_the_counts_the_brief_promises(tmp_path: Path) -> None:
    root = _sandbox(tmp_path, "probe.sh:")
    page = render(audit(load_manifest(_manifest(root, _body(root))), root=root, allow_dirty=True))
    first = page.splitlines()[0]
    assert first.startswith("selftest: 1 instrument · 1 answer · 1 refuse"), first
    assert page.splitlines()[-1].startswith("selftest: exit 0"), page


def test_discover_finds_a_main_guard_and_an_argparse_import_and_skips_tests(tmp_path: Path) -> None:
    root = _sandbox(tmp_path)
    (root / "harness" / "tests").mkdir()
    (root / "harness" / "tests" / "test_x.py").write_text("import argparse\n", encoding="utf-8")
    found = discover_entry_points(root)
    assert found == ("harness/probe/main.py",), found


# --- the real tree: the one instrument that is on this base ---------------------------------


def test_the_capacity_report_row_answers_and_refuses_on_this_tree() -> None:
    """If the `—`-with-exit-0 defect returns, or the refusal loses its reason, this is red."""
    manifest = load_manifest(ROOT / "harness" / "selftest.toml")
    row = next(r for r in manifest.rows if r.name == "capacity-report")
    report = audit(manifest, root=ROOT, allow_dirty=True, only=row.name)
    graded = report.rows[0]
    assert graded.answer is True, graded.answer_detail
    assert graded.refuse is True, graded.refuse_detail


def test_every_entry_point_on_disk_is_registered_in_the_manifest() -> None:
    manifest = load_manifest(ROOT / "harness" / "selftest.toml")
    report = audit(manifest, root=ROOT, allow_dirty=True, rows=False)
    assert report.unregistered == (), render(report)


# --- the same question in reverse, twice: reachable-but-unrowed, and rowed-but-unreachable ---


def test_no_make_recipe_runs_a_script_this_tree_does_not_carry() -> None:
    """The blind review's case A (2026-12-15), on the real tree: the direction both gates missed.

    `script_commands` keeps only files that are on disk, so a recipe running a script deleted out
    from under it produced neither an `unrouted` script (there is no file to report) nor a
    dangling path (`dead-names` sweeps source, not the `Makefile`). The recipe kept working on
    every other machine and reported nothing here.
    """
    dangling = dead_recipe_scripts()
    assert dangling == (), (
        f"a make recipe runs a script this tree does not have, as `target:line path`: {dangling}"
        f" — re-point the recipe or delete it; nothing else reads a Makefile recipe"
    )


def test_a_forged_recipe_naming_a_missing_script_names_its_target_and_line(
    tmp_path: Path,
) -> None:
    """The red path: the target a reader must grep for, and the line they must edit.

    A bare path would send them looking; `gate:2` is the pair they can open. The commented-out
    line is here because `RECIPE_LINE` already refuses tab-led comments — a deletion note that
    names the retired script is a citation, and this scan must not turn retractions into reds.
    """
    root = _sandbox(tmp_path)
    _with_script(
        root,
        "gate:\n"
        "\t# this used to run scripts/gone_long_ago.py\n"
        "\tuv run python scripts/gate.py\n"
        "\t@uv run python scripts/does_not_exist.py --flag\n",
    )
    assert dead_recipe_scripts(root) == ("gate:4 scripts/does_not_exist.py",)


def _script_gaps(
    manifest: Manifest, root: Path = ROOT
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """(scripts a recipe runs with no row, script rows no recipe reaches) — both directions.

    Two owners, read once each: `script_commands` reads the recipe lines out of the `Makefile`,
    `Manifest` is the registry. Nothing here parses either file a second time, so a row and a target
    cannot drift apart behind a scanner that only knows one of them.
    """
    reached = set(script_commands(root))
    declared = {entry for entry in manifest.entries if entry.startswith("scripts/")}
    accounted = declared | set(manifest.excluded_paths(sorted(reached)))
    return tuple(sorted(reached - accounted)), tuple(sorted(declared - reached))


def test_a_make_recipe_and_the_manifest_reach_the_same_scripts() -> None:
    """Both directions, because each rots alone and each is the same lie.

    A target that runs a script with no row is the blocker this branch shipped (three of its four,
    2026-12-15); a row for a script no recipe reaches is that defect one edit later — `who` was the
    first instance, kept alive by a row nothing compared to a target. Each assertion names its own
    side, so the red says which file to add and which to retire.
    """
    manifest = load_manifest(MANIFEST)
    unrouted, orphan = _script_gaps(manifest)
    # The third direction, and the reason the other two are not enough on their own: a row whose
    # `entry` is not a file, or whose `command` names no target, is computed by `validate_registry`
    # on every page and was asserted by nothing, so `PHANTOM` could print and no test mind.
    phantom = audit(manifest, root=ROOT, allow_dirty=True, rows=False).phantom
    assert phantom == (), f"a row describes something this tree does not have: {phantom}"
    assert unrouted == (), (
        f"a real make recipe runs a script with no selftest.toml row: {unrouted} — add an"
        f" [[instrument]] row, or one [[excluded]] row saying why the family cannot be judged"
    )
    assert orphan == (), (
        f"selftest.toml declares a scripts/ entry no make recipe reaches: {orphan} — give it a"
        f" target, or move the row to [[unlanded]] with the reason it is gone"
    )


def test_the_two_registry_directions_red_with_both_names(tmp_path: Path) -> None:
    """The forged tree: one recipe with no row, one row with no recipe, both named in one read."""
    root = _sandbox(tmp_path)
    _with_script(root, "gate:\n\tuv run python scripts/gate.py\n")
    body = _body(root) + '\n[[registered]]\nentry = "scripts/row_only.py"\nwhy = "forged"\n'
    unrouted, orphan = _script_gaps(load_manifest(_manifest(root, body)), root)
    assert unrouted == ("scripts/gate.py",), unrouted
    assert orphan == ("scripts/row_only.py",), orphan


# --- a path is not an import: pyrefly sees `import x`, nothing saw "scripts/x.py" ----------------

#: An argv element naming a script on this tree. Anchored: a sentence that *mentions* a retired
#: script is a citation, and a citation of a deleted file is what the docs are supposed to keep.
ARGV_SCRIPT = re.compile(r"^scripts/[A-Za-z0-9_./-]+\.py$")

#: The four trees this repository runs. A path here is a claim about this checkout.
TREES = ("scripts", "harness", "backend", "plugins")


def _dangling_argv_scripts(root: Path = ROOT) -> tuple[str, ...]:
    """Every `scripts/x.py` passed as an argv element in source, whose file is not on the tree.

    The review's proof (2026-12-15): `import fit_showcase` reds `pyrefly`, but
    `subprocess.run(["uv", "run", "python", "scripts/fit_showcase.py"])` was green in every gate.
    The subject is a list of string literals — how a child process is spelled (`subprocess.run`, an
    `ARGV`/`RUNNER` constant, a fixture) — because that is a claim the tree can execute. A path
    named inside one prose string is a citation of history, and a history that names what it
    deleted is correct (`scripts/explain_targets.py` says "the deleted scripts/gen_utilization.py").

    Tests are out of scope and say so: `scripts/tests/` and `harness/tests/` build throwaway trees
    under `tmp_path`, so their argv names files that are supposed never to exist here. So is
    everything outside the four trees this repository runs (`.venv`, `frontend/node_modules`,
    `harness-local/*/evidence`): a probe in an evidence directory is a record of what someone
    typed, not a command the tree offers.
    """
    dangling: list[str] = []
    for tree_root in TREES:
        for path in sorted((root / tree_root).rglob("*.py")) if (root / tree_root).is_dir() else ():
            parts = path.relative_to(root).parts
            if "tests" in parts or "node_modules" in parts or "__pycache__" in parts:
                continue
            try:
                tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                if not isinstance(node, ast.List | ast.Tuple) or not node.elts:
                    continue
                literals = [e.value for e in node.elts if isinstance(e, ast.Constant)]
                if len(literals) != len(node.elts):
                    continue
                for value, element in zip(literals, node.elts, strict=True):
                    if (
                        isinstance(value, str)
                        and ARGV_SCRIPT.match(value)
                        and not (root / value).is_file()
                    ):
                        where = path.relative_to(root).as_posix()
                        dangling.append(f"{where}:{element.lineno} {value}")
    return tuple(dangling)


def test_every_script_a_source_file_runs_by_path_is_a_file_on_this_tree() -> None:
    """The direction `test_every_entry_point_...` cannot see: a named path, not an import."""
    dangling = _dangling_argv_scripts()
    assert dangling == (), (
        f"source names scripts as argv and no such file is here: {dangling} — an import reds"
        f" pyrefly, a path in a string was green in every gate"
    )


def test_a_forged_subprocess_naming_a_missing_script_is_named_by_file_and_line(
    tmp_path: Path,
) -> None:
    """The review's own probe, as a red: the file that would have lied, and the path it named."""
    root = tmp_path / "tree"
    (root / "scripts").mkdir(parents=True)
    (root / "scripts" / "_lie_probe.py").write_text(
        'import subprocess\n\nsubprocess.run(["uv", "run", "python", "scripts/fit_showcase.py"],'
        " check=True)\n",
        encoding="utf-8",
    )
    assert _dangling_argv_scripts(root) == ("scripts/_lie_probe.py:3 scripts/fit_showcase.py",)


# --- three inputs for the registry: a valid file, bad syntax, and a bad shape -----------------
#
# LAW-QUEUE §48: a config defect must refuse by name. A traceback out of a *manifest* reads like a
# broken gate, and the reader debugs the wrong file. Every case below goes through `main`, because
# `load_manifest` raising is not the promise — the promise is what a person sees when they run it.

BAD_INPUTS = {
    # syntax: unterminated table array
    "syntax": '[[instrument\nname = "x"\n',
    # shape: the section is not a list of tables at all
    "null-shaped": "instrument = [1, 2]\n",
    # shape: a row that is a list, not a table — the `null` hole, in TOML's spelling
    "row-is-a-list": '[[instrument]]\nname = "x"\nvalid = []\ninvalid = []\n',
    # shape: an empty registry, which would print "0 instruments · all green"
    "empty": "instrument = []\n",
    # shape: a row missing the command it runs (the `runs=` a registry row must have)
    "missing-runs": (
        '[[instrument]]\nname = "x"\nentry = "harness/probe/main.py"\n'
        'timeout = 5\ninvoker = "manual: t"\n'
        'valid = { args = [], expect = "row" }\ninvalid = { args = [], expect = "refuses" }\n'
    ),
}


@pytest.mark.parametrize("case", sorted(BAD_INPUTS))
def test_a_bad_manifest_refuses_by_name_and_never_tracebacks(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], case: str
) -> None:
    path = _manifest(tmp_path, BAD_INPUTS[case])
    code = main(["--manifest", str(path), "--root", str(tmp_path), "--allow-dirty"])
    assert code == 1, f"{case}: exit {code}, not a named config refusal"
    captured = capsys.readouterr()
    assert "Traceback" not in captured.out + captured.err, f"{case}: traceback, not a refusal"
    assert "CONFIG" in captured.err, f"{case}: no CONFIG line: {captured.err!r}"


def test_the_valid_manifest_in_this_checkout_loads_and_names_its_instruments() -> None:
    manifest = load_manifest(ROOT / "harness" / "selftest.toml")
    assert {r.name for r in manifest.rows} >= {"capacity-report", "reviews", "facts", "life"}
    assert all(r.valid.args is not None and r.invalid.expect == "refuses" for r in manifest.rows)


# --- the widening: a gate `scripts/` holds is either registered or named as unregistered --------


def _with_script(root: Path, recipe: str, name: str = "gate") -> Path:
    """A sandbox with `scripts/<name>.py` and a `Makefile` carrying `recipe` (a tab-led line)."""
    (root / "scripts").mkdir(exist_ok=True)
    (root / "scripts" / f"{name}.py").write_text(
        'import argparse\n\nif __name__ == "__main__":\n    pass\n', encoding="utf-8"
    )
    (root / "Makefile").write_text(recipe, encoding="utf-8")
    return root


def test_a_script_a_recipe_runs_is_a_command_the_scan_sees(tmp_path: Path) -> None:
    """The blind review's finding: four gates landed in `scripts/` and `harness/*/*.py` saw none."""
    root = _sandbox(tmp_path)
    _with_script(root, "gate:\n\tuv run python scripts/gate.py\n")
    assert "scripts/gate.py" in discover_entry_points(root), discover_entry_points(root)


def test_a_script_only_a_comment_names_is_not_a_command(tmp_path: Path) -> None:
    """`validate_catalog.py` is named on a tab-indented recipe *comment*; it never existed."""
    root = _sandbox(tmp_path)
    _with_script(root, "gate:\n\t# the validators (scripts/gate.py) never landed\n\t@true\n")
    assert "scripts/gate.py" not in discover_entry_points(root), discover_entry_points(root)


def test_a_script_no_recipe_runs_is_a_step_not_a_command(tmp_path: Path) -> None:
    root = _sandbox(tmp_path)
    _with_script(root, "gate:\n\t@true\n")
    assert "scripts/gate.py" not in discover_entry_points(root), discover_entry_points(root)


def test_a_row_for_a_script_that_is_not_on_the_tree_is_a_phantom_red(tmp_path: Path) -> None:
    """The `who` regression: a registry row for `scripts/who.py` and `make who`, neither exists."""
    root = _sandbox(tmp_path, "probe.sh:")
    body = (
        _body(root)
        .replace('entry = "harness/probe/main.py"', 'entry = "scripts/who.py"')
        .replace(f'command = "{root / "harness" / "probe" / "main.py"}"', 'command = "make who"')
    )
    report = audit(load_manifest(_manifest(root, body)), root=root, allow_dirty=True)
    page = render(report)
    assert report.exit_code() == 1, page
    assert "PHANTOM" in page and "scripts/who.py" in page, page
    assert "make who" in page and "unlanded" in page, page


def test_an_unlanded_name_that_is_on_the_tree_is_a_phantom_red(tmp_path: Path) -> None:
    """The other direction: `reds` and `harness-docs` printed NOT ON THIS TREE while both were."""
    root = _sandbox(tmp_path, "probe.sh:")
    body = _body(root) + '\n[[unlanded]]\nname = "main"\nwhere = "not on any branch"\n'
    report = audit(load_manifest(_manifest(root, body)), root=root, allow_dirty=True)
    page = render(report)
    assert "PHANTOM" in page, page
    assert "IS on this tree" in page, page


def test_an_exclusion_that_matches_nothing_is_a_phantom_red(tmp_path: Path) -> None:
    root = _sandbox(tmp_path, "probe.sh:")
    body = _body(root) + '\n[[excluded]]\nglob = "scripts/gone_*.py"\nwhy = "a family"\n'
    report = audit(load_manifest(_manifest(root, body)), root=root, allow_dirty=True)
    assert "matches no entry point" in render(report), render(report)


# --- the real tree: the registry describes instruments that exist -----------------------------


def test_no_phantom_on_this_tree() -> None:
    """The page's claim in one assertion: every row names a file and a target that runs."""
    report = audit(load_manifest(MANIFEST), root=ROOT, allow_dirty=True, rows=False)
    assert report.phantom == (), render(report)
