"""Exact wall-certificate truth: integration fails closed, source mode defers as UNKNOWN.

A source PR cannot commit the integration-owned `scripts/tip_stamps.json` or reachable pin table,
so a source-mode run must not false-fail when those certificates are stale. It must not claim
certificate truth either: these tests assert the source-owned wall checks and the explicit
DEFERRED/UNKNOWN contract in source mode, while integration/land/wave run the exact certificate
comparison below fail-closed.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import derive_gate  # noqa: E402  # pyrefly: ignore[missing-import]
import land_check  # noqa: E402  # pyrefly: ignore[missing-import]
import land_obligations  # noqa: E402  # pyrefly: ignore[missing-import]
import land_rows  # noqa: E402  # pyrefly: ignore[missing-import]
import tip_audit  # noqa: E402  # pyrefly: ignore[missing-import]
import verify_changed  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]
from scripts.impact import Selection  # noqa: E402  # pyrefly: ignore[missing-import]


def _stale_walls(root=tip_audit.ROOT):
    """The wall table with one certificate older than this tree, and the rest current."""
    return [
        ("sabotage", "guards that bit", "e201aa01f", "STALE", "red"),
        ("parity", "make targets · instruments", "870136f90", tip_audit.OK, "green"),
    ]


def _pin_ok(audit, root=tip_audit.ROOT) -> None:
    audit.ok("pin", "reachable --check")


def _source_pin_deferred(monkeypatch) -> None:
    """An exact reachable pin is integration-owned; source mode keeps gate tests off it."""
    if not derive_gate.integration_mode():
        monkeypatch.setattr(tip_audit, "reachability", _pin_ok)


def _assert_source_wall_truth() -> None:
    assert derive_gate.wall_problems(tip_audit.ROOT) == []
    assert derive_gate.reachable_problems(tip_audit.ROOT) == []
    assert "DEFERRED/UNKNOWN" in derive_gate.CERTIFICATE_DEFERRAL
    assert "make tip-audit ARGS=--require-tip" in derive_gate.CERTIFICATE_DEFERRAL
    assert "make walls-refresh" in derive_gate.CERTIFICATE_DEFERRAL


def test_a_stale_certificate_reds_the_default_page(monkeypatch, capsys) -> None:
    """Red first: the default page must not read green over a stale certificate."""
    _source_pin_deferred(monkeypatch)
    monkeypatch.setattr(tip_audit, "walls", _stale_walls)
    code = tip_audit.main([])
    page = capsys.readouterr().out
    assert code == 1, f"a page carrying a stale certificate may not exit 0:\n{page}"
    first = page.splitlines()[0]
    assert "1 of 2 wall(s) STALE" in first, f"the stale count leads the page: {first}"
    assert "1 red" in first, f"and so does the red count: {first}"
    assert "staleness checked" in first, f"the page says what it did: {first}"
    assert "(STALE" in page, f"the stale wall's own line says so too:\n{page}"
    assert "walls-refresh" in page, "a refusal a lane cannot clear is a wall, not a gate"


def test_the_flag_and_the_default_are_one_gate(monkeypatch, capsys) -> None:
    """`--require-tip` keeps its meaning by the default having it: prove the merge."""
    if not derive_gate.integration_mode():
        _assert_source_wall_truth()
        return
    # why: walls only; no suite receipt check · r12-receipt
    assert tip_audit.main([]) == 0
    default = capsys.readouterr().out
    assert tip_audit.main(["--require-tip"]) == 0
    strict = capsys.readouterr().out
    assert default == strict, "two argv, one gate: a page that differs is a check that differs"
    first = strict.splitlines()[0]
    assert "0 red" in first and "0 of 4 wall(s) STALE" in first, first
    assert "staleness checked" in first, first


def test_a_page_that_skipped_the_comparison_cannot_read_green(monkeypatch, capsys) -> None:
    """A page whose staleness check never ran has compared nothing, and that is not `0 red`."""
    _source_pin_deferred(monkeypatch)
    monkeypatch.setattr(tip_audit, "certs", lambda audit, root=tip_audit.ROOT: None)
    assert tip_audit.main([]) == 1, "a page that could not vouch must not exit 0"
    first = capsys.readouterr().out.splitlines()[0]
    assert "staleness NOT checked" in first, first
    assert "0 red" in first, f"and the counts alone must not read as the verdict: {first}"


def test_the_real_tree_carries_no_stale_certificate() -> None:
    """Integration proves no certificate is quoted from elsewhere; source defers explicitly."""
    if not derive_gate.integration_mode():
        _assert_source_wall_truth()
        return
    audit = tip_audit.Audit()
    audit.walls = tip_audit.walls()
    tip_audit.certs(audit)
    assert not audit.failures, [one.why for one in audit.failures]


def test_source_mode_does_not_false_fail_on_a_stale_certificate_fixture(monkeypatch) -> None:
    """Source mode keeps source wall truth and names the exact certificates UNKNOWN, not green."""
    monkeypatch.setenv(derive_gate.MODE_ENV, "source")
    monkeypatch.setattr(tip_audit, "walls", _stale_walls)
    _assert_source_wall_truth()


def test_source_wall_step_prints_the_explicit_deferred_unknown(capsys) -> None:
    """The source floor's wall step says DEFERRED/UNKNOWN, never that certificates are current."""
    assert derive_gate.main(["walls"]) == 0
    page = capsys.readouterr().out
    assert derive_gate.CERTIFICATE_DEFERRAL in page, page
    assert "tip-audit source: 0 red" in page, page


