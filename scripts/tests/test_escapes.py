"""`scripts/escapes.py` bites: escapes derived from a ledger pair in a real git tree, or refused.

Every test builds its own tree: a defect is only an escape if git says the guard was there at the
sha the defect entered, so a fixture without git could not tell the two rules apart. The refusal is
the other half of the instrument -- a ledger with nothing decidable, an empty ledger and a window
that holds no defect are exit 2, never `0 escapes`.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

SCRIPTS = Path(__file__).resolve().parents[1]
ROOT = Path(__file__).resolve().parents[2]
for _path in (str(ROOT), str(SCRIPTS)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import escapes  # noqa: E402  # pyrefly: ignore[missing-import]
import makefile_census  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.proc import run as proc_run  # noqa: E402  # pyrefly: ignore[missing-import]


def git(repo: Path, *args: str) -> str:
    """`git` in the fixture tree through the repo's own process primitive, never a raw runner."""
    done = proc_run(("git", "-C", str(repo), *args), timeout=60)
    assert done.code == 0, f"git {args} -> {done.code} {done.stderr}"
    return str(done.stdout).strip()


def write(repo: Path, files: dict[str, str]) -> None:
    for name, text in files.items():
        target = repo / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")


def tree(tmp_path: Path, files: dict[str, str]) -> tuple[Path, str]:
    """A committed tree holding `files`: its root and the short sha of that commit."""
    repo = tmp_path / "tree"
    repo.mkdir()
    git(repo, "init", "-q")
    git(repo, "config", "user.email", "t@t")
    git(repo, "config", "user.name", "t")
    write(repo, files)
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "one")
    return repo, git(repo, "rev-parse", "--short", "HEAD")


def commit(repo: Path, files: dict[str, str]) -> str:
    write(repo, files)
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "two")
    return git(repo, "rev-parse", "--short", "HEAD")


def day_of(repo: Path, sha: str) -> str:
    return git(repo, "show", "-s", "--format=%cs", sha)


def ledgers(repo: Path, red_rows: list[dict[str, Any]], review_rows: list[dict[str, Any]]) -> None:
    evidence = repo / "evidence"
    evidence.mkdir(exist_ok=True)
    (evidence / "reds.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in red_rows), encoding="utf-8"
    )
    (evidence / "reviews.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in review_rows), encoding="utf-8"
    )


def red(row_id: str, **extra: Any) -> dict[str, Any]:
    """The fields of a well-formed reds row the derivation reads, and nothing else."""
    return {
        "id": row_id,
        "opened": "2026-12-15",
        "source": "red",
        "suite": "scripts/tests",
        "test": "test_early.py",
        **extra,
    }


# --- the derivation: a guard that was there, and one that came later --------------------------


def test_a_guard_there_at_the_entry_sha_escaped_and_a_later_guard_did_not(tmp_path: Path) -> None:
    """The criterion on two rows that differ in one fact: whether `test_later.py` existed then."""
    repo, first = tree(tmp_path, {"scripts/tests/test_early.py": "# guard\n"})
    commit(repo, {"scripts/tests/test_later.py": "# written after the defect\n"})
    ledgers(
        repo,
        [
            red("escaped", introduced_at=first),
            red("late-gate", test="test_later.py", introduced_at=first),
        ],
        [],
    )
    answer = escapes.read(repo, "2026-12-15", "2026-12-15", gates=())
    assert answer is not None
    assert [one.id for one in answer.escaped] == ["escaped"]
    assert [one.id for one in answer.decided if not one.escape] == ["late-gate"]
    assert (answer.observed, len(answer.decided)) == (2, 2)
    argv = ["--root", str(repo), "--since", "2026-12-15", "--until", "2026-12-15"]
    assert escapes.main(argv) == 0


def test_two_escapes_of_one_guard_are_one_class_row_with_two(tmp_path: Path) -> None:
    """The table is one row per class; a page counting defects would print the same guard twice."""
    repo, first = tree(tmp_path, {"scripts/tests/test_early.py": "# guard\n"})
    ledgers(
        repo,
        [red("one", introduced_at=first), red("two", introduced_at=first)],
        [],
    )
    answer = escapes.read(repo, "2026-12-15", "2026-12-15", gates=())
    assert answer is not None
    assert len(answer.escaped) == 2
    assert answer.classes() == [("scripts/tests/test_early.py", 2, 2, 2)]


