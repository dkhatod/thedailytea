"""`make land-suite` covers every pytest root, not only `scripts/tests`.

Rot #12: the receipt named `suite_green` said "green — 2431 passed" while the run was
`scripts/tests` only, so fresh-clone `backend/tests`/`harness/tests` reds were hidden; a later
narrow receipt omitted `scripts/edition_reel/tests` and `harness/devx/tests`. These tests pin the
facts that make that impossible: the default argv names every pytest root, the receipt records its
scope, and `suite_green` refuses a receipt whose scope is narrower (so an old scripts-only receipt
cannot satisfy tip-audit). The nightly `known_reds` run stays `scripts/tests` only on purpose.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import known_reds  # noqa: E402  # pyrefly: ignore[missing-import]
import land_check  # noqa: E402  # pyrefly: ignore[missing-import]
import land_obligations  # noqa: E402  # pyrefly: ignore[missing-import]
import land_rows  # noqa: E402  # pyrefly: ignore[missing-import]
import tip_audit  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]
from tools.test_visibility import lake  # noqa: E402  # pyrefly: ignore[missing-import]

SUITE = (
    "scripts/tests",
    "backend/tests",
    "harness/tests",
    "tools/test_visibility/tests",
    "scripts/edition_reel/tests",
    "harness/devx/tests",
)


def _git(root: Path, *args: str) -> None:
    ran = proc.run(
        ("git", "-c", "user.email=t@example.com", "-c", "user.name=t", *args),
        cwd=root,
        timeout=60,
    )
    assert ran.code == 0, (args, ran.stderr)


def _repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir(parents=True)
    _git(root, "init", "-q")
    (root / "a.py").write_text("VALUE = 1\n", encoding="utf-8")
    (root / "evidence").mkdir()
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base")
    return root


def _obligations(root: Path, *, corpus: bool = False) -> dict[str, object]:
    ledger = land_obligations.load()
    assert ledger is not None
    precheck = {
        "land-precheck:merge-audit": 0,
        "land-precheck:static": 0,
        "land-precheck:doc-freshness": 0,
    }
    land_rows.write_precheck(
        root,
        land_obligations.receipt_block(
            land_obligations.evaluate(ledger, precheck, corpus_on_tree=corpus)
        ),
    )
    block = land_obligations.receipt_block(
        land_obligations.evaluate(
            ledger, {"lander:land-suite": 0, **precheck}, corpus_on_tree=corpus
        )
    )
    block["precheck_sha256"] = land_rows.precheck_anchor(root)
    return block


def test_digest_excludes_the_corpus_receipt_too(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    before = land_check.tree_digest(root)
    receipt = root / land_check.CORPUS_RECEIPT
    receipt.parent.mkdir(parents=True, exist_ok=True)
    receipt.write_text('{"digest": "x"}\n', encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "corpus receipt only")
    assert land_check.tree_digest(root) == before, "committing the corpus receipt moved the digest"


def test_suite_check_reads_the_corpus_receipt_and_refuses_a_stale_one(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    corpus_receipt = root / land_check.CORPUS_RECEIPT
    corpus_receipt.parent.mkdir(parents=True, exist_ok=True)
    corpus_receipt.write_text(
        json.dumps(
            {
                "sha": "abc123456789",
                "digest": "0" * 64,
                "hermeticity": {
                    "declared": [str(land_check.CORPUS_DIR)],
                    "present": [str(land_check.CORPUS_DIR)],
                    "missing": [],
                    "values": {str(land_check.CORPUS_DIR): "present"},
                },
                "skipped": 0,
            }
        ),
        encoding="utf-8",
    )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "stale corpus receipt")
    receipt = root / land_check.RECEIPT
    receipt.write_text(
        json.dumps(
            {
                "digest": land_check.tree_digest(root),
                "sha": land_check.head_sha(root),
                "scope": list(land_check.SUITE_PATHS),
                "passed": 2,
                "failed": 0,
                "corpus_skipped": 0,
                "obligations": _obligations(root),
            }
        ),
        encoding="utf-8",
    )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "suite receipt")
    stale = tip_audit.Audit()
    land_check.suite_green(stale, root)
    assert [one.state for one in stale.findings] == [tip_audit.RED], stale.findings
    assert land_check.CORPUS_RECEIPT in stale.findings[0].why
    assert "make land-corpus" in stale.findings[0].why
    corpus_receipt.write_text(
        json.dumps(
            {
                "sha": land_check.head_sha(root),
                "digest": land_check.tree_digest(root),
                "hermeticity": {
                    "declared": [str(land_check.CORPUS_DIR)],
                    "present": [str(land_check.CORPUS_DIR)],
                    "missing": [],
                    "values": {str(land_check.CORPUS_DIR): "present"},
                },
                "skipped": 0,
            }
        ),
        encoding="utf-8",
    )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "fresh corpus receipt")
    fresh = tip_audit.Audit()
    land_check.suite_green(fresh, root)
    assert [one.state for one in fresh.findings] == [tip_audit.OK], fresh.findings


def _pytest_roots(root: Path) -> set[str]:
    roots: set[str] = set()
    for current, dirnames, filenames in os.walk(root):
        skip = {".git", ".venv", "node_modules", "__pycache__", ".cache", "harness-local"}
        dirnames[:] = [name for name in dirnames if name not in skip]
        for name in filenames:
            is_test = name.startswith("test_") and name.endswith(".py")
            if not is_test and not name.endswith("_test.py"):
                continue
            parts = Path(current, name).relative_to(root).parts
            if "tests" in parts:
                root_at = parts.index("tests")
                roots.add("/".join(parts[: root_at + 1]))
    return roots


def test_suite_paths_cover_every_pytest_root() -> None:
    repo = Path(__file__).resolve().parents[2]
    roots = _pytest_roots(repo)
    assert roots, "no pytest roots found under the repo"
    assert roots <= set(land_check.SUITE_PATHS), (
        "land_suite_config.SUITE_PATHS omits a pytest root:"
        f" {sorted(roots - set(land_check.SUITE_PATHS))}; found {sorted(roots)}"
    )
    extra = set(land_check.SUITE_PATHS) - roots
    assert not extra, f"SUITE_PATHS names a directory that is not a pytest root: {sorted(extra)}"


def test_suite_argv_defaults_to_the_whole_python_suite() -> None:
    argv = land_check.suite_argv("py")
    assert argv[:3] == ("py", "-m", "pytest"), argv
    paths = argv[3 : 3 + len(SUITE)]
    assert paths == SUITE, f"the landing receipt must run every pytest root; got {paths}"
    assert argv[3 + len(SUITE)] == "-q", argv
    narrow = land_check.suite_argv("py", tests="scripts/tests")
    assert narrow[3] == "scripts/tests", narrow
    assert "backend/tests" not in narrow, narrow


def test_corpus_quality_list_covers_every_corpus_referencing_test_and_argv() -> None:
    """The corpus-quality stage runs every corpus-referencing test file, not a fixed slice."""
    from scripts import land_suite_config

    root = Path(__file__).resolve().parents[2]
    assert Path("harness-local/corpus/real") == land_suite_config.CORPUS_DIR
    sites = land_suite_config.corpus_reference_sites(root)
    assert tuple(sorted(sites)) == land_suite_config.CORPUS_QUALITY_FILES
    assert land_suite_config.corpus_coverage_gaps(root) == ()
    for one in land_suite_config.CORPUS_QUALITY_FILES:
        assert (root / one).is_file(), one
    files = land_suite_config.CORPUS_QUALITY_FILES
    argv = land_suite_config.corpus_argv("py", "corpus.xml")
    assert argv[:3] == ("py", "-m", "pytest")
    assert argv[3 : 3 + len(files)] == files
    assert argv[-1] == "--junitxml=corpus.xml"
    assert "-n" in argv and "--dist" in argv and "-p" in argv


def test_known_reds_stays_on_scripts_tests_only(monkeypatch, tmp_path: Path) -> None:
    seen: list[tuple[str, ...]] = []

    def fake(argv, *, cwd=None, timeout=None):
        seen.append(tuple(str(a) for a in argv))
        return Ran(0, "", "", tuple(argv))

    monkeypatch.setattr(known_reds.proc, "run", fake)
    monkeypatch.delenv("LAND_SUITE_WORKERS", raising=False)
    assert known_reds.run(tmp_path / "known-reds.xml") == 0
    argv = seen[-1]
    assert "scripts/tests" in argv, argv
    assert "backend/tests" not in argv and "harness/tests" not in argv, (
        f"the known-reds ratchet is a scripts/tests list: {argv}"
    )


def test_suite_green_refuses_a_receipt_whose_scope_is_not_the_whole_suite(
    tmp_path: Path,
) -> None:
    root = _repo(tmp_path)
    receipt = root / land_check.RECEIPT
    ledger = land_obligations.load()
    assert ledger is not None
    precheck = {
        "land-precheck:merge-audit": 0,
        "land-precheck:static": 0,
        "land-precheck:doc-freshness": 0,
    }
    land_rows.write_precheck(
        root,
        land_obligations.receipt_block(
            land_obligations.evaluate(ledger, precheck, corpus_on_tree=False)
        ),
    )
    block = land_obligations.receipt_block(
        land_obligations.evaluate(
            ledger, {"lander:land-suite": 0, **precheck}, corpus_on_tree=False
        )
    )
    block["precheck_sha256"] = land_rows.precheck_anchor(root)
    base = {
        "digest": land_check.tree_digest(root),
        "sha": land_check.head_sha(root),
        "passed": 2,
        "failed": 0,
        "corpus_skipped": 0,
        "obligations": block,
    }
    for bad_scope in (None, ["scripts/tests"]):
        said = dict(base)
        if bad_scope is not None:
            said["scope"] = bad_scope
        receipt.write_text(json.dumps(said), encoding="utf-8")
        _git(root, "add", "-A")
        _git(root, "commit", "-qm", "narrow receipt")
        audit = tip_audit.Audit()
        land_check.suite_green(audit, root)
        assert [one.state for one in audit.findings] == [tip_audit.RED], bad_scope
        assert "scope" in audit.findings[0].why or "whole" in audit.findings[0].why
        assert "make land-suite" in audit.findings[0].why

    whole = {**base, "scope": list(SUITE)}
    receipt.write_text(json.dumps(whole), encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "whole-suite receipt")
    green = tip_audit.Audit()
    land_check.suite_green(green, root)
    assert [one.state for one in green.findings] == [tip_audit.OK], green.findings


def test_suite_check_refuses_a_receipt_with_no_integer_corpus_skipped(tmp_path: Path) -> None:
    """A receipt that does not say how many corpus-guarded tests it skipped is not green."""
    root = _repo(tmp_path)
    receipt = root / land_check.RECEIPT
    base = {
        "digest": land_check.tree_digest(root),
        "sha": land_check.head_sha(root),
        "scope": list(land_check.SUITE_PATHS),
        "passed": 2,
        "failed": 0,
        "obligations": _obligations(root),
    }
    receipt.write_text(json.dumps(base), encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "receipt without corpus count")
    audit = tip_audit.Audit()
    land_check.suite_green(audit, root)
    assert [one.state for one in audit.findings] == [tip_audit.RED]
    assert "corpus_skipped" in audit.findings[0].why
    assert "make land-suite" in audit.findings[0].why

    for bad in (True, "0", -1, None):
        receipt.write_text(json.dumps({**base, "corpus_skipped": bad}), encoding="utf-8")
        _git(root, "commit", "-qam", f"bad corpus count {bad!r}")
        audit = tip_audit.Audit()
        land_check.suite_green(audit, root)
        assert [one.state for one in audit.findings] == [tip_audit.RED], bad
        assert "corpus_skipped" in audit.findings[0].why


def test_suite_check_is_silent_without_corpus_and_refuses_a_missing_corpus_receipt_when_present(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A fresh clone without the corpus stays silently accepted; a corpus tree without its receipt
    refuses NOT MEASURED until `make land-corpus` writes one.

    `run_suite` owns the printed corpus-skip line; `suite_green` only records its audit finding.
    """
    root = _repo(tmp_path)
    receipt = root / land_check.RECEIPT
    good = {
        "digest": land_check.tree_digest(root),
        "sha": land_check.head_sha(root),
        "scope": list(land_check.SUITE_PATHS),
        "passed": 2,
        "failed": 0,
        "corpus_skipped": 197,
        "obligations": _obligations(root),
    }
    receipt.write_text(json.dumps(good), encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "receipt with corpus skips")
    audit = tip_audit.Audit()
    land_check.suite_green(audit, root)
    assert [one.state for one in audit.findings] == [tip_audit.OK], audit.findings
    captured = capsys.readouterr()
    assert captured.out == "" and captured.err == "", captured

    present = _repo(tmp_path / "present")
    corpus = present / "harness-local" / "corpus" / "real"
    corpus.mkdir(parents=True)
    (corpus / ".keep").write_text("corpus present\n", encoding="utf-8")
    _git(present, "add", "-A")
    _git(present, "commit", "-qm", "corpus present")
    receipt = present / land_check.RECEIPT
    receipt.write_text(
        json.dumps(
            {
                **good,
                "digest": land_check.tree_digest(present),
                "sha": land_check.head_sha(present),
                "obligations": _obligations(present, corpus=False),
            }
        ),
        encoding="utf-8",
    )
    _git(present, "add", "-A")
    _git(present, "commit", "-qm", "receipt with corpus skips")
    refused = tip_audit.Audit()
    land_check.suite_green(refused, present)
    assert [one.state for one in refused.findings] == [tip_audit.RED], refused.findings
    why = refused.findings[0].why
    assert "NOT MEASURED" in why and "make land-corpus" in why, why
    corpus_receipt = present / land_check.CORPUS_RECEIPT
    corpus_receipt.write_text(
        json.dumps(
            {
                "sha": land_check.head_sha(present),
                "digest": land_check.tree_digest(present),
                "hermeticity": {
                    "declared": [str(land_check.CORPUS_DIR)],
                    "present": [str(land_check.CORPUS_DIR)],
                    "missing": [],
                    "values": {str(land_check.CORPUS_DIR): "present"},
                },
                "skipped": 0,
            }
        ),
        encoding="utf-8",
    )
    _git(present, "add", "-A")
    _git(present, "commit", "-qm", "corpus receipt")
    accepted = tip_audit.Audit()
    land_check.suite_green(accepted, present)
    assert [one.state for one in accepted.findings] == [tip_audit.OK], accepted.findings
    captured = capsys.readouterr()
    assert captured.out == "" and captured.err == "", captured


