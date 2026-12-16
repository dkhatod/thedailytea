"""The quarantine ledger's own falsifiers (`scripts/quarantine.py` and the root conftest).

A flaky test gets a deadline, not an exemption (`docs/decisions.md`, 14 December). Each test
below is one way that sentence could stop being true:

- an entry with no reason, no date, or a key nobody reads is **refused**, not honoured;
- a held entry **skips** the test, and the reason names the ledger and the deadline;
- the day after its date it **runs**, and a failure is a failure;
- the writer refuses a nodeid no test matches, no reason, and a duration past its maximum;
- an empty ledger changes nothing at all (the nearest neighbour: same file, before and after).

The pytest side is proved by running a real suite in a subprocess, inside the repository so
the root conftest is loaded -- a probe in `/tmp` never sees it and would prove nothing.
"""

from __future__ import annotations

import datetime as dt
import os
import re
import sys
import uuid
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(REPO))

import quarantine  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

TODAY = dt.date(2026, 12, 14)
NODE = "backend/tests/test_example.py::test_something"


def a_block(**over: str) -> str:
    """One `[[quarantined]]` entry as a person would hand-write it: the format is a contract."""
    fields = {
        "nodeid": NODE,
        "why": "fails about one run in ten when the corpus is warm",
        "expires": "2026-12-20",
        "first_seen": "2026-12-14 baf58ac4",
    }
    fields.update(over)
    return "".join(f'{key} = "{value}"\n' for key, value in fields.items() if value != "")


def a_ledger(*blocks: str) -> str:
    return "".join(f"[[quarantined]]\n{block}\n" for block in blocks)


# --- read: a policy file that cannot be misread -------------------------------


@pytest.mark.parametrize(
    ("over", "names"),
    [
        ({"why": ""}, "why"),
        ({"nodeid": ""}, "nodeid"),
        ({"expires": ""}, "expires"),
        ({"expire": "2026-12-20"}, "expire"),
        ({"expires": "20 December"}, "expires"),
    ],
    ids=["no-reason", "no-nodeid", "no-date", "a-key-nobody-reads", "a-date-that-is-prose"],
)
def test_an_entry_that_cannot_be_honoured_is_refused(over: dict[str, str], names: str) -> None:
    with pytest.raises(quarantine.Refusal, match=names):
        quarantine.parse(a_ledger(a_block(**over)))


def test_an_entry_is_held_through_its_date_and_runs_the_day_after() -> None:
    entry = quarantine.parse(a_ledger(a_block())).entries[0]
    assert entry.held(TODAY)
    assert entry.held(dt.date(2026, 12, 20)), "its expiry date is the last day it may be skipped"
    assert not entry.held(dt.date(2026, 12, 21)), "the day after is not an exemption"


def test_the_count_states_held_and_expired_in_one_line() -> None:
    ledger = quarantine.parse(
        a_ledger(
            a_block(nodeid=f"{NODE}_a"),
            a_block(nodeid=f"{NODE}_b"),
            a_block(nodeid=f"{NODE}_c"),
            a_block(nodeid=f"{NODE}_d", expires="2026-12-01"),
        )
    )
    assert ledger.count(TODAY) == "4 quarantined (1 expired)"


def test_the_skip_reason_names_the_ledger_and_the_deadline() -> None:
    ledger = quarantine.parse(a_ledger(a_block()))
    reason = ledger.reason(ledger.entries[0])
    assert "until 2026-12-20" in reason
    assert "harness/quarantine.toml" in reason
    assert "one run in ten" in reason


# --- write: a command that cannot be abused ----------------------------------