def test_a_review_row_is_decided_by_its_make_target_and_not_by_the_review(tmp_path: Path) -> None:
    """`found_by` names a gate (`make <target>`) or only the review; only a gate can be blamed."""
    repo, first = tree(tmp_path, {"Makefile": "check:\n\ttrue\n"})
    commit(repo, {"Makefile": "check:\n\ttrue\n\nlater:\n\ttrue\n"})
    ledgers(
        repo,
        [
            {
                "id": "make-there",
                "opened": "2026-12-15",
                "source": "review",
                "introduced_at": first,
                "found_by": "2026-12-15 gates review (`make check`): the gate reports it",
            },
            {
                "id": "make-later",
                "opened": "2026-12-15",
                "source": "review",
                "introduced_at": first,
                "found_by": "2026-12-15 gates review (`make later`): the gate reports it",
            },
        ],
        [],
    )
    gates = [escapes.Gate("check", first), escapes.Gate("later", first)]
    answer = escapes.read(repo, "2026-12-15", "2026-12-15", gates=gates)
    assert answer is not None
    assert [one.id for one in answer.escaped] == ["make-there"]
    assert [one.id for one in answer.decided if not one.escape] == ["make-later"]


# --- the word is gate: a target, a script and a test name must be one ---------------------------


def test_a_make_target_that_is_no_catalogue_gate_is_a_gap_not_an_escape(tmp_path: Path) -> None:
    """`make helper` exists in the Makefile at the sha and is no gate: a gap, never an escape."""
    repo, first = tree(tmp_path, {"Makefile": "check:\n\ttrue\n\nhelper:\n\ttrue\n"})
    ledgers(
        repo,
        [
            {
                "id": "non-gate-target",
                "opened": "2026-12-15",
                "source": "review",
                "introduced_at": first,
                "found_by": "2026-12-15 review (`make helper`): the gate reports it",
            }
        ],
        [],
    )
    answer = escapes.read(repo, "2026-12-15", "2026-12-15", gates=[escapes.Gate("check", first)])
    assert answer is not None
    assert answer.escaped == [] and answer.decided == []
    assert answer.gaps == {
        "the guard the row names (make helper) is not a catalogue gate": 1,
    }, answer.gaps
    assert not answer.measured()


def test_a_script_no_catalogue_gate_runs_is_a_gap_and_a_gate_run_script_escapes(
    tmp_path: Path,
) -> None:
    """Two scripts in the tree at the sha: one a catalogue gate's recipe runs, one nothing runs."""
    scripts = {
        "Makefile": "check:\n\tuv run python scripts/ran.py\n",
        "scripts/ran.py": "print('checked')\n",
        "scripts/real_tool.py": "print('nobody gates this')\n",
    }
    repo, first = tree(tmp_path, scripts)
    ledgers(
        repo,
        [
            {
                "id": "gate-script",
                "opened": "2026-12-15",
                "source": "review",
                "introduced_at": first,
                "found_by": "2026-12-15 review (`scripts/ran.py`): the gate reports it",
            },
            {
                "id": "ungated-script",
                "opened": "2026-12-15",
                "source": "review",
                "introduced_at": first,
                "found_by": "2026-12-15 review (`scripts/real_tool.py`): it reports it",
            },
        ],
        [],
    )
    answer = escapes.read(repo, "2026-12-15", "2026-12-15", gates=[escapes.Gate("check", first)])
    assert answer is not None
    assert [one.id for one in answer.escaped] == ["gate-script"]
    assert answer.gaps == {
        "the guard the row names (scripts/real_tool.py) is run by no catalogue gate": 1,
    }, answer.gaps


