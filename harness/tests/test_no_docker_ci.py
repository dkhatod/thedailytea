"""CI covers the documented no-Docker setup path, not only a DB-provisioned job."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_env_matrix_runs_the_no_docker_test_path_without_postgres() -> None:
    workflow = (ROOT / ".github/workflows/verify.yml").read_text()
    job = re.search(r"^  env-matrix:\n.*?^(?=  [\w-]+:\n|\Z)", workflow, re.M | re.S)
    assert job, "env-matrix job missing"
    section = job.group(0)
    assert "make test-env-stripped" in section
    assert "postgres:" not in section
    target = (ROOT / "Makefile").read_text()
    recipe = target[target.index("test-env-stripped:") :]
    recipe = recipe[: recipe.index("\n# ---")]
    assert "backend/tests/test_setup_no_docker.py" in recipe
    assert "backend/tests/test_account.py" in recipe
    assert "backend/tests/test_connections_rules.py" in recipe
    assert 'env -i PATH="$$PATH" HOME="$$HOME"' in recipe
