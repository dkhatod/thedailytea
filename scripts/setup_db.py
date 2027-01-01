from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402


def compose_database_url(user: str, password: str, host: str, port: str, database: str) -> str:
    """Build a Postgres URL, percent-encoding every part that can contain one.

    A password containing `@` or `/` silently corrupts an unescaped URL: the
    host becomes part of the password, and the failure appears later as an
    authentication error against the wrong server.
    """
    return (
        f"postgresql://{quote(user, safe='')}:{quote(password, safe='')}"
        f"@{host}:{port}/{quote(database, safe='')}"
    )


def redact_url(url: str) -> str:
    """Return `url` with the password replaced by `***`; never print credentials."""
    parts = urlsplit(url)
    if "@" not in parts.netloc:
        return url
    credentials, host_port = parts.netloc.rsplit("@", 1)
    user = credentials.split(":", 1)[0]
    return urlunsplit((parts.scheme, f"{user}:***@{host_port}", parts.path, "", ""))


def _run(args: list[str], *, env: dict[str, str]) -> proc.Ran:
    return proc.run(args, cwd=ROOT, env=env)


def apply_migrations(report: Any, url: str, *, label: str) -> bool:
    env = {**os.environ, "DATABASE_URL": url, "DATABASE_DIRECT_URL": url}
    result = _run(["uv", "run", "python", "scripts/migrate.py"], env=env)
    if result.code != 0:
        report.fail(f"migrations failed on {label} ({redact_url(url)})")
        return False
    report.ok(f"migrations applied to {label}")
    return True


def probe_database(report: Any, url: str, *, label: str) -> bool:
    env = {**os.environ, "DATABASE_URL": url, "DATABASE_DIRECT_URL": url}
    result = _run(["uv", "run", "python", "scripts/migrate.py", "--check"], env=env)
    if result.code != 0:
        report.fail(f"could not reach {label} ({redact_url(url)})")
        return False
    report.ok(
        f"{label} reachable; migrations are explicit (run scripts/migrate.py --revision head)"
    )
    return True