def test_a_named_test_is_the_name_in_the_file_at_the_sha_not_the_file(tmp_path: Path) -> None:
    """A `red` row's test is a name in its file: absent today is a gap, absent at the sha not."""
    suite = "scripts/tests/test_early.py"
    guard = "def test_there_then() -> None:\n    pass\n"
    repo, first = tree(tmp_path, {suite: guard})
    commit(repo, {suite: f"{guard}\n\ndef test_written_after() -> None:\n    pass\n"})
    ledgers(
        repo,
        [
            red("named-there", suite=suite, test="test_there_then", introduced_at=first),
            red("named-later", suite=suite, test="test_written_after", introduced_at=first),
            red("named-nowhere", suite=suite, test="test_no_such_name", introduced_at=first),
        ],
        [],
    )
    answer = escapes.read(repo, "2026-12-15", "2026-12-15", gates=())
    assert answer is not None
    assert [one.id for one in answer.escaped] == ["named-there"]
    assert [one.id for one in answer.decided if not one.escape] == ["named-later"]
    assert answer.gaps == {
        f"the guard the row names ({suite}::test_no_such_name) is not in this tree": 1,
    }, answer.gaps


def test_a_script_only_echoed_commented_or_printed_by_a_gate_is_no_gate(tmp_path: Path) -> None:
    """A recipe or reproduce that names a script without executing it runs nothing; a `ci`
    gate's reproduce is parsed for the same token rule as a make recipe."""
    makefile = (
        "check:\n"
        '\t@echo "see scripts/echoed.py"\n'
        "\t# scripts/commented.py is a note in the recipe\n"
        "\tprintf 'scripts/printed.py\\n'\n"
        "\tuv run python scripts/ran.py\n"
    )
    scripts = {
        "Makefile": makefile,
        "scripts/echoed.py": "",
        "scripts/commented.py": "",
        "scripts/printed.py": "",
        "scripts/ran.py": "",
        "scripts/ci_echoed.py": "",
        "scripts/ci_ran.py": "",
    }
    repo, first = tree(tmp_path, scripts)
    names = [
        "echoed.py",
        "commented.py",
        "printed.py",
        "ran.py",
        "ci_echoed.py",
        "ci_ran.py",
    ]
    ledgers(
        repo,
        [
            {
                "id": name.removesuffix(".py"),
                "opened": "2026-12-15",
                "source": "review",
                "introduced_at": first,
                "found_by": f"2026-12-15 review (`scripts/{name}`): the gate reports it",
            }
            for name in names
        ],
        [],
    )
    gates = [
        escapes.Gate("check", first),
        escapes.Gate("ci-echo", first, "ci", 'echo "see scripts/ci_echoed.py"'),
        escapes.Gate("ci-run", first, "ci", "uv run python scripts/ci_ran.py"),
    ]
    answer = escapes.read(repo, "2026-12-15", "2026-12-15", gates=gates)
    assert answer is not None
    assert [one.id for one in answer.escaped] == ["ran", "ci_ran"]
    assert answer.gaps == {
        "the guard the row names (scripts/echoed.py) is run by no catalogue gate": 1,
        "the guard the row names (scripts/commented.py) is run by no catalogue gate": 1,
        "the guard the row names (scripts/printed.py) is run by no catalogue gate": 1,
        "the guard the row names (scripts/ci_echoed.py) is run by no catalogue gate": 1,
    }, answer.gaps


def test_a_script_a_recipe_only_ls_greps_or_test_fs_is_run_by_no_gate(
    tmp_path: Path, capsys: Any
) -> None:
    """`ls`, `grep -n`, `test -f` and the read-only runner forms name the token: a gap.

    `bash -n`, `pytest --collect-only`, `python -c'x'` and `uv run cat` only read the file;
    the same recipe running `./scripts/ran.py` does execute that file, so its row is an escape.
    """
    makefile = (
        "check:\n"
        "\tls scripts/x.py\n"
        "\tgrep -n foo scripts/x.py\n"
        "\ttest -f scripts/x.py\n"
        "\tpython -c 'print(1)' scripts/x.py\n"
        "\tbash -n scripts/x.py\n"
        "\tpytest --collect-only scripts/x.py\n"
        "\tpython -c'x' scripts/x.py\n"
        "\tuv run cat scripts/x.py\n"
        "\t./scripts/ran.py\n"
    )
    repo, first = tree(tmp_path, {"Makefile": makefile, "scripts/x.py": "", "scripts/ran.py": ""})
    rows = [
        {
            "id": one,
            "opened": "2026-12-15",
            "source": "review",
            "introduced_at": first,
            "found_by": f"2026-12-15 review (`scripts/{one}.py`): the gate reports it",
        }
        for one in ("x", "ran")
    ]
    ledgers(repo, rows, [])
    answer = escapes.read(repo, "2026-12-15", "2026-12-15", gates=[escapes.Gate("check", first)])
    assert answer is not None
    assert [one.id for one in answer.escaped] == ["ran"]
    assert answer.gaps == {
        "the guard the row names (scripts/x.py) is run by no catalogue gate": 1,
    }, answer.gaps
    argv = ["--root", str(repo), "--since", "2026-12-15", "--until", "2026-12-15"]
    assert escapes.main(argv) == 2
    assert "0 of 0" in capsys.readouterr().err


