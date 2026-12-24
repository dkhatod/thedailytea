"""The evidence command resolves through the product checkout owner from the repo root."""

from __future__ import annotations

import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]


def _env(*, evidence: Path | None = None) -> dict[str, str]:
    env = {name: value for name, value in os.environ.items() if name != "PYTHONPATH"}
    if evidence is not None:
        env["TDTOBS_EVIDENCE"] = str(evidence)
    return env


def test_the_evidence_cli_prints_the_shared_checkout_scratch_from_repo_root() -> None:
    ran = proc.run([sys.executable, "scripts/evidence.py", "--print-root"], cwd=REPO, env=_env())
    assert ran.code == 0, ran.stderr
    root = Path(str(ran.stdout).strip())
    assert root.parts[-3:] == ("harness-local", "agent-workflow", "scratch")


def test_the_evidence_cli_touches_a_path_under_its_override(tmp_path: Path) -> None:
    ran = proc.run(
        [sys.executable, "scripts/evidence.py", "lane/RESULT.md", "--touch"],
        cwd=REPO,
        env=_env(evidence=tmp_path / "scratch"),
    )
    assert ran.code == 0, ran.stderr
    target = tmp_path / "scratch" / "lane" / "RESULT.md"
    assert target.is_file()
    assert str(ran.stdout).strip() == str(target)
