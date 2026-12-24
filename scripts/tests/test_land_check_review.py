"""The review-verdict gate tests, split out of test_land_check.py for the 700-line ceiling."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
for entry in (str(SCRIPTS), str(HERE)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

import land_check  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]
from test_land_check import _git, _repo  # noqa: E402  # pyrefly: ignore[missing-import]


def _verdict(root: Path, stem: str, **changes: object) -> Path:
    """A verdict file under the reviews dir the floor reads: base shape plus overrides."""
    path = root / land_check.REVIEWS / f"{stem}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    data: dict[str, object] = {
        "lane": f"lane/{stem}",
        "sha": "abc123456",
        "verdict": "trustworthy",
        "blockers": [],
        "followups": [],
        "could_not_check": [],
    }
    data.update(changes)
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_reviews_live_under_the_product_neutral_local_root() -> None:
    assert Path("harness-local") / "review" / "verdicts" == land_check.REVIEWS


def test_review_gate_owes_no_verdict_for_a_docs_only_diff(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    base = land_check.head_sha(root)
    (root / "README.md").write_text("docs\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "docs only")
    assert land_check.review_gate(base, "lane/x", root) == (
        0,
        "no code path in the diff — no verdict owed",
    )


def test_review_gate_refuses_a_code_diff_until_a_landable_verdict_exists(tmp_path: Path) -> None:
    """Absent is 2 NOT MEASURED, a blocker or a non-landable verdict is 1, a landable one is 0."""
    root = _repo(tmp_path)
    base = land_check.head_sha(root)
    (root / "a.py").write_text("VALUE = 2\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "code")
    code, why = land_check.review_gate(base, "lane/example", root)
    assert code == 2 and "NOT MEASURED" in why and "example.json" in why, why

    blocker = {"claim": "a claim", "command": "pytest -q", "exit": 1}
    _verdict(
        root,
        "example",
        verdict="trustworthy with the stated gap",
        blockers=[blocker],
        could_not_check=["the gap"],
    )
    code, why = land_check.review_gate(base, "lane/example", root)
    assert code == 1 and "BLOCKED" in why, why

    _verdict(root, "example", verdict="not yet worth reading")
    code, why = land_check.review_gate(base, "lane/example", root)
    assert code == 1 and "NOT LANDABLE" in why, why

    _verdict(root, "example")
    code, why = land_check.review_gate(base, "example", root)
    assert code == 0 and why.startswith("OK: lane/example"), why


def test_review_gate_refuses_a_lane_name_that_escapes_the_reviews_dir(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    base = land_check.head_sha(root)
    code, why = land_check.review_gate(base, "../outside", root)
    assert code == 2 and "not a lane name" in why, why


def test_a_workflow_change_is_code_and_owes_a_verdict(tmp_path: Path) -> None:
    """A workflow YAML is the gate, not a config file: changing it alters what CI checks, so it
    owes the same review verdict as a script. Contract files stay config."""
    assert land_check.is_code(".github/workflows/verify.yml")
    assert land_check.is_code(".github/workflows/nightly.yaml")
    for config in ("pyproject.toml", "harness/harness.toml", "openapi.json", "README.md"):
        assert not land_check.is_code(config), config
    root = _repo(tmp_path)
    base = land_check.head_sha(root)
    (root / ".github" / "workflows").mkdir(parents=True)
    (root / ".github" / "workflows" / "verify.yml").write_text("name: v\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "the gate moved")
    code, why = land_check.review_gate(base, "lane/workflow", root)
    assert code == 2 and "NOT MEASURED" in why and "workflow.json" in why, why


def test_run_checks_with_lane_prepends_the_review_stage_and_counts_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _repo(tmp_path)
    sha = land_check.head_sha(root)
    calls: list[str] = []

    def fake(argv, *, cwd=None, env=None, timeout=None):
        argv = tuple(str(a) for a in argv)
        if argv[0] == "git":
            if argv[1:4] == ("rev-parse", "--verify", "--quiet"):
                return Ran(0, sha + "\n", "", argv)
            if argv[1:3] == ("status", "--porcelain"):
                return Ran(0, "", "", argv)
            if argv[1:3] == ("diff", "--name-only"):
                return Ran(0, "", "", argv)
            return proc.run(argv, cwd=cwd, timeout=timeout)
        return Ran(0, "ok\n", "", argv)

    def fake_review(*_args, **_kwargs) -> tuple[int, str]:
        calls.append("review")
        return 0, "OK: lane/x @ abc123456: trustworthy"

    monkeypatch.setattr(land_check, "review_gate", fake_review)
    assert land_check.run_checks(sha, root=root, run=fake, lane="lane/x") == 0
    assert calls == ["review"]
    out = capsys.readouterr().out
    assert "land-check: review" in out, out
    expected = f"measured green — 8 of 9 step(s); NOT MEASURED: corpus-quality against {sha}"
    assert expected in out, out

    calls.clear()
    monkeypatch.setattr(land_check, "review_gate", lambda *a, **k: (1, "example.json: BLOCKED"))
    assert land_check.run_checks(sha, root=root, run=fake, lane="lane/x") == 1
    out = capsys.readouterr().out
    assert "review refused" in out and "did not run" in out, out
    assert calls == []
