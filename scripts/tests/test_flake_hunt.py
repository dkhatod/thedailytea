"""The flake instrument's own falsifiers (`scripts/flake_hunt.py`).

A flake hunter that is itself flaky is worse than none: it spends a reviewer's afternoon and
returns "probably fine". So every claim the tool makes is pinned here by something that could
plausibly fail it:

- the **positive control** is the tool's own `--selftest` — a coin must be reported unstable and a
  deterministic file must not — run through the real pipeline, not a mock of it;
- the **wrongness that does not announce itself** is a node keyed by pytest's junit `name`
  attribute alone, where `TestA::test_same` and `TestB::test_same` in one file share an outcome
  and two nodes silently become one. The fixture in `test_same_named_tests_in_two_classes_...` is
  exactly that file, and the ancestor this replaces has the bug;
- the **batch that cost a run** was two invocations sharing one report name, so the probe below
  launches two real processes against one `--work` base and checks they cannot collide;
- the **false reassurance** is a sweep whose runs all failed reporting "0 unstable, exit 0", so
  that path is pinned to exit 2.

Every fixture here is a generated file in `tmp_path` with no database, so these tests are
host-independent and run in seconds — no `TEST_DATABASE_URL`, no template, no network.
"""

from __future__ import annotations

import signal
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy.engine import make_url

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import flake_hunt  # noqa: E402  # pyrefly: ignore[missing-import] - SCRIPTS on the path
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

COUNTER = """\
import pathlib

MARKER = pathlib.Path(__file__).with_suffix(".count")


def test_alternates():
    \"\"\"Certain variance: passes, fails, passes. Not a coin, so this file never flakes.\"\"\"
    seen = int(MARKER.read_text()) if MARKER.is_file() else 0
    MARKER.write_text(str(seen + 1))
    assert seen % 2 == 0
"""

SAME_NAMES = """\
class TestA:
    def test_same(self):
        assert True


class TestB:
    def test_same(self):
        assert False, "only this node is red, and it is red every run"
"""

PASSING = "def test_ok():\n    assert 1\n"

FAILING = "def test_red():\n    assert False\n"


