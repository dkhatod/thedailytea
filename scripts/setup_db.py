from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[1]


def _redact(url: str) -> str:
    parts = urlsplit(url)
    if "@" not in parts.netloc:
        return url
    credentials, host_port = parts.netloc.rsplit("@", 1)
    user = credentials.split(":", 1)[0]
    return urlunsplit((parts.scheme, f"{user}:***@{host_port}", parts.path, "", ""))


def _run(args: list[str], *, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - fixed argv, no shell
        args,
        cwd=str(ROOT),
        check=False,
        text=True,
        env=env,
    )


def apply_migrations(report: Any, url: str, *, label: str) -> bool:
    env = {**os.environ, "DATABASE_URL": url, "DATABASE_DIRECT_URL": url}
    result = _run(["uv", "run", "python", "scripts/migrate.py"], env=env)
    if result.returncode != 0:
        report.fail(f"migrations failed on {label} ({_redact(url)})")
        return False
    report.ok(f"migrations applied to {label}")
    return True


def probe_database(report: Any, url: str, *, label: str) -> bool:
    env = {**os.environ, "DATABASE_URL": url, "DATABASE_DIRECT_URL": url}
    result = _run(["uv", "run", "python", "scripts/migrate.py", "--check"], env=env)
    if result.returncode != 0:
        report.fail(f"could not reach {label} ({_redact(url)})")
        return False
    report.ok(
        f"{label} reachable; migrations are explicit (run scripts/migrate.py --revision head)"
    )
    return True