def test_verify_changed_source_mode_prints_deferred_unknown_and_integration_does_not(
    monkeypatch, capsys, tmp_path
) -> None:
    """Source verify-changed names the deferral; integration mode prints no UNKNOWN facade."""
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    monkeypatch.delenv(verify_changed.OWNER_TESTS_CAP_ENV, raising=False)

    def fake(argv, **_kwargs):
        return subprocess.CompletedProcess(list(argv), 0, stdout="", stderr="")

    selected = Selection(
        base="origin/main",
        changed=("scripts/mod.py",),
        tests=("scripts/tests/test_mod.py",),
        universe=700,
        importers=1,
    )
    no_fe = Selection(base="origin/main", changed=(), tests=(), universe=0, importers=0)
    monkeypatch.setenv(derive_gate.MODE_ENV, "source")
    code = verify_changed.main(
        ["--base", "HEAD"], run=fake, select=lambda *_: selected, select_fe=lambda *_: no_fe
    )
    assert code == 0
    source_out = capsys.readouterr().out
    assert f"verify-changed: source mode — {derive_gate.CERTIFICATE_DEFERRAL}" in source_out
    assert "DEFERRED/UNKNOWN" in source_out, source_out
    assert "selected 1 of 700 test file(s)" in source_out, source_out
    assert "NOT MEASURED" not in source_out, source_out
    monkeypatch.setenv(derive_gate.MODE_ENV, "integration")
    code = verify_changed.main(
        ["--base", "HEAD"], run=fake, select=lambda *_: selected, select_fe=lambda *_: no_fe
    )
    assert code == 0
    exact_out = capsys.readouterr().out
    assert "DEFERRED/UNKNOWN" not in exact_out, exact_out


def test_verify_changed_default_env_prints_deferred_unknown_and_source_only_off_does_not(
    monkeypatch, capsys, tmp_path
) -> None:
    """Env-unset verify-changed defaults source children and names the deferral; rollback exact."""
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    monkeypatch.delenv(verify_changed.OWNER_TESTS_CAP_ENV, raising=False)
    monkeypatch.delenv(derive_gate.MODE_ENV, raising=False)
    monkeypatch.delenv(derive_gate.SOURCE_ONLY_ENV, raising=False)
    child_modes: list[str | None] = []

    def fake(argv, **kwargs):
        env = kwargs.get("env") or {}
        child_modes.append(env.get(derive_gate.MODE_ENV))
        return subprocess.CompletedProcess(list(argv), 0, stdout="", stderr="")

    selected = Selection(
        base="origin/main",
        changed=("scripts/mod.py",),
        tests=("scripts/tests/test_mod.py",),
        universe=700,
        importers=1,
    )
    no_fe = Selection(base="origin/main", changed=(), tests=(), universe=0, importers=0)
    code = verify_changed.main(
        ["--base", "HEAD"], run=fake, select=lambda *_: selected, select_fe=lambda *_: no_fe
    )
    assert code == 0
    default_out = capsys.readouterr().out
    assert set(child_modes) == {"source"}, child_modes
    assert f"verify-changed: source mode — {derive_gate.CERTIFICATE_DEFERRAL}" in default_out
    assert "DEFERRED/UNKNOWN" in default_out, default_out
    assert "selected 1 of 700 test file(s)" in default_out, default_out
    child_modes.clear()
    monkeypatch.setenv(derive_gate.SOURCE_ONLY_ENV, "0")
    code = verify_changed.main(
        ["--base", "HEAD"], run=fake, select=lambda *_: selected, select_fe=lambda *_: no_fe
    )
    assert code == 0
    exact_out = capsys.readouterr().out
    assert set(child_modes) == {"integration"}, child_modes
    assert "DEFERRED/UNKNOWN" not in exact_out, exact_out
    assert "source mode" not in exact_out, exact_out


