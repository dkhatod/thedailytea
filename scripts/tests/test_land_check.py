"""The landing floor bites: the receipt digest is stable, the suite check reds, land-check refuses.

Every test states the red on the same input the green uses: the digest before/after committing the
receipt, the missing/stale receipt versus the matching one, the dirty-tree refusal, and the stale
pin that `rederive` rewrites.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import land_check  # noqa: E402  # pyrefly: ignore[missing-import]
import tip_audit  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]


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


def test_digest_excludes_the_receipt_so_committing_only_it_keeps_the_digest(tmp_path: Path) -> None:
    """The keystone: digest over `git ls-files -s` minus the receipt is identical before/after."""
    root = _repo(tmp_path)
    before = land_check.tree_digest(root)
    receipt = root / land_check.RECEIPT
    receipt.write_text('{"digest": "x"}\n', encoding="utf-8")
    assert land_check.tree_digest(root) == before, "an untracked receipt moved the digest"
    _git(root, "add", land_check.RECEIPT)
    _git(root, "commit", "-qm", "receipt only")
    assert land_check.tree_digest(root) == before, "committing only the receipt moved the digest"
    (root / "a.py").write_text("VALUE = 2\n", encoding="utf-8")
    _git(root, "add", "a.py")
    assert land_check.tree_digest(root) != before, "a content change must move the digest"


def test_suite_check_reds_without_a_receipt_naming_make_land_suite(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    audit = tip_audit.Audit()
    land_check.suite_green(audit, root)
    assert [one.state for one in audit.findings] == [tip_audit.RED], audit.findings
    assert "make land-suite" in audit.findings[0].why


def test_suite_check_reds_on_a_receipt_from_another_tree_then_greens_when_it_matches(
    tmp_path: Path,
) -> None:
    root = _repo(tmp_path)
    receipt = root / land_check.RECEIPT
    receipt.write_text(json.dumps({"digest": "0" * 64, "sha": "abc123456789"}), encoding="utf-8")
    audit = tip_audit.Audit()
    land_check.suite_green(audit, root)
    assert [one.state for one in audit.findings] == [tip_audit.RED]
    assert "make land-suite" in audit.findings[0].why
    assert "abc123456789"[:12] in audit.findings[0].why
    receipt.write_text(
        json.dumps({"digest": land_check.tree_digest(root), "sha": "abc123456789"}),
        encoding="utf-8",
    )
    fresh = tip_audit.Audit()
    land_check.suite_green(fresh, root)
    assert [one.state for one in fresh.findings] == [tip_audit.OK]


def test_suite_mode_refuses_a_dirty_tree_with_exit_2_and_writes_no_receipt(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    (root / "dirty.txt").write_text("uncommitted\n", encoding="utf-8")
    assert land_check.run_suite(root=root) == 2
    assert not (root / land_check.RECEIPT).exists()


def _fake_pytest(code: int, junit: bool = True):
    def fake(argv, *, cwd=None, timeout=None):
        if argv[0] == "git":
            return proc.run(argv, cwd=cwd, timeout=timeout)
        if junit and code == 0:
            target = Path(cwd or ".") / land_check.JUNIT
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(
                '<testsuite tests="3" failures="0" errors="0" skipped="1"></testsuite>\n',
                encoding="utf-8",
            )
        return Ran(
            code, "1 passed\n" if code == 0 else "1 failed\n", "", tuple(str(a) for a in argv)
        )

    return fake


def test_suite_mode_writes_a_green_receipt_and_a_red_suite_writes_none(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    assert land_check.run_suite(root=root, run=_fake_pytest(0), python="py") == 0
    receipt = json.loads((root / land_check.RECEIPT).read_text(encoding="utf-8"))
    assert (receipt["passed"], receipt["failed"], receipt["skipped"]) == (2, 0, 1)
    assert receipt["digest"] == land_check.tree_digest(root)
    assert receipt["sha"] == land_check.head_sha(root)
    assert receipt["junit"] == land_check.JUNIT
    assert set(receipt) == {
        "digest",
        "sha",
        "passed",
        "failed",
        "skipped",
        "seconds",
        "junit",
        "when",
    }

    red_root = _repo(tmp_path / "red")
    assert land_check.run_suite(root=red_root, run=_fake_pytest(1, junit=False), python="py") == 1
    assert not (red_root / land_check.RECEIPT).exists(), "a failing suite must write no receipt"


def test_missing_or_non_sha_base_is_exit_2_not_measured(capsys: pytest.CaptureFixture[str]) -> None:
    assert land_check.main([]) == 2
    assert "NOT MEASURED" in capsys.readouterr().out
    assert land_check.main(["--base", "origin/main"]) == 2
    assert "NOT MEASURED" in capsys.readouterr().out


def test_pins_refuses_a_dirty_tree_and_reds_naming_a_rewritten_stale_pin(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    (root / "pin.json").write_text("{}\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "pin")
    (root / "dirty.txt").write_text("x\n", encoding="utf-8")
    code, why = land_check.pins(root)
    assert code == 1 and "dirty" in why, why

    (root / "dirty.txt").unlink()

    def fake(argv, *, cwd=None, timeout=None):
        if argv[0] == "git":
            if argv[1:3] == ("diff", "--name-only"):
                return Ran(0, "scripts/reachable_pins.json\n", "", tuple(argv))
            return proc.run(argv, cwd=cwd, timeout=timeout)
        return Ran(
            0, "rederive: done — every pin matches this tree\n", "", tuple(str(a) for a in argv)
        )

    code, why = land_check.pins(root, run=fake)
    assert code == 1, why
    assert "scripts/reachable_pins.json" in why and "commit the re-derivation" in why