def _fake_observed(code: int, run_id: str = "run-1"):
    def fake(argv, *, cwd=None, env=None, timeout=None):
        argv = tuple(str(a) for a in argv)
        if argv[0] == "git":
            return proc.run(argv, cwd=cwd, timeout=timeout)
        assert env is not None, "the observer run is handed the caller's run-id sink"
        Path(env[land_check.RUN_ID_OUT_ENV]).write_text(
            json.dumps({"schema": 1, "run": run_id}), encoding="utf-8"
        )
        return Ran(code, "1 passed\n" if code == 0 else "1 failed\n", "", argv)

    return fake


def _observed_skip_repo(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    rows: list[tuple[str, str, str]],
    passed: int,
):
    """A temp repo and lake holding one green truth run with the given skipped rows."""
    root = _repo(tmp_path)
    _obligations(root)
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "precheck evidence")
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "vis" / "runs"))
    monkeypatch.delenv(land_check.WORKERS_ENV, raising=False)
    writer = lake.connect()
    writer.execute(
        "INSERT INTO runs (run_id, stage, exit_code, verdict, passed, failed, skipped, xfail)"
        " VALUES ('run-skip', 'land-suite', 0, 'green', ?, 0, ?, 0)",
        [passed, len(rows)],
    )
    writer.execute(
        "INSERT INTO git_snapshots (run_id, sha, dirty) VALUES ('run-skip', ?, false)",
        [land_check.head_sha(root)],
    )
    for index, (file_name, reason, reason_code) in enumerate(rows):
        writer.execute(
            "INSERT INTO test_results (run_id, nodeid, file, outcome, reason_code, skip_reason)"
            " VALUES ('run-skip', ?, ?, 'skipped', ?, ?)",
            [f"{file_name}::test_{index}", file_name, reason_code, reason],
        )
    writer.close()
    return root


