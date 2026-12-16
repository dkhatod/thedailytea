"""Every kit verb the trial measures leaves a receipt line, or adoption is an attestation.

Measured before this file: `receipts.jsonl` held **92 rows** and **0** of them named `make quick`,
`make selftest`, `make lane-start`, `make law-check`, `make log-lint`, `make harness-docs` or
`make lanes CLAIM=`. The recorder works (`cap_mb` in 92 of 92) and never saw a kit verb, so the
owner's question -- *are agents using the toolbelt, when they need to* -- was read by hand.

Two halves, because one is cheap and the other is minutes:

- **the wiring** -- static assertions on the Makefile. One variable (`KIT_GUARD`) in front of each
  kit recipe, and `MEMGUARD_KIT=$@` inside it, so the row's `kit` is the target make actually ran
  rather than a second hand-written string that survives a rename. It is not `TDT_`-prefixed:
  `Settings` refuses unknown `TDT_` names and the guard's child builds it (16 Dec). Running the
  seven targets for real costs ~20 s (`quick`) to ~90 s (`selftest`), and a test that runs them is
  a gate nobody keeps.
- **the row** -- the real guard, in a tmp lake. These live here rather than in
  `scripts/tests/test_memguard.py` for the reason that file's sibling states: it is at its recorded
  size budget (177 lines) and a test growing past a budget is not a licence to raise it. The runner
  below is deliberately not that file's `run()`: its question is the kit contract, and the env it
  must set (`MEMGUARD_KIT`, `MEMGUARD_LANE`) is exactly what that helper has no parameter for.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
MAKEFILE = REPO / "Makefile"
GUARD = REPO / "scripts" / "memguard.sh"
sys.path.insert(0, str(REPO))

from harness.core import (  # noqa: E402 - after REPO  # pyrefly: ignore[missing-import]
    guard_env,
    proc,
)

#: The kit verbs this file insists on, as the Makefile spells them.
#:
#: Seven are the kit the trial scores. `verify-fast` is the eighth and a different kind of thing: it
#: is the gate, and until it was guarded `make verify-fast` left three run dirs in the lake and
#: **0** rows in `receipts.jsonl` — so the census read the gate as "no repo tool ran". A gate run is
#: a repo tool run, and the row is the only record a lane leaves when it fixes something without an
#: agent.
KIT = (
    "quick",
    "selftest",
    "lane-start",
    "law-check",
    "log-lint",
    "harness-docs",
    "lanes",
    "verify-fast",
)

#: A target at column zero: `name:`, not an assignment (`:=`, `?=`, `+=`).
_TARGET = re.compile(r"^([A-Za-z0-9][A-Za-z0-9_.-]*):(?!=)")


def app_known_tdt_names() -> set[str]:
    """The `TDT_` names the app declares; every other one is a crosser Settings refuses."""
    backend = REPO / "backend"
    if str(backend) not in sys.path:
        sys.path.append(str(backend))  # a checkout without the editable install
    from app.config import Settings

    return {f"TDT_{field.upper()}" for field in Settings.model_fields}


def derived_sources() -> tuple[Path, ...]:
    """Every non-test Python/shell source under `scripts/`, `harness/`, `backend/app/`, and root.

    No hand list: a new reader anywhere under those trees is scanned without editing this file
    (the app's own sources are scanned too: `backend/app/main.py` reads `TDT_API_HOST`). Tests are
    excluded because they set deliberate junk names; they are not readers of a parameter.
    """
    found = [REPO / "conftest.py", MAKEFILE]
    for base in (REPO / "scripts", REPO / "harness", REPO / "backend" / "app"):
        for path in sorted(base.rglob("*")):
            if path.suffix not in {".py", ".sh"}:
                continue
            if "tests" in path.parts or "__pycache__" in path.parts:
                continue
            if path.name.startswith("test_"):
                continue
            found.append(path)
    return tuple(found)


def derived_tdt_names() -> tuple[str, ...]:
    """Every `TDT_` name the repository's own sources mention, minus the app's settings.

    Scanned rather than mirrored: a hand-maintained list of the guard's parameters is what let
    families
    such as `TDT_LIFE_EVENTS` and `TDT_COVERAGE_NIGHTLY` cross into
    `Settings` unnoticed (16 Dec). The `+` needs a suffix because bare `TDT_` is the prefix's
    prose, not a variable name, and the left boundary keeps `OBSERVER_OWNED_TDT_ENV` from
    yielding a phantom `TDT_ENV`.
    """
    found: set[str] = set()
    for path in derived_sources():
        found.update(
            re.findall(r"(?<![A-Za-z0-9_])TDT_[A-Z0-9_]+", path.read_text(encoding="utf-8"))
        )
    return tuple(sorted(found - app_known_tdt_names()))


def parameter_value(name: str) -> str:
    """A valid rung keeps conftest's profile refusal from masking `Settings` on a profile name."""
    return "laptop-shared" if name.endswith("_PROFILE") else "1"


def recipes() -> dict[str, str]:
    """Each make target's recipe as one string: its tab-indented lines, joined."""
    found: dict[str, list[str]] = {}
    current: list[str] | None = None
    for line in MAKEFILE.read_text(encoding="utf-8").splitlines():
        target = _TARGET.match(line)
        if target:
            current = found.setdefault(target.group(1), [])
            continue
        if line.startswith("\t") and current is not None:
            current.append(line)
        elif not line.strip():
            continue
        else:
            current = None
    return {name: "\n".join(lines) for name, lines in found.items()}


def definition() -> list[str]:
    """The lines that set `KIT_GUARD`: the one place a kit verb becomes a guarded run."""
    text = MAKEFILE.read_text(encoding="utf-8")
    return [line for line in text.splitlines() if re.match(r"^KIT_GUARD\s*[?:+]?=", line)]


def run_kit(
    target: str,
    command: list[str],
    tmp_path: Path,
    lane: str | None = None,
    cwd: Path | None = None,
) -> dict:
    """Run the real guard as a kit recipe does, and return the row it wrote."""
    rows = tmp_path / "receipts.jsonl"
    env = {
        "MEMGUARD_RECEIPT": str(tmp_path / "receipt.txt"),
        "MEMGUARD_RECEIPTS": str(rows),
        "MEMGUARD_QUIET": "1",
        "MEMGUARD_KIT": target,
        "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
    }
    if lane is not None:
        env["MEMGUARD_LANE"] = lane
    done = proc.run(["sh", str(GUARD), "512", "30", *command], env=env, cwd=cwd, timeout=60)
    written = [line for line in rows.read_text().splitlines() if line.strip()]
    assert written, (done.code, done.stderr)
    return json.loads(written[-1])


# --- 1. the wiring -----------------------------------------------------------


def test_every_kit_verb_runs_through_the_one_recorder() -> None:
    """Accident: a kit command is a row nobody writes, so adoption is read by hand forever."""
    line = definition()
    assert len(line) == 1 and "scripts/memguard.sh" in line[0], line
    found = recipes()
    missing = [name for name in KIT if "$(KIT_GUARD)" not in found.get(name, "")]
    assert not missing, f"these kit verbs leave no receipt row: {', '.join(missing)}"


def test_the_target_name_is_the_row_not_a_second_string_that_can_disagree() -> None:
    """`MEMGUARD_KIT=$@` is the whole trick: the row says `quick` because make ran `quick`.

    A recipe that spelled `MEMGUARD_KIT=quick` by hand would keep saying `quick` after a rename, and
    a copy-paste would make two verbs report one name -- the drift the row exists to end.
    """
    line = definition()
    assert any("MEMGUARD_KIT=$@" in one for one in line), line
    for name in KIT:
        recipe = recipes()[name]
        assert "$(KIT_GUARD)" in recipe and "MEMGUARD_KIT=" not in recipe, name


def test_the_kit_verb_crosses_under_a_name_the_app_does_not_police(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Two rules, one seam: the guard's parameter is outside `TDT_`, and a typo in a setting still
    reds.

    Measured before this (16 Dec): `KIT_GUARD` exported `TDT_KIT` into every guarded command, so
    `make verify-fast`'s suite stage died at collection -- `unknown environment variable(s):
    TDT_KIT` in `harness/tests/test_schemathesis_app.py` -- because the child builds `Settings`,
    which refuses every unknown `TDT_` name (`backend/app/config.py`). The parameter now carries
    memguard's own prefix instead, like `VISIBILITY_HOME` lives outside `TDT_`. The app's rule is
    untouched: a mis-typed setting (`TDT_TYPOED_SETTING_NAME`) still raises.
    """
    line = definition()
    assert len(line) == 1, line
    assignment = re.match(r"^KIT_GUARD\s*[?:+]?=\s*([A-Za-z_][A-Za-z0-9_]*)=", line[0])
    assert assignment, line
    name = assignment.group(1)
    assert not name.upper().startswith("TDT_"), name

    backend = REPO / "backend"
    if str(backend) not in sys.path:
        sys.path.append(str(backend))  # a checkout without the editable install
    from app.config import Settings

    known = app_known_tdt_names()
    for other in sorted(os.environ):
        if other.upper().startswith("TDT_") and other.upper() not in known:
            monkeypatch.delenv(other)
    app_settings = {"database_url": "postgresql://dead.invalid/db", "secrets_key": "k" * 32}
    monkeypatch.setenv(name, "verify-fast")
    assert Settings(performance_dir="", **app_settings).environment == "development"

    monkeypatch.setenv("TDT_TYPOED_SETTING_NAME", "x")
    with pytest.raises(ValueError, match="TDT_TYPOED_SETTING_NAME"):
        Settings(performance_dir="", **app_settings)


def test_every_derived_tdt_name_crosses_only_when_the_guard_says_so(tmp_path: Path) -> None:
    """Derived, not enumerated: the three later families red here, not after a lane hits them.

    `Settings` refuses every unknown `TDT_` name; the guard's own sources may mention `TDT_` names
    (its parameters, the capacity helper's, the test runner's), and every one not declared by the
    app
    must be kept from the child. Setting every derived name at once runs the Settings-building
    suite; a hand-maintained mirror would pass while missing a family, as it did on 16 Dec.
    """
    parameters = derived_tdt_names()
    assert parameters, "the scan found no TDT_ names; it is not reading its sources"
    assert app_known_tdt_names() == guard_env.declared_tdt_names(REPO)
    popped = guard_env.popped_tdt_names(REPO)
    assert set(parameters) == set(popped), (parameters, popped)
    assert not (app_known_tdt_names() & set(parameters)), "a declared setting belongs in the child"
    assert "TDT_TYPOED_SETTING_NAME" not in popped
    rows = tmp_path / "receipts.jsonl"
    env = {
        "MEMGUARD_RECEIPT": str(tmp_path / "receipt.txt"),
        "MEMGUARD_RECEIPTS": str(rows),
        "MEMGUARD_QUIET": "1",
        "MEMGUARD_KIT": "verify-fast",
        "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
        **{name: parameter_value(name) for name in parameters},
    }
    suite = REPO / "harness" / "tests" / "test_schemathesis_app.py"
    done = proc.run(
        ["sh", str(GUARD), "512", "60", sys.executable, "-m", "pytest", str(suite), "-q"],
        env=env,
        cwd=tmp_path,
        timeout=120,
    )
    assert done.code == 0, (parameters, done.code, done.stderr[-1200:])
    assert "7 passed" in done.stdout, (parameters, done.stdout[-400:])
    row = json.loads(rows.read_text().splitlines()[-1])
    assert row["kit"] == "verify-fast" and row["exit"] == 0, row


def test_the_capacity_helper_strips_every_derived_parameter_before_the_child(
    tmp_path: Path,
) -> None:
    """The helper forks the child, so it is the second launch path that must strip them too.

    The helper is taken directly (`python -m harness.core.capacity guard`) with the pytest
    interpreter, not through the shell's `.venv`/`uv` discovery: the old form skipped without
    `.venv`, so CI had no proof of `capacity_guard._spawn`'s scrub at all. `plan` and `stats`
    prove the helper reached `_spawn`; the child prints the `TDT_` names it inherited.
    """
    parameters = derived_tdt_names()
    assert parameters, "the scan found no TDT_ names; it is not reading its sources"
    rows = tmp_path / "receipts.jsonl"
    plan = tmp_path / "plan"
    stats = tmp_path / "stats"
    env = {
        "MEMGUARD_RECEIPT": str(tmp_path / "receipt.txt"),
        "MEMGUARD_RECEIPTS": str(rows),
        "MEMGUARD_QUIET": "1",
        "MEMGUARD_KIT": "verify-fast",
        "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
        **{name: parameter_value(name) for name in parameters},
    }
    probe = (
        "import json, os; print(json.dumps(sorted(k for k in os.environ if k.startswith('TDT_'))))"
    )
    done = proc.run(
        [
            sys.executable,
            "-m",
            "harness.core.capacity",
            "guard",
            "--plan",
            str(plan),
            "--stats",
            str(stats),
            "--root",
            str(tmp_path),
            "--weight",
            "1",
            "--label",
            "fork-scrub",
            "--nowait",
            "--",
            sys.executable,
            "-c",
            probe,
        ],
        env=env,
        cwd=REPO,
        timeout=60,
    )
    assert done.code == 0, (done.code, done.stderr[-800:])
    assert done.stdout.strip().splitlines()[-1] == "[]", (done.stdout, done.stderr)
    assert "capacity=" in plan.read_text(encoding="utf-8"), plan.read_text(encoding="utf-8")
    assert "cpu_s=" in stats.read_text(encoding="utf-8"), stats.read_text(encoding="utf-8")
    guarded = proc.run(
        ["sh", str(GUARD), "512", "60", sys.executable, "-c", probe],
        env=env,
        cwd=REPO,
        timeout=60,
    )
    assert guarded.code == 0, (guarded.code, guarded.stderr[-800:])
    assert guarded.stdout.strip().splitlines()[-1] == "[]", (guarded.stdout, guarded.stderr)
    row = json.loads(rows.read_text().splitlines()[-1])
    assert row["kit"] == "verify-fast" and row["exit"] == 0, row


def test_a_typoed_setting_is_not_popped_while_a_real_setting_is_kept(tmp_path: Path) -> None:
    """The rule pops names the tree mentions; a typo nobody mentions still reaches `Settings`.

    `TDT_PERFORMANCE_DIR` is declared by `Settings`, so it passes through unchanged; a mis-typed
    setting is not in the sources and is not popped, so `Settings` still refuses it (leg (c) in
    `test_the_kit_verb_crosses_under_a_name_the_app_does_not_police` pins the refusal itself).
    """
    rows = tmp_path / "receipts.jsonl"
    env = {
        "MEMGUARD_RECEIPT": str(tmp_path / "receipt.txt"),
        "MEMGUARD_RECEIPTS": str(rows),
        "MEMGUARD_QUIET": "1",
        "MEMGUARD_KIT": "verify-fast",
        "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
        "TDT_PERFORMANCE_DIR": str(tmp_path / "perf"),
        "TDT_TYPOED_SETTING_NAME": "x",
        "TDT_API_HOST": "0.0.0.0",  # noqa: S104 - a setting value, not a bind
    }
    probe = (
        "import json, os; print(json.dumps(sorted(k for k in os.environ if k.startswith('TDT_'))))"
    )
    done = proc.run(
        ["sh", str(GUARD), "512", "60", sys.executable, "-c", probe],
        env=env,
        cwd=tmp_path,
        timeout=60,
    )
    assert done.code == 0, (done.code, done.stderr[-800:])
    assert done.stdout.strip().splitlines()[-1] == (
        '["TDT_PERFORMANCE_DIR", "TDT_TYPOED_SETTING_NAME"]'
    ), (done.stdout, done.stderr)


def test_a_nested_guard_keeps_the_callers_own_parameters_in_the_inner_row(tmp_path: Path) -> None:
    """The guard's caller parameters cross in `MEMGUARD_*`, so an inner guard still sees them.

    Before: `TDT_CAPACITY=0 TDT_WEIGHT=7 TDT_LANE=probe TDT_CLASS=gate sh scripts/memguard.sh
    512 60 sh scripts/memguard.sh 512 60 true` lost lane/class/weight and recorded
    capacity=held in the inner row, because the outer guard popped its own TDT_-prefixed parameters
    before launching the inner guard. The base (0947fc175) kept all four.

    The guard picks its helper as `.venv/bin/python`, else `uv run python`, else `python3` on
    PATH; a restricted PATH alone found `/usr/bin/python3` (3.9, no `tomllib`), so the helper
    never ran and the row read `capacity=unknown`. The stub `python3` is this pytest interpreter,
    so the test proves the nested row in a fresh worktree with no `.venv` and no `uv` on PATH.
    """
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "python3").symlink_to(sys.executable)
    rows = tmp_path / "receipts.jsonl"
    env = {
        "MEMGUARD_RECEIPT": str(tmp_path / "receipt.txt"),
        "MEMGUARD_RECEIPTS": str(rows),
        "MEMGUARD_QUIET": "1",
        "PATH": f"{bin_dir}:/usr/bin:/bin:/usr/sbin:/sbin",
        "MEMGUARD_CAPACITY": "0",
        "MEMGUARD_WEIGHT": "7",
        "MEMGUARD_LANE": "probe",
        "MEMGUARD_CLASS": "gate",
    }
    done = proc.run(
        ["sh", str(GUARD), "512", "60", "sh", str(GUARD), "512", "60", "true"],
        env=env,
        cwd=REPO,
        timeout=120,
    )
    assert done.code == 0, (done.code, done.stderr[-800:])
    written = [json.loads(line) for line in rows.read_text().splitlines() if line.strip()]
    assert len(written) >= 2, written
    inner, outer = written[-2], written[-1]  # the inner guard exits first and writes its row
    assert (inner["lane"], inner["class"], inner["capacity"]) == (
        "probe",
        "gate",
        "off",
    ), inner
    assert (outer["lane"], outer["class"], outer["capacity"]) == (
        "probe",
        "gate",
        "off",
    ), outer
    assert inner["weight"] == outer["weight"] and inner["weight"] > 2, (
        inner["weight"],
        outer["weight"],
    )


def test_a_name_the_app_reads_outside_the_scanned_dirs_is_popped(tmp_path: Path) -> None:
    """`TDT_API_HOST` is read by `backend/app/main.py`, outside `scripts/` and `harness/`.

    Measured at 34514ebd3: `TDT_API_HOST=0.0.0.0` survived the scrub and the guarded child's
    `Settings` refused it (`SETTINGS_REFUSED unknown environment variable(s): TDT_API_HOST`).
    The scan now covers `backend/app` non-test sources too, with declared `Settings` names exempt.
    """
    assert "TDT_API_HOST" in derived_tdt_names()
    rows = tmp_path / "receipts.jsonl"
    env = {
        "MEMGUARD_RECEIPT": str(tmp_path / "receipt.txt"),
        "MEMGUARD_RECEIPTS": str(rows),
        "MEMGUARD_QUIET": "1",
        "MEMGUARD_KIT": "verify-fast",
        "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
        "TDT_API_HOST": "0.0.0.0",  # noqa: S104 - a setting value, not a bind
    }
    probe = (
        "import json, os, sys\n"
        f"sys.path.insert(0, {str(REPO / 'backend')!r})\n"
        "from app.config import Settings\n"
        "app = Settings(performance_dir='', database_url='postgresql://dead.invalid/db',"
        " secrets_key='k' * 32)\n"
        "print(json.dumps(sorted(k for k in os.environ if k.startswith('TDT_'))))\n"
        "print(app.environment)"
    )
    done = proc.run(
        ["sh", str(GUARD), "512", "60", sys.executable, "-c", probe],
        env=env,
        cwd=tmp_path,
        timeout=60,
    )
    assert done.code == 0, (done.code, done.stderr[-800:])
    lines = done.stdout.strip().splitlines()
    assert "[]" in lines and lines[-1] == "development", (lines, done.stderr[-400:])
    assert "SETTINGS_REFUSED" not in done.stderr, done.stderr


def test_a_target_that_is_not_a_kit_verb_does_not_pay_for_the_guard() -> None:
    """No blanket: `make verdict` reads a lake, it does not measure a run.

    Wrapping every recipe would put a capacity slot and a guarded second in front of commands that
    answer in milliseconds -- the guard is a decision per target, and this asserts it stayed one.
    """
    found = recipes()
    assert "$(KIT_GUARD)" not in found["verdict"], found["verdict"]
    assert "$(KIT_GUARD)" not in found["reds"], found["reds"]


# --- 2. the row --------------------------------------------------------------


def test_a_kit_run_records_the_target_the_lane_and_the_child_exit(tmp_path: Path) -> None:
    """The row that makes the owner's question measurable: which verb, which lane, what exit.

    A receipt naming a kit target it never ran would be the same lie as a gate that prints `ok`,
    so `kit` comes from the env the recipe set, never from guessing at the argv.
    """
    row = run_kit("quick", ["sh", "-c", "exit 3"], tmp_path, lane="probe")
    assert (row["kit"], row["lane"], row["exit"]) == ("quick", "probe", 3), row
    assert isinstance(row["seconds"], int) and isinstance(row["peak_mb"], int), row


def test_a_command_that_is_not_a_kit_verb_still_leaves_its_row(tmp_path: Path) -> None:
    """No regression: the recorder's first duty is every guarded run, kit or not.

    The row must say `null` rather than the name of a verb nobody ran -- a guard that guessed a
    kit from the argv would count `pytest` as `make quick` the day the two disagree.
    """
    rows = tmp_path / "receipts.jsonl"
    env = {
        "MEMGUARD_RECEIPT": str(tmp_path / "receipt.txt"),
        "MEMGUARD_RECEIPTS": str(rows),
        "MEMGUARD_QUIET": "1",
        "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
    }
    done = proc.run(["sh", str(GUARD), "512", "30", "true"], env=env, timeout=60)
    assert done.code == 0, done.stderr
    row = json.loads(rows.read_text().splitlines()[-1])
    assert row["kit"] is None, row
    assert row["exit"] == 0 and "seconds" in row, row


def test_the_lane_is_the_branch_name_without_its_lane_prefix(tmp_path: Path) -> None:
    """A lane's worktree branch is `lane/<name>`; its claim, its log and its receipts agree.

    `harness/session/receipts_rows.py` already reads `receipt["lane"]` with that exact fallback, so
    a row that left it to the reader made every lane-scoped join a guess about the branch spelling.
    A branch that is not `lane/<name>` is its own id, and a headless checkout is
    `detached:<short-sha>`: the row names *something* a reader can join on, and `lane_source` says
    whether the lane said it or the tree did.
    """
    # The guard derives the lane from the tree it runs in -- here, this checkout's own branch.
    probe = {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin"}
    head = proc.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=REPO, env=probe)
    branch = head.stdout.strip()
    sha = proc.run(["git", "rev-parse", "HEAD"], cwd=REPO, env=probe).stdout.strip()
    if branch.startswith("lane/"):
        expected, source = branch.removeprefix("lane/"), "branch"
    elif branch and branch != "HEAD":
        expected, source = branch, "branch"
    else:
        expected, source = f"detached:{sha[:7]}", "detached"
    row = run_kit("lanes", ["true"], tmp_path, cwd=REPO)
    assert (row["lane"], row["lane_source"]) == (expected, source), (row["lane"], branch)


def test_the_guarded_child_imports_what_the_lane_imports(tmp_path: Path) -> None:
    """The capacity helper's `sys.path` is not the child's: `harness/bin/harness.py` shadows it.

    Measured 15 Dec, the gate's suite stage wrapped for the first time: exit 2 on a **clean** tree,
    `ModuleNotFoundError: No module named 'harness.core'`. The guard started its capacity helper
    with `PYTHONPATH=<checkout>`; the helper forks the child, so the child inherited it, and
    `harness/bin` first on that path makes `import harness` a module rather than the package. A
    guard may change when a command runs and how much it may spend; it may not change what its
    child imports, or its red is a report about a tree nobody has.
    """
    probe = tmp_path / "probe.py"
    probe.write_text(
        "import os\nprint(os.environ.get('PYTHONPATH', '<unset>'))\n", encoding="utf-8"
    )
    for given in ("", "/lane/own/path"):
        env = {
            "MEMGUARD_RECEIPT": str(tmp_path / "receipt.txt"),
            "MEMGUARD_RECEIPTS": str(tmp_path / "receipts.jsonl"),
            "MEMGUARD_QUIET": "1",
            "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
        }
        if given:
            env["PYTHONPATH"] = given
        done = proc.run(
            ["sh", str(GUARD), "512", "30", sys.executable, str(probe)], env=env, timeout=60
        )
        assert done.code == 0, (given, done.stderr)
        assert done.stdout.strip().splitlines()[-1] == (given or "<unset>"), (given, done.stdout)
