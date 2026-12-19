"""The landing obligation ledger bites: green is impossible with a required UNKNOWN, orphans red.

Red-first on the same input each green uses: a ledger row whose invoker names no landing path is
UNKNOWN and blocking; a skipped required corpus obligation makes the receipt not green; a fake
orphan gate in the catalogue or in the CI workflows is named by the meta-gate; a receipt with no
obligations block or a blocking UNKNOWN is refused by `suite_green` and by `land_check`.
"""

from __future__ import annotations

import dataclasses
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
ROOT = SCRIPTS.parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import land_check  # noqa: E402  # pyrefly: ignore[missing-import]
import land_obligations as lo  # noqa: E402  # pyrefly: ignore[missing-import]
import land_rows  # noqa: E402  # pyrefly: ignore[missing-import]
import tip_audit  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.bin.tdt_test_visibility import lake  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]


def _ledger() -> lo.Ledger:
    ledger = lo.load(ROOT)
    assert ledger is not None, "the tracked landing obligation ledger must exist"
    return ledger


def _with_row(ledger: lo.Ledger, row_id: str, **changes: str) -> lo.Ledger:
    rows = tuple(
        dataclasses.replace(row, **changes) if row.id == row_id else row
        for row in ledger.obligations
    )
    return dataclasses.replace(ledger, obligations=rows)


def _land_check_exits(**overrides: int) -> dict[str, int]:
    exits = {f"land-check:{stage}": 0 for stage in land_check.CHECK_STAGES}
    for stage, code in overrides.items():
        exits[f"land-check:{stage}"] = code
    return exits


def _precheck_exits() -> dict[str, int]:
    return {
        "land-precheck:merge-audit": 0,
        "land-precheck:static": 0,
        "land-precheck:doc-freshness": 0,
    }


def _realistic_block(*, corpus: bool) -> dict[str, object]:
    statuses = lo.evaluate(
        _ledger(), {"lander:land-suite": 0, **_precheck_exits()}, corpus_on_tree=corpus
    )
    return lo.receipt_block(statuses)


def _receipt_tree(tmp_path: Path, *, corpus: bool) -> Path:
    root = tmp_path / "receipt-tree"
    root.mkdir()
    (root / "a.py").write_text("VALUE = 1\n", encoding="utf-8")
    (root / "evidence").mkdir()
    if corpus:
        (root / "harness-local" / "corpus").mkdir(parents=True)
        (root / "harness-local" / "corpus" / "day.json").write_text("{}\n", encoding="utf-8")
    for args in (("init", "-q"), ("add", "-A"), ("commit", "-qm", "base")):
        _git(root, *args)
    precheck = lo.receipt_block(lo.evaluate(_ledger(), _precheck_exits(), corpus_on_tree=corpus))
    land_rows.write_precheck(root, precheck)
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "precheck evidence")
    return root


def _git(root: Path, *args: str) -> None:
    land_check.git(root, "-c", "user.email=t@example.com", "-c", "user.name=t", *args)


def _lake_repo(tmp_path: Path, *, corpus: bool) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    (root / "a.py").write_text("VALUE = 1\n", encoding="utf-8")
    (root / "evidence").mkdir()
    if corpus:
        (root / "harness-local" / "corpus").mkdir(parents=True)
        (root / "harness-local" / "corpus" / "day.json").write_text("{}\n", encoding="utf-8")
    for args in (("init", "-q"), ("add", "-A"), ("commit", "-qm", "base")):
        _git(root, *args)
    return root


def _truth_run(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    root: Path,
    rows: list[tuple[str, str | None, str, str]],
    *,
    passed: int,
    skipped: int,
    xfail: int,
    run_id: str = "run-1",
) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "vis" / "runs"))
    monkeypatch.delenv(land_check.WORKERS_ENV, raising=False)
    writer = lake.connect()
    writer.execute(
        "INSERT INTO runs (run_id, stage, exit_code, verdict, passed, failed, skipped, xfail)"
        " VALUES (?, 'land-suite', 0, 'green', ?, 0, ?, ?)",
        [run_id, passed, skipped, xfail],
    )
    writer.execute(
        "INSERT INTO git_snapshots (run_id, sha, dirty) VALUES (?, ?, false)",
        [run_id, land_check.head_sha(root)],
    )
    for index, (file_name, reason, reason_code, outcome) in enumerate(rows):
        writer.execute(
            "INSERT INTO test_results (run_id, nodeid, file, outcome, reason_code, skip_reason)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            [run_id, f"{file_name}::test_{index}", file_name, outcome, reason_code, reason],
        )
    writer.close()


