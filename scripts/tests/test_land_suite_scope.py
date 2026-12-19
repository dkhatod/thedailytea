"""`make land-suite` covers the whole Python suite, not only `scripts/tests`.

Rot #12: the receipt named `suite_green` said "green — 2431 passed" while the run was
`scripts/tests` only, so fresh-clone `backend/tests`/`harness/tests` reds were hidden. These
tests pin the three facts that make that impossible: the default argv names all three directories,
the receipt records its scope, and `suite_green` refuses a receipt whose scope is narrower (so an
old scripts-only receipt cannot satisfy tip-audit). The nightly `known_reds` run stays
`scripts/tests` only on purpose.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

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

SUITE = ("scripts/tests", "backend/tests", "harness/tests")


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


def test_suite_argv_defaults_to_the_whole_python_suite() -> None:
    argv = land_check.suite_argv("py")
    assert argv[:3] == ("py", "-m", "pytest"), argv
    paths = argv[3 : 3 + len(SUITE)]
    assert paths == SUITE, (
        f"the landing receipt must run scripts/tests, backend/tests and harness/tests; got {paths}"
    )
    assert argv[3 + len(SUITE)] == "-q", argv
    narrow = land_check.suite_argv("py", tests="scripts/tests")
    assert narrow[3] == "scripts/tests", narrow
    assert "backend/tests" not in narrow, narrow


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