def test_uv_run_flags_before_a_runner_are_walked_never_popped() -> None:
    """A flagged `uv run` (the denominator gate's `--no-project --with duckdb`) never crashes
    the classifier and still names `python` as the runner that executes the script."""
    assert not makefile_census.reads_only(
        ["uv", "run", "--no-project", "--with", "duckdb", "python", "scripts/x.py"]
    )
    assert makefile_census.reads_only(["uv", "run", "--quiet", "cat", "scripts/x.py"])
    assert makefile_census.reads_only(["uv", "run", "--help"])
    line = (
        "@uv run --no-project --with duckdb python scripts/denominator.py $(ARGS); "
        'rc=$$?; echo "denominator: exit $$rc" >&2; exit $$rc'
    )
    assert escapes._executed(line, "scripts/denominator.py")


def test_python_m_pytest_and_unittest_run_the_file() -> None:
    """`python -m pytest x.py` runs pytest on x.py, not a read-only inline command."""
    assert not makefile_census.reads_only(["python", "-m", "pytest", "scripts/x.py"])
    assert not makefile_census.reads_only(["python", "-m", "unittest", "scripts/x.py"])
    assert makefile_census.reads_only(["python", "-m", "py_compile", "scripts/x.py"])
    assert escapes._executed("python -m pytest scripts/x.py", "scripts/x.py")
    assert escapes._executed("uv run python -m pytest scripts/x.py", "scripts/x.py")
    assert not escapes._executed("python -m py_compile scripts/x.py", "scripts/x.py")


def test_uv_run_m_module_is_the_python_m_rule() -> None:
    """uv's own `-m <module>` runner: unittest and pytest run the file, py_compile reads it."""
    rows = [
        (["uv", "run", "-m", "unittest", "scripts/x.py"], False),
        (["uv", "run", "--with", "pkg", "-m", "pytest", "scripts/x.py"], False),
        (["uv", "run", "-m", "py_compile", "scripts/x.py"], True),
    ]
    for words, read_only in rows:
        assert makefile_census.reads_only(words) is read_only, words
    assert escapes._executed("uv run -m unittest scripts/x.py", "scripts/x.py")
    assert escapes._executed("uv run --with pkg -m pytest scripts/x.py", "scripts/x.py")
    assert not escapes._executed("uv run -m py_compile scripts/x.py", "scripts/x.py")


def test_uv_run_a_script_path_or_script_flag_runs_the_file() -> None:
    """`uv run x.py` and `-s`/`--script`/`--gui-script` run the file with Python, not read it."""
    rows = [
        (["uv", "run", "scripts/x.py"], False),
        (["uv", "run", "-s", "scripts/x.py"], False),
        (["uv", "run", "--script", "scripts/x.py"], False),
        (["uv", "run", "--gui-script", "scripts/x.py"], False),
        (["uv", "run", "--no-project", "-s", "scripts/x.py"], False),
        (["uv", "run", "--script", "scripts/x.py", "--flag"], False),
        (["uv", "run", "--quiet", "scripts/x.py"], False),
        # a path without `.py` is run too: `uv run scripts/run` executes the file (uv 0.13.15).
        (["uv", "run", "scripts/run"], False),
        (["uv", "run", "-s", "scripts/run"], False),
        (["uv", "run", "--script", "scripts/run"], False),
        (["uv", "run", "--gui-script", "scripts/run"], False),
        # the flags make even a bare name a script: `uv run -s noext` runs ./noext as Python,
        # while `uv run noext` looks it up on PATH (and fails here). This pins the flags.
        (["uv", "run", "-s", "noext"], False),
        (["uv", "run", "--script", "noext"], False),
        (["uv", "run", "--gui-script", "noext"], False),
    ]
    for words, read_only in rows:
        assert makefile_census.reads_only(words) is read_only, words
    assert escapes._executed(
        'uv run harness/bin/harness.py friction "$OBS"', "harness/bin/harness.py"
    )
    assert escapes._executed("uv run -s scripts/x.py arg", "scripts/x.py")
    assert escapes._executed("uv run --script scripts/x.py", "scripts/x.py")
    assert escapes._executed("uv run --gui-script scripts/x.py", "scripts/x.py")
    assert escapes._executed("uv run scripts/run", "scripts/run")
    assert escapes._executed("uv run -s noext", "noext")
    assert not escapes._executed("uv run noext", "noext")
    assert not escapes._executed("uv run cat scripts/x.py", "scripts/x.py")