def test_land_suite_refuses_an_observed_skip_that_names_a_missing_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The same false-green shape at the land floor: 19 DB tests skipped is not a green receipt."""
    rows = [
        (
            "backend/tests/test_edition_api.py",
            "no TEST_DATABASE_URL (set it to a disposable Postgres)",
            "env",
        )
    ] * 19
    root = _observed_skip_repo(tmp_path, monkeypatch, rows=rows, passed=1)
    assert land_check.run_suite(root=root, run=_fake_observed(0, "run-skip"), python="py") == 2
    out = capsys.readouterr().out
    assert "NOT MEASURED" in out and "TEST_DATABASE_URL" in out, out
    assert "test_edition_api" in out, out
    assert not (root / land_check.RECEIPT).exists()


def test_land_suite_counts_and_prints_corpus_guarded_skips(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The receipt names how many skipped tests were corpus guards, and the run prints it."""
    rows = [
        (
            "backend/tests/test_curated_form.py",
            "the private corpus is not here",
            "private",
        ),
        ("backend/tests/test_other.py", "the reel is not here", "private"),
    ]
    root = _observed_skip_repo(tmp_path, monkeypatch, rows=rows, passed=1)
    assert land_check.run_suite(root=root, run=_fake_observed(0, "run-skip"), python="py") == 0
    receipt = json.loads((root / land_check.RECEIPT).read_text(encoding="utf-8"))
    assert receipt["skipped"] == 2
    assert receipt["corpus_skipped"] == 1
    out = capsys.readouterr().out
    assert (
        "land-suite: 1 corpus-guarded test(s) skipped (private corpus absent)"
        " — curation table not measured here"
    ) in out


