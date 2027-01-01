"""Compose profiles keep migration explicit and make app startup wait for readiness."""

from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402

requires_docker = pytest.mark.skipif(
    shutil.which("docker") is None, reason="docker compose config needs the compose CLI"
)


def _config(*profiles: str) -> dict[str, dict[str, Any]]:
    argv = ["docker", "compose"]
    for profile in profiles:
        argv += ["--profile", profile]
    env = {
        **os.environ,
        "DATABASE_URL": "postgresql+psycopg://dailytea:dailytea@postgres:5432/dailytea",
        "SECRETS_KEY": "test-secrets-key",
    }
    result = proc.run([*argv, "config", "--format", "json"], cwd=ROOT, env=env)
    assert result.code == 0, result.stderr
    return json.loads(str(result.stdout))["services"]


@requires_docker
def test_compose_migration_is_explicit_and_app_waits_for_readiness() -> None:
    app = _config("app")
    assert sorted(app) == ["api", "postgres", "web", "worker"]
    assert app["api"]["depends_on"]["postgres"]["condition"] == "service_healthy"
    assert app["worker"]["depends_on"]["api"]["condition"] == "service_healthy"
    assert app["web"]["depends_on"]["api"]["condition"] == "service_healthy"
    assert "/readyz" in app["api"]["healthcheck"]["test"][1]
    assert sorted(_config("migrate")) == ["migrate", "postgres"]