def test_uv_run_attached_m_module_forms_are_not_module_runners() -> None:
    """uv's `-m`/`--module` is boolean, so `-mX`/`--module=X` never read as a read-only module."""
    assert not makefile_census.reads_only(["uv", "run", "-mpytest", "scripts/x.py"])
    assert not makefile_census.reads_only(["uv", "run", "--module=pytest", "scripts/x.py"])
    assert not makefile_census.reads_only(["uv", "run", "-mpy_compile", "scripts/x.py"])
    assert not makefile_census.reads_only(["uv", "run", "--module=py_compile", "scripts/x.py"])
    assert makefile_census.reads_only(["uv", "run", "-m", "py_compile", "scripts/x.py"])


def test_a_shell_c_payload_is_classified_by_what_it_runs() -> None:
    """`sh -c "python x.py"` runs the script; `sh -c "bash -n x.py"` only checks it."""
    assert not makefile_census.reads_only(["sh", "-c", "python scripts/x.py"])
    assert not makefile_census.reads_only(["bash", "-c", "python scripts/x.py"])
    assert makefile_census.reads_only(["sh", "-c", "bash -n scripts/x.py"])
    assert escapes._executed('sh -c "python scripts/x.py"', "scripts/x.py")
    assert escapes._executed('bash -c "python scripts/x.py"', "scripts/x.py")
    assert not escapes._executed('sh -c "bash -n scripts/x.py"', "scripts/x.py")
    assert not escapes._executed('echo sh -c "python scripts/x.py"', "scripts/x.py")


def test_every_catalogue_gate_recipe_through_executed_never_crashes() -> None:
    """Every real gate recipe's script tokens go through `_executed` without an error, and the
    denominator gate's `--no-project --with duckdb python scripts/denominator.py` is a run."""
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    gates = escapes.catalogue()
    assert gates
    ran: list[tuple[str, str]] = []
    for gate in gates:
        lines = (
            makefile_census.recipe_lines(makefile, gate.id)
            if gate.kind == "make"
            else tuple(str(gate.runs or "").splitlines())
        )
        for line in lines:
            for script in re.findall(r"(?:scripts|harness)/[\w./-]+\.py", line):
                if escapes._executed(line, script):
                    ran.append((gate.id, script))
    assert ("denominator", "scripts/denominator.py") in ran


def test_a_ci_kind_gate_id_in_a_make_row_is_not_a_make_gate(tmp_path: Path) -> None:
    """`make ci-audit` requires a `make`-kind catalogue gate of that id: a `ci` id is no target."""
    repo, first = tree(
        tmp_path,
        {"Makefile": 'check:\n\ttrue\n\nci-audit:\n\techo "local helper"\n'},
    )
    ledgers(
        repo,
        [
            {
                "id": "make-gate",
                "opened": "2026-12-15",
                "source": "review",
                "introduced_at": first,
                "found_by": "2026-12-15 review (`make check`): the gate reports it",
            },
            {
                "id": "ci-id-as-make",
                "opened": "2026-12-15",
                "source": "review",
                "introduced_at": first,
                "found_by": "2026-12-15 review (`make ci-audit`): the gate reports it",
            },
        ],
        [],
    )
    gates = [escapes.Gate("check", first), escapes.Gate("ci-audit", first, "ci")]
    answer = escapes.read(repo, "2026-12-15", "2026-12-15", gates=gates)
    assert answer is not None
    assert [one.id for one in answer.escaped] == ["make-gate"]
    assert answer.gaps == {
        "the guard the row names (make ci-audit) is not a catalogue gate": 1,
    }, answer.gaps


