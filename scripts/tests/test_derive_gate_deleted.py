"""A deleted code file has no size to measure, so the source size gate must stay green."""

from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
for _path in (str(SCRIPTS), str(REPO)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import derive_gate  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]


def _git(root: Path, *args: str) -> str:
    done = proc.run(
        ("git", "-c", "user.email=fixture@example.invalid", "-c", "user.name=t", *args),
        cwd=root,
        timeout=120,
    )
    assert done.code == 0, (args, done.stderr)
    return str(done.stdout)


def test_a_deleted_code_file_has_no_size_to_measure(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    (root / "backend" / "tests").mkdir(parents=True)
    (root / "scripts").mkdir()
    old = root / "backend" / "tests" / "old.py"
    old.write_text("\n".join(f"VALUE_{n} = {n}" for n in range(60)) + "\n", encoding="utf-8")
    (root / "scripts" / "size_budgets.json").write_text(
        json.dumps({"backend/tests/old.py": 60}) + "\n", encoding="utf-8"
    )
    (root / "scripts" / "size_debt_reasons.json").write_text("{}\n", encoding="utf-8")
    _git(root, "init", "-q")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "fixture")
    base = _git(root, "rev-parse", "HEAD").strip()
    old.unlink()
    assert derive_gate.size_problems(root, base) == []