def _fake_observed(run_id: str = "run-1"):
    def fake(argv, *, cwd=None, env=None, timeout=None):
        argv = tuple(str(a) for a in argv)
        if argv[0] == "git":
            return proc.run(argv, cwd=cwd, timeout=timeout)
        assert env is not None
        Path(env[land_check.RUN_ID_OUT_ENV]).write_text(
            json.dumps({"schema": 1, "run": run_id}), encoding="utf-8"
        )
        return Ran(0, "2 passed\n", "", argv)

    return fake


def test_the_tracked_ledger_loads_with_landing_truths_and_no_meta_gate_problem() -> None:
    ledger = _ledger()
    ids = {row.id for row in ledger.obligations}
    for expected in (
        "static-delta",
        "sizes-changed",
        "tip-audit",
        "merge-audit",
        "doc-freshness",
        "suite-whole-python",
        "corpus-gated-quality",
        "comment-pins-whole-tree",
        "ci-land-check",
    ):
        assert expected in ids, f"seed row {expected} is missing from {lo.LEDGER}"
    assert "land-suite" in ledger.lander_steps
    assert ledger.hermeticity, "the ledger must name its ambient inputs"
    assert lo.meta_gate_problems(ledger) == []


def test_meta_gate_reds_a_fake_orphan_catalogue_gate() -> None:
    ledger = _ledger()
    fake = SimpleNamespace(
        id="fake-orphan",
        when="at land time in verify.yml",
        reproduce="make fake-orphan-gate",
    )
    import explain_gates  # pyrefly: ignore[missing-import] - a sibling script

    problems = lo.meta_gate_problems(ledger, catalogue=(*explain_gates.GATES, fake))
    assert any("orphan gate 'fake-orphan'" in one for one in problems), problems


def test_meta_gate_reds_a_fake_workflow_gate_script_and_accepts_a_covered_one() -> None:
    ledger = _ledger()
    fake = {"scripts/fake_orphan_gate.py": ("verify:backend",)}
    problems = lo.meta_gate_problems(ledger, workflow_scripts=fake)
    assert any("orphan gate script 'scripts/fake_orphan_gate.py'" in one for one in problems), (
        problems
    )
    covered = {"scripts/tip_audit.py": ("verify:backend",)}
    assert not any(
        "tip_audit" in one for one in lo.meta_gate_problems(ledger, workflow_scripts=covered)
    )


def test_meta_gate_reds_an_obligation_whose_invoker_names_no_landing_path() -> None:
    ledger = _with_row(_ledger(), "wall-signal", invoker="land-check:ghost")
    problems = lo.meta_gate_problems(ledger)
    assert any("'wall-signal'" in one and "names no landing path" in one for one in problems), (
        problems
    )
    statuses = {one.id: one for one in lo.evaluate(ledger, _land_check_exits())}
    assert statuses["wall-signal"].state == lo.UNKNOWN
    assert statuses["wall-signal"].blocking is True
    assert "orphan obligation" in statuses["wall-signal"].why


def test_meta_gate_reds_a_gate_command_that_does_not_resolve_on_the_tree() -> None:
    ledger = _with_row(_ledger(), "wall-signal", gate="make no-such-target-ever")
    problems = lo.meta_gate_problems(ledger)
    assert any("'wall-signal'" in one and "no-such-target-ever" in one for one in problems), (
        problems
    )


def test_meta_gate_reds_a_row_with_no_receipt_field_reason_or_owner() -> None:
    ledger = _with_row(_ledger(), "wall-signal", receipt_field="", owner="")
    problems = lo.meta_gate_problems(ledger)
    assert any("wall-signal" in one and "owner" in one for one in problems), problems
    assert any("wall-signal" in one and "receipt_field" in one for one in problems), problems