@pytest.mark.parametrize(
    ("argv", "names"),
    [
        (["--why", "a reason", "--days", "7"], "NODEID"),
        (["--nodeid", NODE, "--days", "7"], "WHY"),
        (["--nodeid", NODE, "--why", "  ", "--days", "7"], "WHY"),
        (["--nodeid", NODE, "--why", "a reason"], "DAYS"),
        (["--nodeid", NODE, "--why", "a reason", "--days", "0"], "DAYS"),
        (["--nodeid", NODE, "--why", "a reason", "--days", "400"], str(quarantine.MAX_DAYS)),
        (["--nodeid", NODE, "--why", "a reason", "--days", "x"], "DAYS"),
    ],
    ids=["no-nodeid", "no-why", "blank-why", "no-days", "zero-days", "over-max", "not-a-number"],
)
def test_the_writer_refuses_what_it_cannot_record(
    argv: list[str], names: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ledger = tmp_path / "quarantine.toml"
    code = quarantine.main([*argv, "--ledger", str(ledger)], collects=lambda _: True, today=TODAY)
    captured = capsys.readouterr()
    said = captured.out + captured.err
    assert code == quarantine.EXIT_REFUSED
    assert names in said
    assert not ledger.exists(), "a refused entry must write nothing"


def test_the_writer_refuses_a_nodeid_no_test_matches(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ledger = tmp_path / "quarantine.toml"
    argv = ["--nodeid", NODE, "--why", "a reason", "--days", "7", "--ledger", str(ledger)]
    code = quarantine.main(argv, collects=lambda _: False, today=TODAY)
    assert code == quarantine.EXIT_REFUSED
    assert "no test matches" in capsys.readouterr().out
    assert not ledger.exists()


def test_the_writer_records_the_entry_and_lists_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ledger = tmp_path / "quarantine.toml"
    argv = ["--nodeid", NODE, "--why", "fails 1 in 10", "--days", "7", "--ledger", str(ledger)]
    assert quarantine.main(argv, collects=lambda _: True, today=TODAY) == 0
    written = quarantine.read(ledger)
    assert written.entries[0].expires == TODAY + dt.timedelta(days=7)
    assert quarantine.main(["--list", "--ledger", str(ledger)], today=TODAY) == 0
    listed = capsys.readouterr().out
    assert NODE in listed and "2026-12-21" in listed and "fails 1 in 10" in listed


# --- the pytest side: skipped with a reason, or run for real -----------------


def a_probe(name: str) -> tuple[Path, str]:
    """A one-test suite *inside* the repository, so the root conftest is loaded for it."""
    suite = REPO / ".cache" / "quarantine-suites" / f"{name}-{os.getpid()}"
    suite.mkdir(parents=True, exist_ok=True)
    probe = suite / "test_flaky.py"
    probe.write_text(
        'def test_always_fails():\n    assert False, "red on purpose: this is the flake"\n',
        encoding="utf-8",
    )
    return probe, f"{probe.relative_to(REPO)}::test_always_fails"


def run_pytest(probe: Path, ledger: Path | None, timeout: float = 180) -> proc.Ran:
    """One real pytest run over the probe, with the ledger under test: the repo's one runner."""
    env = {**os.environ, "TDTOBS_FAULTHANDLER_SECONDS": "0"}
    # The next-step hint reads a previous-run record; isolate it per run, or the second identical
    # run would end with "failed the previous run too" and stop being comparable
    # (`harness/tests/test_next_step.py` owns that line).
    env["TDTOBS_NEXT_STEP_LEDGER"] = str(probe.parent / f"next-step-{uuid.uuid4().hex}.txt")
    if ledger is None:
        env.pop("TDTOBS_QUARANTINE", None)
    else:
        env["TDTOBS_QUARANTINE"] = str(ledger)
    return proc.run(
        [sys.executable, "-m", "pytest", str(probe), "-q", "--no-header", "-rs"],
        cwd=REPO,
        env=env,
        timeout=timeout,
    )


def test_a_held_entry_skips_the_test_and_an_expired_one_runs_it(tmp_path: Path) -> None:
    probe, nodeid = a_probe("deadline")
    ledger = tmp_path / "quarantine.toml"
    ledger.write_text(a_ledger(a_block(nodeid=nodeid, expires="2999-01-01")), encoding="utf-8")

    held = run_pytest(probe, ledger)
    assert held.code == 0, held.output
    assert "1 skipped" in held.stdout
    assert "until 2999-01-01" in held.stdout, "the reason names the deadline"
    assert "harness/quarantine.toml" in held.stdout or str(ledger) in held.stdout
    assert "1 held" in held.stdout and "none expired" in held.stdout

    ledger.write_text(a_ledger(a_block(nodeid=nodeid, expires="2020-01-01")), encoding="utf-8")
    expired = run_pytest(probe, ledger)
    assert expired.code == 1, expired.output
    assert "1 failed" in expired.stdout, "an expired entry is not an exemption"
    assert "1 expired" in expired.stdout and "ran for real" in expired.stdout


def test_a_ledger_that_cannot_be_read_refuses_the_run(tmp_path: Path) -> None:
    probe, _ = a_probe("malformed")
    ledger = tmp_path / "quarantine.toml"
    ledger.write_text(a_ledger(a_block(expire="2026-12-20")), encoding="utf-8")
    ran = run_pytest(probe, ledger)
    assert ran.code == 2, ran.output
    assert "expire" in ran.output, "the refusal names the key it cannot honour"


def steady(text: str, probe: Path) -> str:
    """The run's words without its clock: two honest runs differ in `in 0.03s` and nothing else."""
    return re.sub(r"in \d+\.\d+s", "in N s", text.replace(str(probe), "<probe>"))


def test_an_empty_ledger_changes_nothing(tmp_path: Path) -> None:
    """The nearest neighbour: the same file, the same red, no quarantine line at all."""
    probe, _ = a_probe("empty")
    empty = tmp_path / "quarantine.toml"
    empty.write_text("# no entries\n", encoding="utf-8")
    without = run_pytest(probe, None)
    with_empty = run_pytest(probe, empty)
    assert without.code == with_empty.code == 1
    assert steady(without.stdout, probe) == steady(with_empty.stdout, probe)
    assert "quarantine:" not in without.stdout.lower(), "no ledger, so no quarantine line"


# --- the merge verdict: a quarantine nobody sees is an exemption -------------


def test_the_verdict_prints_the_quarantine_count(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import verdict  # pyrefly: ignore[missing-import]  # a sibling script

    ledger = tmp_path / "quarantine.toml"
    ledger.write_text(a_ledger(a_block(), a_block(nodeid=f"{NODE}_b", expires="2026-12-01")))
    monkeypatch.setenv("TDTOBS_QUARANTINE", str(ledger))
    row = verdict.quarantine_row(TODAY)
    assert row is not None
    assert row.one == "2 quarantined (1 expired)"
    assert "make flake-quarantine" in row.command
    assert f"{NODE}_b" in row.note, "the expired one is named: it is the one to fix"


def test_no_quarantine_adds_no_line(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import verdict  # pyrefly: ignore[missing-import]  # a sibling script

    monkeypatch.setenv("TDTOBS_QUARANTINE", str(tmp_path / "missing.toml"))
    assert verdict.quarantine_row(TODAY) is None