def test_a_def_quoted_in_a_docstring_or_comment_is_no_definition(tmp_path: Path) -> None:
    """The file at the sha is parsed with `ast`: a `def` inside a docstring or a comment is text."""
    suite = "scripts/tests/test_early.py"
    source = (
        '"""\ndef test_ghost_docstring():\n    pass\n"""\n\n'
        "# def test_ghost_comment():\n\n"
        "def test_real() -> None:\n    pass\n"
    )
    repo, first = tree(tmp_path, {suite: source})
    ledgers(
        repo,
        [
            red("docstring-def", suite=suite, test="test_ghost_docstring", introduced_at=first),
            red("comment-def", suite=suite, test="test_ghost_comment", introduced_at=first),
            red("real-def", suite=suite, test="test_real", introduced_at=first),
        ],
        [],
    )
    answer = escapes.read(repo, "2026-12-15", "2026-12-15", gates=())
    assert answer is not None
    assert [one.id for one in answer.escaped] == ["real-def"]
    assert answer.gaps == {
        f"the guard the row names ({suite}::test_ghost_docstring) is not in this tree": 1,
        f"the guard the row names ({suite}::test_ghost_comment) is not in this tree": 1,
    }, answer.gaps


def test_introduced_at_must_be_a_hex_sha_not_a_ref(tmp_path: Path) -> None:
    """`HEAD` and a branch name resolve to today's commit; `deadbeef` is not a commit: all gaps."""
    repo, first = tree(tmp_path, {"scripts/tests/test_early.py": "# guard\n"})
    ledgers(
        repo,
        [
            red("ref-head", introduced_at="HEAD"),
            red("ref-branch", introduced_at="main"),
            red("hex-junk", introduced_at="deadbeef"),
            red("real", introduced_at=first),
        ],
        [],
    )
    answer = escapes.read(repo, "2026-12-15", "2026-12-15", gates=())
    assert answer is not None
    assert [one.id for one in answer.escaped] == ["real"]
    assert answer.gaps == {
        "entry sha 'HEAD' is not a hex sha": 1,
        "entry sha 'main' is not a hex sha": 1,
        "entry sha deadbeef is not a commit in this tree": 1,
    }, answer.gaps


# --- where the data cannot decide, printed and refused -----------------------------------------


def test_a_review_row_naming_only_the_review_that_found_it_blames_no_gate(tmp_path: Path) -> None:
    """Two ways a row cannot be decided, each named: no guard in the row, and no entry sha."""
    repo, first = tree(tmp_path, {"Makefile": "check:\n\ttrue\n"})
    ledgers(
        repo,
        [
            {
                "id": "no-guard",
                "opened": "2026-12-15",
                "source": "review",
                "introduced_at": first,
                "found_by": "2026-12-15 a blind review (evidence/reviews.jsonl#2026-12-15-x); "
                "no test reports it",
            },
            red("no-sha", introduced_at="unknown"),
        ],
        [
            {
                "id": "2026-12-15-x",
                "subject": "scripts/thing.py",
                "subject_sha": first,
                "reviewer": "blind",
                "grid": "g",
                "verdict": "trustworthy",
                "expires": "2027-01-13",
                "at": "2026-12-15T02:00Z",
                "findings": [{"ref": "no-guard", "text": "t"}],
            }
        ],
    )
    answer = escapes.read(repo, "2026-12-15", "2026-12-15", gates=())
    assert answer is not None
    assert answer.decided == []
    assert answer.gaps == {
        "no reporting guard named in the row": 1,
        "no entry sha (introduced_at absent or unknown)": 1,
    }
    assert answer.findings_linked == 1, "the finding is already a reds row, not a second defect"
    assert not answer.measured()
    argv = ["--root", str(repo), "--since", "2026-12-15", "--until", "2026-12-15"]
    assert escapes.main(argv) == 2


