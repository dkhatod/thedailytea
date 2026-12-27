"""One PageRole authority: the JSON data and both generated unions agree."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "backend/app/curated/contracts/page_roles.json"
PYTHON = ROOT / "backend/app/curated/contracts/page_roles.py"
TYPESCRIPT = ROOT / "frontend/src/lib/curated/page-roles.ts"


def test_generated_page_roles_match_the_single_authority() -> None:
    roles = json.loads(SOURCE.read_text())["roles"]
    assert "closing" in roles
    assert "colophon" in roles

    result = subprocess.run(
        [sys.executable, "scripts/gen_reader_wire.py", "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    python = PYTHON.read_text()
    typescript = TYPESCRIPT.read_text()
    assert all(f'"{role}"' in python for role in roles)
    assert all(f"'{role}'" in typescript for role in roles)
