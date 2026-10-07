#!/usr/bin/env python3
"""Bootstrap a development environment for The Daily Tea.

Run once after cloning:

    uv run python scripts/setup.py

Safe to run repeatedly. Each step reports what it did and skips work that is
already done, so it doubles as a health check for an existing checkout.

Why a script rather than a list of commands in the README: the steps depend on
each other (you cannot install Python packages before a Python exists), the
required versions are pinned in several places (.python-version, uv.lock,
package-lock.json, compose.yaml), and a README cannot verify its own claims.
This script runs the same checks a developer would run by hand, then reports.

Exit codes: 0 ready, 1 something a human must fix.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MIN_NODE_MAJOR = 24
DOCKER_HINT = "Docker Desktop, OrbStack, Colima or Podman"

# =============================================================================
# Reporting
# =============================================================================


@dataclass
class Report:
    """Collects what happened so the summary is accurate rather than assumed."""

    done: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def ok(self, message: str) -> None:
        print(f"  ok      {message}")
        self.done.append(message)

    def skip(self, message: str) -> None:
        print(f"  skip    {message}")
        self.skipped.append(message)

    def fail(self, message: str) -> None:
        print(f"  FAIL    {message}", file=sys.stderr)
        self.failed.append(message)

    def note(self, message: str) -> None:
        print(f"  note    {message}")
        self.notes.append(message)


def run(
    args: list[str],
    *,
    cwd: Path | None = None,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    """Run a command, streaming output so long installs are visible.

    `args` is always a literal list assembled in this module, never a shell
    string and never user input. `shell` is left at its default of False, so
    arguments are passed to the process directly and cannot be re-interpreted
    by a shell. This is the single subprocess entry point for the script.
    """
    return subprocess.run(  # noqa: S603 - fixed argv, shell=False, no user input
        args,
        cwd=str(cwd) if cwd else None,
        check=check,
        text=True,
    )


def capture(args: list[str], *, cwd: Path | None = None) -> str | None:
    """Run a command and return stripped stdout, or None if it failed."""
    try:
        result = subprocess.run(  # noqa: S603 - fixed argv, shell=False
            args,
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError:
        return None
    if result.returncode != 0:
        return None
    return result.stdout.strip()


# =============================================================================
# Steps
# =============================================================================


def check_prerequisites(report: Report, *, require_docker: bool) -> bool:
    """Verify the tools that must already exist. This script cannot install them.

    Installing a package manager requires privileges and a choice of method, so
    it is the one thing left to a human. Better to say so clearly than to fail
    later with a confusing error.
    """
    print("\n[1/6] Prerequisites")
    ok = True

    # uv: installs and runs Python, so nothing else works without it.
    if shutil.which("uv") is None:
        report.fail("uv is not installed")
        print(
            "          Install:  curl -LsSf https://astral.sh/uv/install.sh | sh\n"
            "          Or:       brew install uv\n"
            "          Docs:     https://docs.astral.sh/uv/",
            file=sys.stderr,
        )
        ok = False
    else:
        version = capture(["uv", "--version"]) or "unknown"
        report.ok(f"uv ({version})")

    # Node: the frontend build and svelte-check both need it.
    node = capture(["node", "--version"])
    if node is None:
        report.fail("node is not installed")
        print(
            f"          Install Node {MIN_NODE_MAJOR}+ from https://nodejs.org\n"
            "          Or (macOS):  brew install node",
            file=sys.stderr,
        )
        ok = False
    else:
        major = int(node.lstrip("v").split(".")[0])
        if major < MIN_NODE_MAJOR:
            report.fail(f"node {node} is too old; need {MIN_NODE_MAJOR}+")
            ok = False
        else:
            report.ok(f"node ({node})")

    if shutil.which("npm") is None:
        report.fail("npm is not installed (it normally ships with Node)")
        ok = False
    else:
        report.ok(f"npm ({capture(['npm', '--version'])})")

    # Docker: optional. Developers can point at Supabase or any Postgres
    # instead, so a missing runtime is a note, not a failure (§13, §4).
    if shutil.which("docker") is None:
        if require_docker:
            report.fail(f"docker is not installed; try {DOCKER_HINT}")
            ok = False
        else:
            report.note(
                f"no docker found. Fine if you use your own Postgres. "
                f"Otherwise install {DOCKER_HINT}."
            )
    else:
        report.ok(f"docker ({capture(['docker', '--version'])})")
        # Installed is not the same as running: a stopped daemon fails later
        # with a confusing error.
        if capture(["docker", "info"]) is None:
            report.note(
                "docker is installed but not running. Start Docker Desktop or "
                "OrbStack before `docker compose up -d postgres`."
            )

    return ok


def install_python(report: Report) -> bool:
    """Install the pinned Python and sync Python dependencies."""
    print("\n[2/6] Python environment")

    pinned = (ROOT / ".python-version").read_text().strip()
    if capture(["uv", "python", "find"]) is None:
        print(f"  installing Python {pinned} (uv manages interpreters)")
        result = run(["uv", "python", "install", pinned], check=False)
        if result.returncode != 0:
            report.fail(f"could not install Python {pinned}")
            return False
        report.ok(f"Python {pinned} installed")
    else:
        report.skip(f"Python {pinned} already available")

    # --all-groups installs the dev group too: ruff, pyrefly, import-linter,
    # pytest. Without it `make verify-fast` cannot run.
    result = run(["uv", "sync", "--all-groups"], cwd=ROOT, check=False)
    if result.returncode != 0:
        report.fail("uv sync failed (see output above)")
        return False
    report.ok("Python dependencies synced from uv.lock")

    active = capture(["uv", "run", "python", "--version"])
    if active and pinned not in (active or ""):
        report.note(
            f"the virtualenv reports {active}, but .python-version pins {pinned}. "
            "Run `uv sync --refresh` if this matters to you."
        )
    return True


def install_node(report: Report) -> bool:
    """Install frontend dependencies from the committed lockfile."""
    print("\n[3/6] Frontend dependencies")
    frontend = ROOT / "frontend"
    if not (frontend / "package.json").exists():
        report.fail("frontend/package.json is missing")
        return False

    if (frontend / "node_modules").exists():
        report.skip("node_modules exists (run `npm ci` in frontend/ to refresh)")
        return True

    # `npm ci` rather than `npm install`: it installs exactly what
    # package-lock.json pins. `npm install` may resolve newer versions, which
    # makes one developer's tree differ from CI.
    result = run(["npm", "ci"], cwd=frontend, check=False)
    if result.returncode != 0:
        report.fail("npm ci failed (see output above)")
        return False
    report.ok("frontend dependencies installed from package-lock.json")
    return True


def configure_env(report: Report, *, force: bool) -> bool:
    """Create .env from the template with a generated SECRETS_KEY."""
    print("\n[4/6] Configuration")
    env = ROOT / ".env"
    example = ROOT / ".env.example"

    if not example.exists():
        report.fail(".env.example is missing")
        return False

    if env.exists() and not force:
        report.skip(".env exists (pass --force to regenerate it)")
        return True

    if env.exists() and force:
        backup = env.with_suffix(".env.backup")
        env.replace(backup)
        report.note(f"existing .env moved to {backup.name}")

    import secrets

    key = secrets.token_urlsafe(48)
    content = example.read_text()
    # Generate a real key so the app boots. A placeholder fails the 32-byte
    # check in app/config.py, which is a deliberate fail-fast (§10).
    content = "\n".join(
        f"SECRETS_KEY={key}" if line.startswith("SECRETS_KEY=") else line
        for line in content.splitlines()
    )

    env.write_text(content)
    env.chmod(0o600)  # secrets are env-only and never world-readable (§10)
    report.ok(".env created with a generated SECRETS_KEY (mode 600)")

    urls = [
        line
        for line in content.splitlines()
        if line.startswith(("DATABASE_URL=", "DATABASE_DIRECT_URL="))
    ]
    if any("localhost" in line for line in urls):
        report.note(
            "DATABASE_URL points at localhost: run `docker compose up -d postgres`"
        )
    return True


def start_database(report: Report, *, enabled: bool) -> bool:
    """Start the development Postgres, if the local container is configured."""
    print("\n[5/6] Database")
    if not enabled:
        report.skip("skipped (--no-db)")
        return True

    env = ROOT / ".env"
    if env.exists() and "localhost" not in env.read_text():
        report.skip("DATABASE_URL is remote, so no local container is needed")
        return True

    if shutil.which("docker") is None or capture(["docker", "info"]) is None:
        report.note(
            "no running Docker; skipping the database container. "
            "Start Docker, then run `docker compose up -d postgres`."
        )
        return True

    result = run(
        ["docker", "compose", "up", "-d", "postgres"],
        cwd=ROOT,
        check=False,
    )
    if result.returncode != 0:
        report.fail("docker compose up failed (see output above)")
        return False

    # "started" is not "ready". Wait for the healthcheck, because the next
    # command a developer runs will connect immediately.
    print("  waiting for Postgres to report healthy...")
    for _ in range(30):
        status = capture(
            [
                "docker",
                "inspect",
                "--format",
                "{{.State.Health.Status}}",
                "thedailytea-postgres-1",
            ]
        )
        if status == "healthy":
            report.ok("Postgres is running and healthy")
            return True
        import time

        time.sleep(2)

    report.note("Postgres did not report healthy within 60s; check `docker compose logs postgres`")
    return True


def verify(report: Report, *, full: bool) -> bool:
    """Prove the environment works, instead of claiming it does.

    A script that ends by listing what it installed proves nothing. This runs
    the same checks a developer would run.
    """
    print("\n[6/6] Verification")

    if shutil.which("uv") is None:
        report.fail("cannot verify without uv")
        return False

    checks: list[tuple[str, list[str], Path | None]] = [
        ("Python imports", ["uv", "run", "python", "-c", "import app.config, app.db"], ROOT),
        ("Fast tests", ["uv", "run", "pytest", "-q"], ROOT),
        ("Architecture contracts", ["uv", "run", "import-linter", "lint"], ROOT),
    ]
    if full:
        checks.append(
            ("Frontend type check", ["npm", "run", "check"], ROOT / "frontend")
        )

    ok = True
    for label, argv, cwd in checks:
        result = subprocess.run(  # noqa: S603 - fixed argv, shell=False
            argv,
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode == 0:
            report.ok(label)
        else:
            report.fail(f"{label} failed")
            tail = (result.stdout + result.stderr).strip().splitlines()[-5:]
            for line in tail:
                print(f"          {line}", file=sys.stderr)
            ok = False
    return ok


# =============================================================================
# Entry point
# =============================================================================


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Set up a development environment for The Daily Tea.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  uv run python scripts/setup.py            first-time setup\n"
            "  uv run python scripts/setup.py --force    regenerate .env\n"
            "  uv run python scripts/setup.py --no-db    use an existing database\n"
            "  uv run python scripts/setup.py --check    report only, change nothing\n"
        ),
    )
    parser.add_argument("--force", action="store_true", help="Regenerate .env.")
    parser.add_argument("--no-db", action="store_true", help="Do not start Postgres.")
    parser.add_argument("--require-docker", action="store_true", help="Fail if Docker is absent.")
    parser.add_argument("--full", action="store_true", help="Also run the frontend type check.")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Report what is missing without installing anything.",
    )
    args = parser.parse_args(argv)

    print("The Daily Tea — development setup")
    print(f"Repository: {ROOT}")
    if args.check:
        print("Mode: report only (--check); nothing will be installed")

    report = Report()

    if not check_prerequisites(report, require_docker=args.require_docker):
        return report_summary(report, 1)

    if args.check:
        # Report what would be installed, without doing it.
        for label, path in [
            ("Python dependencies", ROOT / ".venv"),
            ("Frontend dependencies", ROOT / "frontend" / "node_modules"),
            (".env", ROOT / ".env"),
        ]:
            if path.exists():
                report.ok(f"{label} present")
            else:
                report.note(f"{label} missing; run without --check to create it")
        return report_summary(report, 0 if not report.failed else 1)

    if not install_python(report):
        return report_summary(report, 1)
    if not install_node(report):
        return report_summary(report, 1)
    if not configure_env(report, force=args.force):
        return report_summary(report, 1)
    if not start_database(report, enabled=not args.no_db):
        return report_summary(report, 1)

    verified = verify(report, full=args.full)
    return report_summary(report, 0 if verified and not report.failed else 1)


def report_summary(report: Report, code: int) -> int:
    print("\n" + "=" * 72)
    print(f"Done: {len(report.done)}  Skipped: {len(report.skipped)}  Failed: {len(report.failed)}")
    if report.notes:
        print("\nNotes:")
        for note in report.notes:
            print(f"  - {note}")
    if report.failed:
        print("\nProblems:")
        for problem in report.failed:
            print(f"  - {problem}")

    if code == 0:
        print(
            "\nReady. Start the two development servers:\n"
            "\n"
            "  uv run uvicorn app.main:app --reload     # API on :8000\n"
            "  cd frontend && npm run dev               # Web on :5173\n"
            "\n"
            "Then open http://localhost:5173\n"
            "\n"
            "Before committing:  make verify-fast\n"
            "Notes for agents:   AGENTS.md\n"
            "Architecture:       docs/ARCHITECTURE.md"
        )
    else:
        print("\nFix the problems above, then run this script again.")
    print("=" * 72)
    return code


if __name__ == "__main__":
    sys.exit(main())