# --- the refusal path: absence is never a zero -------------------------------------------------


def test_an_empty_ledger_exits_two_and_never_prints_zero_escapes(
    tmp_path: Path, capsys: Any
) -> None:
    """`0 of 0 measured` is not `0 escapes`: an empty ledger refuses, and says why on stderr."""
    repo, _ = tree(tmp_path, {"Makefile": "check:\n\ttrue\n"})
    ledgers(repo, [], [])
    assert escapes.main(["--root", str(repo)]) == 2
    captured = capsys.readouterr()
    assert "MEASURED NOTHING" in captured.err, captured.err
    assert "0 of 0" in captured.err and "0 escapes" in captured.err, captured.err
    assert "NOT MEASURED" in captured.out, captured.out
    assert escapes.read(repo, gates=()) is not None
    missing = escapes.read(tmp_path / "gone", gates=())
    assert missing is None
    assert escapes.main(["--root", str(tmp_path / "gone")]) == 2


def test_a_window_with_no_defect_refuses_rather_than_reading_zero(tmp_path: Path) -> None:
    """A window that excludes every row is a refusal: the denominator itself is the answer."""
    repo, first = tree(tmp_path, {"scripts/tests/test_early.py": "# guard\n"})
    ledgers(repo, [red("old", opened="2026-12-10", introduced_at=first)], [])
    argv = ["--root", str(repo), "--since", "2026-12-14", "--until", "2026-12-15"]
    assert escapes.main(argv) == 2
    answer = escapes.read(repo, "2026-12-14", "2026-12-15", gates=())
    assert answer is not None and answer.observed == 0 and not answer.measured()


def test_a_bad_date_or_unknown_argument_refuses_with_two(tmp_path: Path) -> None:
    repo, _ = tree(tmp_path, {"Makefile": "check:\n\ttrue\n"})
    ledgers(repo, [], [])
    for argv in (
        ["--root", str(repo), "--since", "not-a-date"],
        ["--root", str(repo), "--since", "2026-12-15", "--until", "2026-12-14"],
        ["--root", str(repo), "--bogus"],
    ):
        assert escapes.main(argv) == 2, argv


# --- the printed reading ------------------------------------------------------------------------


def test_the_reading_names_the_window_the_sha_the_criterion_and_denominators(
    tmp_path: Path, capsys: Any
) -> None:
    """One line a reader can argue with: the number, its lower-bound flag, its gate-week rate."""
    repo, first = tree(tmp_path, {"scripts/tests/test_early.py": "# guard\n"})
    today = day_of(repo, first)
    ledgers(
        repo,
        [
            red("escaped", opened=today, introduced_at=first),
            red("undecided", opened=today, introduced_at="unknown"),
        ],
        [],
    )
    assert escapes.main(["--root", str(repo), "--since", today, "--until", today]) == 0
    printed = capsys.readouterr().out
    assert "1 of 1 decidable defects (of 2 observed in the window)" in printed, printed
    assert "LOWER BOUND" in printed, printed
    assert f"window: {today}..{today} (1 day)" in printed, printed
    assert f"read at {git(repo, 'rev-parse', '--short', 'HEAD')}" in printed, printed
    assert printed.count("criterion:") == 1, printed
    assert "reporting guard" in printed, printed
    assert "defects observed: 2 = 2 reds opened in the window" in printed, printed
    assert "no gate landed in the window" in printed, printed


def test_a_gate_landed_in_the_window_prices_the_rate_per_gate_per_week(tmp_path: Path) -> None:
    """One escape over one gate and a one-day window: 1 / (1 gate * 1/7 week) = 7.00."""
    repo, first = tree(tmp_path, {"scripts/tests/test_early.py": "# guard\n"})
    today = day_of(repo, first)
    ledgers(repo, [red("escaped", opened=today, introduced_at=first)], [])
    gates = [escapes.Gate("g", first)]
    answer = escapes.read(repo, today, today, gates=gates)
    assert answer is not None
    assert answer.gates_in_window == ["g"]
    assert answer.rate is not None
    line = escapes.rate_line(answer)
    assert "7.00 escapes per landed gate per week" in line, line
    assert "1 / 1 gates landed over 0.143 weeks" in line, line