def test_land_check_report_is_passed_failed_unknown_by_invoker(
    capsys: pytest.CaptureFixture[str],
) -> None:
    ledger = _ledger()
    clean = lo.evaluate(ledger, _land_check_exits())
    by_id = {one.id: one for one in clean}
    assert by_id["wall-signal"].state == lo.PASSED
    assert by_id["ci-land-check"].state == lo.UNKNOWN
    assert (
        by_id["ci-land-check"].why == "not measured here — must be run on <tree> by verify:backend"
    )
    assert by_id["ci-land-check"].blocking is False, (
        "another landing path owns it: deferred, not green"
    )
    green = lo.receipt_block(clean)
    assert green["local_green"] is True and green["summary"]["blocking"] == 0
    assert "suite-whole-python" in lo.receipt_refusal({"obligations": green})

    red = lo.evaluate(ledger, _land_check_exits(sizes=1))
    red_by_id = {one.id: one for one in red}
    assert red_by_id["sizes-changed"].state == lo.FAILED
    assert red_by_id["sizes-changed"].blocking is True
    assert lo.receipt_block(red)["local_green"] is False

    blocking = lo.report(_land_check_exits(sizes=1), ROOT)
    out = capsys.readouterr().out
    assert blocking == 1
    assert "land-check: obligation sizes-changed · FAILED · land-check:sizes exited 1" in out
    assert "land-check: obligation wall-signal · PASSED" in out
    assert "land-check: obligations red — blocking: sizes-changed (FAILED:" in out