def write(directory: Path, name: str, body: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_text(body, encoding="utf-8")
    return path


def hunt(tmp_path: Path, files: list[Path], runs: int) -> int:
    """Run the CLI as a user does, on generated fixtures, with no database."""
    argv = [str(f) for f in files]
    return flake_hunt.main(
        ["--files", *argv, "--runs", str(runs), "--work", str(tmp_path / "work")]
    )


def test_selftest_proves_the_instrument(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """`--selftest` earns its place only by failing when the instrument breaks, so it runs the
    real pipeline: the coin must be flagged, the deterministic file must not be."""
    assert flake_hunt.main(["--selftest", "--work", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "selftest ok" in out
    assert "coin flagged" in out


def test_a_deterministic_file_is_reported_stable(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A passing test is not evidence of a defect, and the tool must not invent one."""
    assert hunt(tmp_path, [write(tmp_path / "f", "test_ok.py", PASSING)], 2) == 0
    out = capsys.readouterr().out
    assert "unstable nodes: 0" in out
    assert "2/2" in out


def test_an_unstable_file_is_detected(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The outcome alternates across processes, so the tool must exit non-zero, name the node,
    show its pass count and say which two runs diverged."""
    assert hunt(tmp_path, [write(tmp_path / "f", "test_flip.py", COUNTER)], 2) == 1
    out = capsys.readouterr().out
    assert "unstable nodes: 1" in out
    assert "test_flip.py::test_alternates" in out
    assert "passed 1/2" in out
    assert "run 2 failed after run 1 passed" in out


def test_same_named_tests_in_two_classes_are_two_nodes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """pytest's junit `name` is `test_same` for both; keying on it folds two nodes into one and
    reports a stable pair, or a phantom flake, depending on XML order."""
    assert hunt(tmp_path, [write(tmp_path / "f", "test_two.py", SAME_NAMES)], 2) == 0
    out = capsys.readouterr().out
    assert "unstable nodes: 0" in out
    # The red node is named with its own count; the green one is not confused with it.
    assert "test_two.py::TestB::test_same  0/2" in out
    assert "TestA::test_same" not in out


def test_an_all_red_file_is_not_a_stable_sweep(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`0 unstable, exit 0` on a sweep where nothing ever passed — a stale template, a broken
    server — is the instrument lying about the thing it was asked to measure."""
    assert hunt(tmp_path, [write(tmp_path / "f", "test_red.py", FAILING)], 2) == 2
    assert "every run failed" in capsys.readouterr().out


def test_a_sweep_that_ran_nothing_is_not_a_stable_sweep(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Found by running it for real: pytest with a fatal config error still writes a junit report,
    with zero cases in it. Every node is then `missing`, `{missing}` is not variance, and the
    sweep reported `0 unstable, exit 0` for a run in which no test executed."""
    skipping = 'import pytest\n\n\ndef test_env():\n    pytest.skip("no database")\n'
    assert hunt(tmp_path, [write(tmp_path / "f", "test_skip.py", skipping)], 2) == 2
    out = capsys.readouterr().out
    assert "nothing measured" in out
    assert "unstable nodes" not in out


def test_two_concurrent_invocations_write_distinct_reports(tmp_path: Path) -> None:
    """The bug that cost a batch: two runners sharing one work dir and one report name, so the
    second overwrites the first and a batch is lost without a word."""
    fixture = write(tmp_path / "f", "test_ok.py", PASSING)
    command = [
        sys.executable,
        str(SCRIPTS / "flake_hunt.py"),
        "--files",
        str(fixture),
        "--runs",
        "1",
        "--work",
        str(tmp_path / "shared"),
    ]
    running = [
        subprocess.Popen(  # noqa: S603 - fixed argv of our own script, no shell
            command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
        )
        for _ in range(2)
    ]
    output = [proc.communicate()[0] for proc in running]
    assert [proc.returncode for proc in running] == [0, 0], output

    crews = [
        line.split("work ", 1)[1].strip()
        for out in output
        for line in out.splitlines()
        if line.startswith("work ")
    ]
    assert len(crews) == 2, output
    assert crews[0] != crews[1], f"both invocations used one work dir: {crews}"
    reports = [sorted(Path(crew).glob("*.xml")) for crew in crews]
    assert [len(found) for found in reports] == [1, 1], f"one report each expected: {reports}"
    assert reports[0][0].name != reports[1][0].name


def test_a_failed_run_still_drops_its_database(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A scratch database that outlives a crash makes the next sweep collide with it.

    The drop is in `finally`; this proves it is called when the child blows up and when the child
    writes no report at all.
    """
    created: list[str] = []
    dropped: list[str] = []
    server = make_url("postgresql://u:pw@localhost:5432/dailytea_test")
    monkeypatch.setattr(
        flake_hunt, "create_scratch", lambda srv, name, template: created.append(name)
    )
    monkeypatch.setattr(flake_hunt, "drop_scratch", lambda srv, name: dropped.append(name))

    def stalled(*_args: object, **_kwargs: object) -> proc.Ran:
        # A child we killed comes back as the sentinel, never as an exception: `proc.run` swallows
        # TimeoutExpired by contract, and this test used to assert the old raising shape.
        return proc.Ran(proc.TIMEOUT, "", "", ("pytest",))

    monkeypatch.setattr(flake_hunt, "run_pytest", stalled)
    nodes = ["x.py::test_one"]
    run = flake_hunt.run_once(
        nodes, iteration=0, index=0, work=tmp_path, server=server, template="tea_tpl"
    )
    assert run.states[nodes[0]][0] == "timeout", "a killed child is named, not an exception"
    assert created == dropped, "the run created a database it did not drop"

    vanished = proc.Ran(1, "", "", ("pytest",))
    monkeypatch.setattr(flake_hunt, "run_pytest", lambda *a, **k: vanished)
    run = flake_hunt.run_once(
        nodes, iteration=1, index=0, work=tmp_path, server=server, template=None
    )
    assert run.states[nodes[0]][0] == "no-report", "a silent child must be visible"
    assert len(dropped) == 2, "a run with no report still had a database"


def test_every_child_is_bounded_by_the_sweep_budget(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`--cap-seconds` is otherwise only checked *between* iterations, so one child that never
    returns hangs the sweep with nothing to show for it."""
    seen: list[float] = []

    def record(_argv: list[str], **kwargs: object) -> proc.Ran:
        seen.append(kwargs["timeout"])  # type: ignore[arg-type]
        return proc.Ran(0, "", "", ())

    monkeypatch.setattr(flake_hunt.proc, "run", record)
    flake_hunt.run_pytest(["x.py::test_one"], {}, tmp_path / "r.xml", 17.0)
    assert seen == [17.0]


def test_all_skipped_or_missing_is_not_an_unstable_node() -> None:
    """A node that never ran, or skipped everywhere, is missing evidence — not variance."""
    assert flake_hunt.is_unstable([(0, "skipped"), (1, "skipped")]) is False
    assert flake_hunt.is_unstable([(0, "skipped"), (1, "missing")]) is False
    assert flake_hunt.is_unstable([(0, "passed"), (1, "failed")]) is True
    assert flake_hunt.is_unstable([(0, "passed"), (1, "passed")]) is False


def test_a_terminated_sweep_can_still_drop_its_databases() -> None:
    """SIGTERM is how memguard and a CI timeout end a run, and it left a clone behind every time
    until this existed: the handler raises so the `finally` that drops it runs."""
    with pytest.raises(SystemExit):
        flake_hunt._stop_on_term(signal.SIGTERM, None)
    flake_hunt.hook_termination()
    assert signal.getsignal(signal.SIGTERM) is flake_hunt._stop_on_term


def test_the_child_gets_a_fresh_hash_seed() -> None:
    """The ancestor's docstring promised a fresh hash seed and never set one; without it a
    hash-ordered flake survives every run of the sweep."""
    env = flake_hunt.child_env("/nowhere", seed=7)
    assert env["PYTHONHASHSEED"] == "7"
    assert env["TEST_DATABASE_URL"] == "/nowhere"