def _git(root: Path, *args: str) -> None:
    ran = proc.run(
        ("git", "-c", "user.email=t@example.com", "-c", "user.name=t", *args),
        cwd=root,
        timeout=60,
    )
    assert ran.code == 0, (args, ran.stderr)


def _floor_repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir(parents=True)
    _git(root, "init", "-q")
    (root / "a.py").write_text("VALUE = 1\n", encoding="utf-8")
    (root / "evidence").mkdir()
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base")
    ledger = land_obligations.load()
    assert ledger is not None
    exits = {
        "land-precheck:merge-audit": 0,
        "land-precheck:static": 0,
        "land-precheck:doc-freshness": 0,
    }
    land_rows.write_precheck(
        root,
        land_obligations.receipt_block(
            land_obligations.evaluate(ledger, exits, corpus_on_tree=False)
        ),
    )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "precheck evidence")
    return root


def _floor_runner(root: Path, *, tip_audit_code: int, calls: list[tuple[str, ...]]) -> object:
    sha = land_check.head_sha(root)

    def fake(argv, *, cwd=None, env=None, timeout=None):
        words = tuple(str(one) for one in argv)
        if words[0] == "git":
            if words[1:4] == ("rev-parse", "--verify", "--quiet"):
                return Ran(0, sha + "\n", "", words)
            if words[1:3] == ("status", "--porcelain"):
                return Ran(0, "", "", words)
            if words[1:3] == ("diff", "--name-only"):
                return Ran(0, "", "", words)
            return Ran(0, "", "", words)
        calls.append(words)
        if words[0] == "make" and "tip-audit" in words:
            return Ran(
                tip_audit_code,
                "tip-audit: 1/2 check(s) pass · 1 red · 1 of 4 wall(s) STALE · staleness checked\n",
                "",
                words,
            )
        return Ran(0, "ok\n", "", words)

    return fake


def test_land_check_source_defers_and_integration_tip_audit_fails_closed(
    tmp_path: Path, capsys
) -> None:
    """Source land-check defers certificates as UNKNOWN; integration runs tip-audit fail-closed."""
    root = _floor_repo(tmp_path)
    sha = land_check.head_sha(root)
    assert sha
    calls: list[tuple[str, ...]] = []
    source_runner = _floor_runner(root, tip_audit_code=1, calls=calls)
    assert (
        land_check.run_checks(sha, root=root, run=source_runner, source=True, include_corpus=False)
        == 0
    )
    source_out = capsys.readouterr().out
    assert not any("tip-audit" in " ".join(words) for words in calls), calls
    assert any("verify_changed.py" in " ".join(words) for words in calls), calls
    assert derive_gate.CERTIFICATE_DEFERRAL in source_out, source_out
    exact_calls: list[tuple[str, ...]] = []
    exact_runner = _floor_runner(root, tip_audit_code=1, calls=exact_calls)
    assert (
        land_check.run_checks(sha, root=root, run=exact_runner, source=False, include_corpus=False)
        == 1
    )
    exact_out = capsys.readouterr().out
    assert any(words[0] == "make" and "tip-audit" in words for words in exact_calls), exact_calls
    assert "land-check: tip-audit" in exact_out and "exit 1" in exact_out, exact_out