def test_land_rows_owns_one_skipped_row_reader_for_corpus_reasons_and_count(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rows = [
        ("backend/tests/test_curated_form.py", "the private corpus is not here", "private"),
        ("backend/tests/test_curated_x.py", "the private corpus is absent", "private"),
        ("backend/tests/test_other.py", "the reel is not here", "private"),
    ]
    _observed_skip_repo(tmp_path, monkeypatch, rows=rows, passed=1)
    assert land_rows.corpus_skipped("run-skip") == 2
    assert sorted(land_rows.skipped_reasons("run-skip")) == sorted(one[1] for one in rows)


def test_land_suite_refuses_corpus_skips_when_the_private_corpus_is_present(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    rows = [("backend/tests/test_curated_form.py", "the private corpus is not here", "private")]
    root = _observed_skip_repo(tmp_path, monkeypatch, rows=rows, passed=1)
    (root / land_check.CORPUS_DIR).mkdir(parents=True)
    assert land_check.run_suite(root=root, run=_fake_observed(0, "run-skip"), python="py") == 2
    out = capsys.readouterr().out
    assert "NOT MEASURED" in out and "corpus" in out and "present" in out, out
    assert "make land-corpus" in out, out
    assert not (root / land_check.RECEIPT).exists()


def test_land_suite_keeps_a_private_material_skip_green(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rows = [("backend/tests/test_x.py", "the private corpus is absent", "private")]
    root = _observed_skip_repo(tmp_path, monkeypatch, rows=rows, passed=1)
    assert land_check.run_suite(root=root, run=_fake_observed(0, "run-skip"), python="py") == 0
    receipt = json.loads((root / land_check.RECEIPT).read_text(encoding="utf-8"))
    assert receipt["skipped"] == 1