def test_a_report_with_no_ledger_is_red_not_silently_green(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    empty = tmp_path / "no-ledger"
    empty.mkdir()
    monkeypatch.setattr(lo, "ROOT", empty)
    assert lo.report(_land_check_exits(), empty) == 1
    assert "no obligation ledger" in capsys.readouterr().out


def test_corpus_absent_is_unknown_not_measured_here_and_green_still_allowed(
    tmp_path: Path,
) -> None:
    ledger = _ledger()
    root = _receipt_tree(tmp_path, corpus=False)
    statuses = {
        one.id: one
        for one in lo.evaluate(
            ledger,
            {"lander:land-suite": 0, **_precheck_exits()},
            corpus_on_tree=False,
            corpus_skipped=279,
        )
    }
    corpus = statuses["corpus-gated-quality"]
    assert corpus.state == lo.UNKNOWN
    assert corpus.blocking is False
    assert "not measured here — must be run on <tree>" in corpus.why
    assert "279 corpus-gated test(s) skipped here" in corpus.why
    assert statuses["suite-whole-python"].state == lo.PASSED
    block = lo.receipt_block(list(statuses.values()))
    assert block["local_green"] is True
    assert lo.receipt_refusal({"obligations": block}, root) == ""


def test_a_skipped_required_corpus_obligation_makes_the_receipt_not_green() -> None:
    ledger = _ledger()
    block = lo.receipt_block(
        lo.evaluate(ledger, {"lander:land-suite": 0}, corpus_on_tree=True, corpus_skipped=3)
    )
    assert block["local_green"] is False
    corpus = block["statuses"]["corpus-gated-quality"]
    assert corpus["state"] == lo.UNKNOWN and corpus["blocking"] is True
    assert "3 corpus-gated test(s) skipped" in corpus["why"]
    refusal = lo.receipt_refusal({"obligations": block})
    assert "corpus-gated-quality" in refusal
    assert "UNKNOWN or FAILED" in refusal


def test_suite_report_records_a_corpus_skip_as_blocking_and_hermeticity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(lo, "corpus_present", lambda ledger, root: True)
    monkeypatch.setattr(
        land_rows,
        "skipped_rows",
        lambda run_id: [
            {
                "outcome": "skipped",
                "reason_code": "skip",
                "skip_reason": "the private corpus is absent",
            }
        ],
    )
    precheck = lo.receipt_block(lo.evaluate(_ledger(), _precheck_exits(), corpus_on_tree=True))
    monkeypatch.setattr(
        land_rows, "read_precheck", lambda root: (precheck["statuses"], "")
    )
    report = lo.suite_report(ROOT, "run-1", "auto", environ={"HOME": "/home/t"})
    assert report["obligations"]["local_green"] is False
    assert report["obligations"]["statuses"]["corpus-gated-quality"]["blocking"] is True
    assert "corpus-gated-quality" in lo.receipt_refusal(report)
    hermeticity = report["hermeticity"]
    assert hermeticity["declared"] == list(_ledger().hermeticity)
    assert "env:HOME" in hermeticity["present"]
    assert "env:TEST_DATABASE_URL" in hermeticity["missing"]
    assert "workers" in hermeticity["present"]


def test_suite_report_without_a_corpus_records_not_measured_here_and_missing_input(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(lo, "corpus_present", lambda ledger, root: False)
    monkeypatch.setattr(
        land_rows,
        "skipped_rows",
        lambda run_id: [
            {"outcome": "skipped", "reason_code": "skip", "skip_reason": "private corpus is absent"}
        ]
        * 279,
    )
    precheck = lo.receipt_block(lo.evaluate(_ledger(), _precheck_exits(), corpus_on_tree=False))
    monkeypatch.setattr(
        land_rows, "read_precheck", lambda root: (precheck["statuses"], "")
    )
    report = lo.suite_report(ROOT, "run-1", "auto", environ={"TEST_DATABASE_URL": "postgres://s"})
    assert report["obligations"]["local_green"] is True
    corpus = report["obligations"]["statuses"]["corpus-gated-quality"]
    assert corpus["state"] == lo.UNKNOWN and corpus["blocking"] is False
    assert "not measured here — must be run on <tree>" in corpus["why"]
    assert "279 corpus-gated test(s) skipped here" in corpus["why"]
    assert "corpus" in report["hermeticity"]["missing"]
    assert "postgres://s" not in json.dumps(report), "a secret value must never be recorded"


def test_hermeticity_names_present_and_missing_and_never_records_an_env_value() -> None:
    ledger = _ledger()
    record = lo.hermeticity(
        ledger,
        ROOT,
        environ={"HOME": "/home/t", "TEST_DATABASE_URL": "postgres://secret"},
        workers="auto",
    )
    assert record["declared"] == [
        "git-ref",
        "env:TEST_DATABASE_URL",
        "env:HOME",
        "corpus",
        "workers",
    ]
    assert "env:TEST_DATABASE_URL" in record["present"]
    assert "git-ref" in record["present"]
    assert record["values"]["env:TEST_DATABASE_URL"] == "set"
    assert "secret" not in json.dumps(record)
    missing = lo.hermeticity(ledger, ROOT, environ={}, workers="")
    assert "env:HOME" in missing["missing"] and "workers" in missing["missing"]


def test_a_ledger_hermeticity_input_must_be_a_known_probe(tmp_path: Path) -> None:
    ledger = dataclasses.replace(_ledger(), hermeticity=("git-ref", "mystery-input"))
    problems = lo.meta_gate_problems(ledger)
    assert any("mystery-input" in one and "known probe" in one for one in problems), problems


def _blocked_block() -> dict[str, object]:
    return lo.receipt_block(
        lo.evaluate(_ledger(), {"lander:land-suite": 0}, corpus_on_tree=True, corpus_skipped=3)
    )


def test_receipt_refusal_refuses_a_receipt_with_no_obligations_block_or_blocking_unknown() -> None:
    assert "no obligations block" in lo.receipt_refusal({"digest": "x", "passed": 2})
    said = lo.receipt_refusal({"obligations": _blocked_block()})
    assert "corpus-gated-quality" in said and "UNKNOWN or FAILED" in said
    assert lo.receipt_refusal({"obligations": {"local_green": False, "summary": {"blocking": 1}}})


def test_suite_green_reds_a_receipt_whose_obligations_are_blocking(
    tmp_path: Path,
) -> None:
    root = _receipt_tree(tmp_path, corpus=True)
    receipt = {
        "digest": land_check.tree_digest(root),
        "sha": land_check.head_sha(root),
        "scope": list(land_check.SUITE_PATHS),
        "passed": 2,
        "failed": 0,
        "obligations": _blocked_block(),
    }
    path = root / land_check.RECEIPT
    path.write_text(json.dumps(receipt), encoding="utf-8")
    land_check.git(root, "-c", "user.email=t@example.com", "-c", "user.name=t", "add", "-A")
    land_check.git(
        root, "-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-qm", "r"
    )
    audit = tip_audit.Audit()
    land_check.suite_green(audit, root)
    assert [one.state for one in audit.findings] == [tip_audit.RED], audit.findings
    assert "corpus-gated-quality" in audit.findings[0].why
    assert "UNKNOWN or FAILED" in audit.findings[0].why


def test_run_suite_refuses_to_write_a_receipt_when_an_obligation_blocks(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = _receipt_tree(tmp_path, corpus=True)
    blocked = {
        "obligations": _blocked_block(),
        "hermeticity": {"declared": [], "present": [], "missing": [], "values": {}},
    }
    monkeypatch.setattr(
        land_check,
        "run_row",
        lambda run_id: {
            "stage": "land-suite",
            "exit_code": 0,
            "verdict": "green",
            "passed": 3,
            "failed": 0,
            "skipped": 0,
            "xfail": 0,
            "sha": land_check.head_sha(root),
            "dirty": False,
        },
    )
    monkeypatch.setattr(land_check, "skip_refusal", lambda run_id: "")
    monkeypatch.setattr(lo, "suite_report", lambda root, run_id, workers: blocked)

    def fake(argv, *, cwd=None, env=None, timeout=None):
        from harness.core.ran import Ran  # pyrefly: ignore[missing-import]

        if str(argv[0]) == "git":
            sha = land_check.head_sha(root) if "rev-parse" in argv else ""
            return Ran(0, f"{sha}\n" if sha else "", "", tuple(str(one) for one in argv))
        out = (env or {}).get(land_check.RUN_ID_OUT_ENV)
        if out:
            Path(out).write_text(json.dumps({"run": "run-1"}), encoding="utf-8")
        return Ran(0, "3 passed", "", tuple(str(one) for one in argv))

    assert land_check.run_suite(root=root, run=fake, python="py") == land_check.NOT_MEASURED
    out = capsys.readouterr().out
    assert "NOT MEASURED" in out and "corpus-gated-quality" in out
    assert not (root / land_check.RECEIPT).exists(), "a blocking obligation writes no receipt"


def test_an_owned_invoker_nonzero_exit_is_failed_and_blocking_for_every_required_when() -> None:
    ledger = _ledger()
    for on_tree in (True, False):
        by_id = {
            one.id: one
            for one in lo.evaluate(
                ledger, {"lander:land-suite": 1}, corpus_on_tree=on_tree, corpus_skipped=0
            )
        }
        corpus = by_id["corpus-gated-quality"]
        assert corpus.state == lo.FAILED, (on_tree, corpus)
        assert corpus.blocking is True
        assert "lander:land-suite exited 1" in corpus.why
        block = lo.receipt_block(list(by_id.values()))
        assert block["local_green"] is False, on_tree
        refusal = lo.receipt_refusal({"obligations": block})
        assert "FAILED" in refusal and "blocking obligation UNKNOWN or FAILED" in refusal


def test_receipt_refusal_refuses_statusless_tampered_and_null_status_entries(
    tmp_path: Path,
) -> None:
    root = _receipt_tree(tmp_path, corpus=False)
    good = _realistic_block(corpus=False)
    assert lo.receipt_refusal({"obligations": good}, root) == ""
    statusless = {"green": True, "summary": {"blocking": 0}}
    assert "no status" in lo.receipt_refusal({"obligations": statusless}, root)
    tampered = json.loads(json.dumps(good))
    tampered["statuses"]["wall-signal"] = {
        "state": lo.FAILED,
        "why": "tampered",
        "blocking": False,
        "receipt_field": "obligations.statuses.wall-signal",
    }
    assert "wall-signal" in lo.receipt_refusal({"obligations": tampered}, root)
    nulled = json.loads(json.dumps(good))
    nulled["statuses"]["wall-signal"] = None
    assert "wall-signal" in lo.receipt_refusal({"obligations": nulled}, root)
    dropped = json.loads(json.dumps(good))
    del dropped["statuses"]["wall-signal"]
    assert "wall-signal" in lo.receipt_refusal({"obligations": dropped}, root)


def test_receipt_refusal_refuses_unknown_blocking_false_for_required_rows(
    tmp_path: Path,
) -> None:
    root = _receipt_tree(tmp_path, corpus=True)
    good = _realistic_block(corpus=True)
    assert good["statuses"]["ci-land-check"]["state"] == lo.UNKNOWN
    assert good["statuses"]["ci-land-check"]["blocking"] is False
    assert lo.receipt_refusal({"obligations": good}, root) == ""
    for row_id in ("suite-whole-python", "skip-guard-suite", "corpus-gated-quality"):
        tampered = json.loads(json.dumps(good))
        tampered["statuses"][row_id] = {
            "state": lo.UNKNOWN,
            "why": "tampered",
            "blocking": False,
            "receipt_field": f"obligations.statuses.{row_id}",
        }
        said = lo.receipt_refusal({"obligations": tampered}, root)
        assert row_id in said and "lander:land-suite" in said, said
        assert "UNKNOWN or FAILED" in said
    for row_id in ("merge-audit", "static-changed", "doc-freshness"):
        tampered = json.loads(json.dumps(good))
        tampered["statuses"][row_id] = {
            "state": lo.UNKNOWN,
            "why": "tampered",
            "blocking": False,
            "receipt_field": f"obligations.statuses.{row_id}",
        }
        said = lo.receipt_refusal({"obligations": tampered}, root)
        assert row_id in said and "land-precheck:" in said, said


def test_receipt_refusal_refuses_a_zero_passed_receipt_and_summary_flags(tmp_path: Path) -> None:
    root = _receipt_tree(tmp_path, corpus=True)
    zero = lo.receipt_block(lo.evaluate(_ledger(), {}))
    assert zero["summary"] == {
        "passed": 0,
        "failed": 0,
        "unknown": 23,
        "blocking": 0,
        "deferred": 23,
    }
    said = lo.receipt_refusal({"obligations": zero}, root)
    assert "suite-whole-python" in said and "UNKNOWN or FAILED" in said
    statusless = {"local_green": True, "summary": {"blocking": 0}, "statuses": zero["statuses"]}
    assert lo.receipt_refusal({"obligations": statusless}, root)


def test_receipt_refusal_refuses_missing_stale_or_hand_written_precheck_evidence(
    tmp_path: Path,
) -> None:
    root = _receipt_tree(tmp_path, corpus=False)
    good = _realistic_block(corpus=False)
    assert lo.receipt_refusal({"obligations": good}, root) == ""
    path = root / land_rows.EVIDENCE
    saved = path.read_text(encoding="utf-8")
    path.unlink()
    said = lo.receipt_refusal({"obligations": good}, root)
    assert "land-precheck:" in said and "missing" in said and "merge-audit" in said, said
    path.write_text(saved, encoding="utf-8")
    (root / "a.py").write_text("VALUE = 2\n", encoding="utf-8")
    _git(root, "add", "a.py")
    _git(root, "commit", "-qm", "move tree")
    said = lo.receipt_refusal({"obligations": good}, root)
    assert "land-precheck:" in said and "stale" in said, said
    record = json.loads(saved)
    record["writer"] = "manual edit"
    path.write_text(json.dumps(record), encoding="utf-8")
    said = lo.receipt_refusal({"obligations": good}, root)
    assert "land-precheck:" in said and "not written by" in said, said


def test_run_precheck_writes_evidence_and_suite_report_consumes_it(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    import land_precheck  # pyrefly: ignore[missing-import] - a sibling script
    from harness.core.ran import Ran  # pyrefly: ignore[missing-import]

    root = _lake_repo(tmp_path, corpus=True)
    names = (
        "merge-audit",
        "static",
        "doc-freshness",
        "static-delta",
        "sizes",
        "owning-tests",
        "derived-pins",
    )
    monkeypatch.setattr(
        land_precheck,
        "stages",
        lambda base, root, run: [(name, lambda n=name: (0, f"{n} green")) for name in names],
    )
    code = land_precheck.run_precheck(
        "0" * 40, root=root, run=lambda *a, **k: Ran(0, "", "", tuple(str(x) for x in a))
    )
    capsys.readouterr()
    assert code == 0
    path = root / land_rows.EVIDENCE
    assert path.is_file()
    record = json.loads(path.read_text(encoding="utf-8"))
    assert record["writer"] == land_rows.EVIDENCE_WRITER
    assert record["digest"] == land_check.tree_digest(root)
    statuses = record["obligations"]["statuses"]
    for row_id in ("merge-audit", "static-changed", "doc-freshness"):
        assert statuses[row_id]["state"] == lo.PASSED, statuses[row_id]
    monkeypatch.setattr(land_rows, "skipped_rows", lambda run_id: [])
    report = lo.suite_report(root, "run-1", "auto")
    assert report["obligations"]["statuses"]["merge-audit"]["state"] == lo.PASSED
    assert report["obligations"]["statuses"]["static-changed"]["state"] == lo.PASSED
    assert report["obligations"]["statuses"]["doc-freshness"]["state"] == lo.PASSED
    assert report["obligations"]["local_green"] is True
    assert lo.receipt_refusal(report, root) == ""


def test_a_deferred_required_unknown_is_named_deferred_and_never_counted_passed(
    capsys: pytest.CaptureFixture[str],
) -> None:
    block = lo.receipt_block(lo.evaluate(_ledger(), _land_check_exits()))
    assert block["local_green"] is True
    assert "green" not in block
    assert "ci-land-check" in block["deferred"]
    assert block["statuses"]["ci-land-check"]["state"] == lo.UNKNOWN
    assert block["summary"]["passed"] == 7
    assert lo.report(_land_check_exits(), ROOT) == 0
    out = capsys.readouterr().out
    assert "land-check: obligation ci-land-check · UNKNOWN" in out
    assert "deferred:" in out and "ci-land-check" in out.split("deferred:", 1)[1]
    assert "7 PASSED" in out and "land-check: obligations red" not in out


def test_skipped_reasons_reads_real_lake_rows_and_excludes_xfail(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "vis" / "runs"))
    writer = lake.connect()
    writer.execute(
        "INSERT INTO runs (run_id, stage, exit_code, verdict, passed, failed, skipped, xfail)"
        " VALUES ('run-skip', 'land-suite', 0, 'green', 40, 0, 2, 1)"
    )
    rows = [
        ("the private corpus is absent", "skip"),
        ("the model runtime is missing", "skip"),
        ("the private corpus is absent", "xfail"),
    ]
    for index, (reason, code) in enumerate(rows):
        writer.execute(
            "INSERT INTO test_results (run_id, nodeid, file, outcome, reason_code, skip_reason)"
            " VALUES ('run-skip', ?, 'backend/tests/test_curated.py', 'skipped', ?, ?)",
            [f"backend/tests/test_curated.py::test_{index}", code, reason],
        )
    writer.close()
    reasons = land_rows.skipped_reasons("run-skip")
    assert reasons == ["the private corpus is absent", "the model runtime is missing"]
    rows = land_rows.skipped_rows("run-skip")
    assert rows == [
        {
            "outcome": "skipped",
            "reason_code": "skip",
            "skip_reason": "the private corpus is absent",
        },
        {"outcome": "skipped", "reason_code": "skip", "skip_reason": "the model runtime is missing"},
    ]
    assert lo.corpus_skips(_ledger(), rows) == 1


def test_unreadable_or_mismatched_skip_rows_fail_closed_as_blocking_unknown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "tree"
    (root / "harness-local" / "corpus").mkdir(parents=True)
    (root / "harness-local" / "corpus" / "day.json").write_text("{}\n", encoding="utf-8")
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "vis" / "runs"))
    assert land_rows.skipped_reasons("no-such-run") is None
    report = lo.suite_report(root, "no-such-run", "auto")
    corpus = report["obligations"]["statuses"]["corpus-gated-quality"]
    assert corpus["state"] == lo.UNKNOWN and corpus["blocking"] is True
    assert report["obligations"]["local_green"] is False
    assert "corpus-gated-quality" in lo.receipt_refusal(report)
    writer = lake.connect()
    writer.execute(
        "INSERT INTO runs (run_id, stage, exit_code, verdict, passed, failed, skipped, xfail)"
        " VALUES ('run-mismatch', 'land-suite', 0, 'green', 3, 0, 3, 0)"
    )
    writer.execute(
        "INSERT INTO test_results (run_id, nodeid, file, outcome, reason_code, skip_reason)"
        " VALUES ('run-mismatch', 't.py::test_0', 't.py', 'skipped', 'skip',"
        " 'the private corpus is absent')"
    )
    writer.close()
    assert land_rows.skipped_reasons("run-mismatch") is None
    mismatch = lo.suite_report(root, "run-mismatch", "auto")
    assert mismatch["obligations"]["statuses"]["corpus-gated-quality"]["blocking"] is True


def test_corpus_skips_routes_through_skip_guard_with_ledger_marker_exclusions() -> None:
    rows = [
        {
            "outcome": "skipped",
            "reason_code": "skip",
            "skip_reason": "the private corpus is absent",
        },
        {
            "outcome": "skipped",
            "reason_code": "skip",
            "skip_reason": "the open corpus is not checked in",
        },
        {
            "outcome": "skipped",
            "reason_code": "xfail",
            "skip_reason": "the private corpus is absent",
        },
        {"outcome": "passed", "reason_code": "ok", "skip_reason": ""},
    ]
    assert lo.corpus_skips(_ledger(), rows) == 1


def test_precheck_partial_red_artifact_refuses_unrun_rows_naming_invoker(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    import land_precheck  # pyrefly: ignore[missing-import] - a sibling script
    from harness.core.ran import Ran  # pyrefly: ignore[missing-import]

    root = _lake_repo(tmp_path, corpus=True)
    codes = {"merge-audit": 0, "static": 1, "doc-freshness": 0}
    monkeypatch.setattr(
        land_precheck,
        "stages",
        lambda base, root, run: [
            (name, lambda n=name: (codes[n], f"{n} detail"))
            for name in ("merge-audit", "static", "doc-freshness")
        ],
    )
    code = land_precheck.run_precheck(
        "0" * 40, root=root, run=lambda *a, **k: Ran(0, "", "", tuple(str(x) for x in a))
    )
    capsys.readouterr()
    assert code == 1
    record = json.loads((root / land_rows.EVIDENCE).read_text(encoding="utf-8"))
    statuses = record["obligations"]["statuses"]
    assert statuses["merge-audit"]["state"] == lo.PASSED
    assert statuses["static-changed"]["state"] == lo.FAILED
    assert "doc-freshness" not in statuses
    monkeypatch.setattr(land_rows, "skipped_rows", lambda run_id: [])
    report = lo.suite_report(root, "run-1", "auto")
    unrun = report["obligations"]["statuses"]["doc-freshness"]
    assert unrun["state"] == lo.UNKNOWN and unrun["blocking"] is True
    assert "land-precheck:doc-freshness" in unrun["why"]
    assert report["obligations"]["local_green"] is False


def test_run_suite_refuses_a_corpus_skip_read_through_the_real_lake(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _lake_repo(tmp_path, corpus=True)
    rows: list[tuple[str, str | None, str, str]] = [
        ("backend/tests/test_curated.py", None, "skip", "passed"),
        ("backend/tests/test_curated.py", "the private corpus is absent", "skip", "skipped"),
        ("backend/tests/test_curated.py", "the private corpus is absent", "xfail", "skipped"),
    ]
    _truth_run(monkeypatch, tmp_path, root, rows, passed=1, skipped=1, xfail=1)
    assert land_check.run_suite(root=root, run=_fake_observed(), python="py") == 2
    out = capsys.readouterr().out
    assert "NOT MEASURED" in out and "corpus-gated-quality" in out
    assert "1 corpus-gated test(s) skipped" in out
    assert not (root / land_check.RECEIPT).exists()


def test_run_suite_writes_the_receipt_when_the_only_corpus_row_is_xfail(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _lake_repo(tmp_path, corpus=True)
    rows: list[tuple[str, str | None, str, str]] = [
        ("backend/tests/test_curated.py", None, "skip", "passed"),
        ("backend/tests/test_curated.py", None, "skip", "passed"),
        ("backend/tests/test_curated.py", "the private corpus is absent", "xfail", "skipped"),
    ]
    precheck = lo.receipt_block(lo.evaluate(_ledger(), _precheck_exits(), corpus_on_tree=True))
    land_rows.write_precheck(root, precheck)
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "precheck evidence")
    _truth_run(monkeypatch, tmp_path, root, rows, passed=2, skipped=0, xfail=1)
    assert land_check.run_suite(root=root, run=_fake_observed(), python="py") == 0
    receipt = json.loads((root / land_check.RECEIPT).read_text(encoding="utf-8"))
    block = receipt["obligations"]
    assert block["local_green"] is True
    assert block["statuses"]["corpus-gated-quality"]["state"] == lo.PASSED
    assert "ci-land-check" in block["deferred"]
    assert block["statuses"]["merge-audit"]["state"] == lo.PASSED
    assert lo.receipt_refusal(receipt, root) == ""
    _git(root, "add", land_check.RECEIPT)
    _git(root, "commit", "-qm", "receipt only")
    audit = tip_audit.Audit()
    land_check.suite_green(audit, root)
    assert [one.state for one in audit.findings] == [tip_audit.OK]
