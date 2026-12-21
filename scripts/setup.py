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

Two independent database choices, because they answer different questions:

* **Where the app connects** — a local Docker container, or a cloud/remote
  Postgres you already have. Cloud asks for a connection string; it never
  provisions anything and never needs a vendor API key.
* **Where the disposable test suite connects** — a local Docker database
  (`<db>_test`, created, reset and migrated so the §2 last-admin tests actually
  run), skipped entirely, or a URL you supply.

Docker is probed, pulled and started only when an answer needs it, and the
output names which answer required it. A cloud-only setup never invokes Docker,
even when it is not installed.

Exit codes: 0 ready, 1 something a human must fix.
"""

from __future__ import annotations

import argparse
import getpass
import os
import re
import shutil
import socket
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.probes import setup_readiness  # noqa: E402  # pyrefly: ignore[missing-import]

MIN_NODE_MAJOR = 26
DOCKER_HINT = "Docker Desktop, OrbStack, Colima or Podman"

TEST_DB_SUFFIX = "_test"
POOLER_PORT = "6543"
# Local container settings live in `.env.example`, which is the single source of
# truth for their defaults. Duplicating them here would let the two drift.
CONTAINER_KEYS = ("POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB", "POSTGRES_PORT")
FALLBACK_PORT = "5432"

APP_DB_LOCAL = "local"
APP_DB_CLOUD = "cloud"
APP_DB_NONE = "none"
TEST_DB_DOCKER = "docker"
TEST_DB_SKIP = "skip"
TEST_DB_URL = "url"


# =============================================================================
# Pure helpers (unit-tested in backend/tests/test_setup.py)
# =============================================================================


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
    """Return `url` with the password replaced by `***`.

    Never print a credentialed URL: §10 and docs/testing-and-deployment.md
    forbid logging secrets, and setup output is frequently pasted into issues.
    """
    parts = urlsplit(url)
    if "@" not in parts.netloc:
        return url
    credentials, host_port = parts.netloc.rsplit("@", 1)
    user = credentials.split(":", 1)[0]
    return urlunsplit((parts.scheme, f"{user}:***@{host_port}", parts.path, "", ""))


def postgres_url_problem(url: str) -> str | None:
    """Return a human-facing reason `url` is not a usable Postgres URL.

    Catches the corruption class a paste race produces: a tail of the URL
    spliced into the path. `urlsplit` parses that fine (host `db.tp`, path is
    a second URL), and a later DNS failure leaks the mangled string, so the
    path is checked explicitly. Returns `None` when the URL is syntactically
    usable; DNS reachability is checked separately by `host_reachable`.
    """
    try:
        parts = urlsplit(url)
        port = parts.port  # touches the port: raises ValueError on a bad authority
    except ValueError:
        return "unparsable port (typo?)"
    if not parts.scheme.startswith("postgres"):
        return f"not a postgresql:// URL (scheme {parts.scheme!r})"
    if not parts.hostname:
        return "no host"
    if port is not None and not 0 < port < 65536:
        return f"port {port} is out of range"
    if "@" in parts.path or "://" in parts.path:
        return "the path looks like a second URL was spliced into the paste"
    return None


def is_postgres_url(url: str) -> bool:
    """True for a URL the app can actually connect with."""
    return postgres_url_problem(url) is None


def host_reachable(url: str) -> str | None:
    """Return a reason string when the URL's host does not resolve, else `None`.

    DNS is the strongest signal a paste survived intact: the incident's
    mangled host (`db.tppostgresql`) is a syntactically valid name that only
    the resolver rejects. Not checked for flag-supplied URLs, where a DNS
    hiccup must not wedge a non-interactive run. Malformed authorities are
    reported by `postgres_url_problem`, not here.
    """
    host = urlsplit(url).hostname
    if not host:
        return "no host"
    try:
        socket.getaddrinfo(host, None)
    except socket.gaierror:
        return f"host {host} does not resolve"
    return None


def is_pooler_url(url: str) -> bool:
    """True when the URL points at a transaction-mode pooler port.

    A pooler cannot hold the session-level advisory lock migrations take, so
    `DATABASE_DIRECT_URL` must not point at one (§13).
    """
    try:
        return urlsplit(url).port == int(POOLER_PORT)
    except ValueError:
        return False


def set_env_value(content: str, key: str, value: str | None) -> str:
    """Set, or comment out, `KEY` in `.env` text while keeping every comment.

    `value=None` deactivates the key. Any duplicate active line is commented
    out, so `.env` never carries two live definitions of the same variable —
    the ambiguity that made the old hand-edited A/B switch error-prone.
    """
    pattern = re.compile(rf"^{re.escape(key)}=")
    out: list[str] = []
    replaced = False
    for line in content.splitlines():
        if pattern.match(line):
            if replaced or value is None:
                out.append(f"# {line}")
            else:
                out.append(f"{key}={value}")
                replaced = True
        else:
            out.append(line)
    if value is not None and not replaced:
        out.append(f"{key}={value}")
    text = "\n".join(out)
    return text + "\n" if content.endswith("\n") else text


def read_env(path: Path) -> dict[str, str]:
    """Return the active KEY=VALUE pairs from an `.env` file."""
    if not path.exists():
        return {}
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    return values


def local_defaults(*, current: dict[str, str], template: dict[str, str]) -> dict[str, str]:
    """Local container settings: `.env` overrides the committed template.

    Reading the template rather than holding literals keeps `.env.example` and
    this script from disagreeing about the development credentials.
    """
    merged = {key: template.get(key, "") for key in CONTAINER_KEYS}
    for key in CONTAINER_KEYS:
        if current.get(key):
            merged[key] = current[key]
    return {
        "user": merged["POSTGRES_USER"],
        "password": merged["POSTGRES_PASSWORD"],
        "db": merged["POSTGRES_DB"],
        "port": merged["POSTGRES_PORT"] or FALLBACK_PORT,
    }


def resolve_test_db_default(app_db: str) -> str:
    """The test database that needs no extra setup for a given app database.

    A local app database already implies a container, so the test database
    costs nothing. A cloud app database must not drag Docker in by default:
    the slow suite is optional and never gates a merge.
    """
    return TEST_DB_DOCKER if app_db == APP_DB_LOCAL else TEST_DB_SKIP


def install_command(
    tool: str,
    *,
    system: str,
    has_brew: bool,
    has_curl: bool,
    has_apt: bool,
    has_sudo: bool,
) -> list[str] | None:
    """The command to install `tool` on this machine, or None if no known method exists.

    Pure, so it is tested directly. `system` is `sys.platform`; the flags are
    which package managers are on PATH.
    """
    if tool == "uv":
        if has_brew:
            return ["brew", "install", "uv"]
        if has_curl:
            # The official one-line installer; a fixed string, never user input.
            return ["sh", "-c", "curl -LsSf https://astral.sh/uv/install.sh | sh"]
        return None
    if tool == "node":
        if has_brew:
            return ["brew", "install", "node"]
        if system.startswith("linux") and has_apt and has_sudo:
            return ["sudo", "apt-get", "install", "-y", "nodejs", "npm"]
        return None
    raise ValueError(f"unknown tool: {tool}")


def refresh_path() -> None:
    """Prepend the standard install locations so a fresh install is visible.

    The uv installer and Homebrew write binaries to these directories without
    touching the PATH of the shell that invoked them, so `shutil.which` cannot
    see them until the current process looks there.
    """
    current = os.environ.get("PATH", "").split(os.pathsep)
    for directory in ("~/.local/bin", "~/.cargo/bin", "/opt/homebrew/bin", "/usr/local/bin"):
        expanded = os.path.expanduser(directory)
        if os.path.isdir(expanded) and expanded not in current:
            current.insert(0, expanded)
    os.environ["PATH"] = os.pathsep.join(current)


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
    env: dict[str, str] | None = None,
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
        env=env,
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
# Prompting
# =============================================================================


def ask(prompt: str, default: str, hint: str | None = None) -> str:
    """Prompt for a value; Enter accepts `default`.

    The default is shown in brackets only when it is non-empty, and `hint`
    explains what the value is used for, so the prompt stands on its own.
    """
    if hint:
        print(f"      {hint}")
    label = f"{prompt} [{default}]" if default else prompt
    reply = input(f"  {label}: ").strip()
    return reply or default


def ask_secret(prompt: str, default: str, hint: str | None = None) -> str:
    """Prompt without echoing. Used for passwords and connection strings."""
    if hint:
        print(f"      {hint}")
    label = f"{prompt} [{default}]" if default else prompt
    reply = getpass.getpass(f"  {label}: ").strip()
    return reply or default


def ask_url(prompt: str, default: str, hint: str | None = None) -> str:
    """`ask_secret` plus validation and re-prompt for connection strings.

    A paste race can splice a second URL into the input; without this loop the
    mangled string would be written to `.env` and only fail later at migration
    time, leaking the bad host into the output.
    """
    while True:
        url = ask_secret(prompt, default, hint)
        problem = postgres_url_problem(url) or host_reachable(url)
        if problem is None:
            return url
        print(f"  {redact_url(url)} — {problem}")
        print("  Please paste the full connection string once, from the start.")


def ask_choice(title: str, options: list[tuple[str, str]], default: str) -> str:
    print(f"\n  {title}")
    for key, label in options:
        print(f"    [{key}] {label}")
    keys = ", ".join(key for key, _ in options)
    while True:
        reply = input(f"  Choose: {keys}  (Enter = {default}): ").strip()
        reply = (reply or default).lower()
        if any(key == reply for key, _ in options):
            return reply
        print(f"  Please enter one of: {keys}")


def ask_confirm(prompt: str, *, default: bool = True) -> bool:
    """Ask yes/no; Enter accepts `default`."""
    while True:
        reply = input(f"  {prompt} (y/n, Enter = {'yes' if default else 'no'}): ").strip().lower()
        if not reply:
            return default
        if reply in ("y", "yes"):
            return True
        if reply in ("n", "no"):
            return False
        print("  Please answer y or n.")


@dataclass(frozen=True)
class Choices:
    """The two database answers, plus why Docker is (or is not) needed."""

    app_db: str
    test_db: str
    test_db_explicit: bool
    local: dict[str, str]
    cloud_url: str
    direct_url: str
    test_url: str

    @property
    def needs_docker(self) -> bool:
        return self.app_db == APP_DB_LOCAL or self.test_db == TEST_DB_DOCKER

    @property
    def docker_reason(self) -> str:
        reasons = []
        if self.app_db == APP_DB_LOCAL:
            reasons.append("the app database is a local container")
        if self.test_db == TEST_DB_DOCKER:
            reasons.append("the test database is a local container")
        return "; ".join(reasons) if reasons else "no local container is needed"


def gather_choices(
    report: Report,
    *,
    args: argparse.Namespace,
    interactive: bool,
    current: dict[str, str],
) -> Choices:
    """Resolve the two database questions from flags, prompts, or defaults."""
    if args.db:
        app_db = args.db
    elif interactive:
        app_db = ask_choice(
            "Where should the app connect?",
            [
                (APP_DB_LOCAL, "Local Docker container"),
                (APP_DB_CLOUD, "Cloud / remote Postgres"),
                (APP_DB_NONE, "Leave my database configuration alone"),
            ],
            APP_DB_LOCAL,
        )
    else:
        app_db = APP_DB_LOCAL

    local = local_defaults(current=current, template=read_env(ROOT / ".env.example"))
    if app_db == APP_DB_LOCAL and not all(local[key] for key in ("user", "password", "db")):
        report.fail(
            ".env.example must define POSTGRES_USER, POSTGRES_PASSWORD and POSTGRES_DB; "
            "run `git checkout .env.example` to restore it"
        )
    cloud_url = args.database_url or ""
    direct_url = args.direct_database_url or ""

    if app_db == APP_DB_LOCAL and interactive:
        # One confirmation in the common case; the four fields only appear if
        # the user wants to change something.
        if not ask_confirm(
            f"Use the local container {local['user']} @ localhost:{local['port']}/"
            f"{local['db']} (password: ******)?"
        ):
            print("  Local container settings — press Enter to keep a value.")
            local["user"] = ask(
                "Postgres user", local["user"], "who owns the app database inside the container"
            )
            local["password"] = ask_secret(
                "Postgres password", local["password"], "stored in .env only; never echoed"
            )
            local["db"] = ask(
                "Database name", local["db"], "the app database; the test one gets a _test suffix"
            )
            local["port"] = ask(
                "Host port", local["port"], "port on your machine the container listens on"
            )
    elif (
        not args.db
        and app_db == APP_DB_LOCAL
        and not args.database_url
        and current.get("DATABASE_URL")
        and "localhost" not in current["DATABASE_URL"]
    ):
        # Non-interactive, no explicit --db: honour the configured URL by
        # treating it as cloud. An explicit `--db local` switches it back.
        app_db = APP_DB_CLOUD
        cloud_url = current["DATABASE_URL"]
        direct_url = current.get("DATABASE_DIRECT_URL", cloud_url)
        report.note(
            "non-interactive run: keeping the configured cloud database "
            f"({redact_url(cloud_url)}). Pass --db local to switch to the local container."
        )

    if app_db == APP_DB_CLOUD:
        if not cloud_url and interactive:
            cloud_url = ask_url(
                "Connection string",
                current.get("DATABASE_URL", ""),
                "format: postgresql://user:password@host:port/dbname (not echoed)",
            )
        if not cloud_url:
            report.fail("cloud database selected but no connection string was given")
        elif problem := postgres_url_problem(cloud_url):
            report.fail(f"not a Postgres connection string ({problem}): {redact_url(cloud_url)}")
            cloud_url = ""
        else:
            direct_url = direct_url or cloud_url
            if is_pooler_url(cloud_url) and not args.direct_database_url:
                # The migration URL defaults to the app URL below; we only warn,
                # never ask again, so a cloud user answers a single question.
                report.note(
                    "that URL is a transaction-mode pooler (port 6543). The app uses "
                    "it fine and migrations run against it too; it just will not "
                    "serialise concurrent runs. Pass --direct-database-url to point "
                    "migrations at a session-mode URL when that matters."
                )

    # --- test database -------------------------------------------------------
    if args.test_db_url:
        test_db = TEST_DB_URL
        test_db_explicit = True
    elif args.test_db:
        test_db = args.test_db
        test_db_explicit = True
    elif interactive:
        test_db = ask_choice(
            "Where should the disposable test suite connect?",
            [
                (TEST_DB_DOCKER, "Local Docker database (created, reset, migrated)"),
                (TEST_DB_SKIP, "Skip the slow suite (CI still runs it)"),
                (TEST_DB_URL, "A URL I supply"),
            ],
            resolve_test_db_default(app_db),
        )
        test_db_explicit = True
    else:
        test_db = resolve_test_db_default(app_db)
        test_db_explicit = False

    test_url = args.test_db_url or ""
    if test_db == TEST_DB_URL:
        if not test_url and interactive:
            test_url = ask_url(
                "Test database connection string",
                "",
                "format: postgresql://user:password@host:port/dbname — a throwaway database",
            )
        if not test_url or not is_postgres_url(test_url):
            report.fail(f"test database needs a valid Postgres URL: {redact_url(test_url)}")
            test_url = ""

    return Choices(
        app_db=app_db,
        test_db=test_db,
        test_db_explicit=test_db_explicit,
        local=local,
        cloud_url=cloud_url,
        direct_url=direct_url,
        test_url=test_url,
    )


# =============================================================================
# Steps
# =============================================================================


def ensure_tool(report: Report, tool: str, problem: str) -> bool:
    """Try to install `tool` after `problem`, then refresh PATH.

    Returns True only if the install command ran; the caller re-checks the
    tool, because a successful exit code is not proof the tool is usable.
    When no known method exists for this machine, the failure message carries
    the manual instructions so a human can finish it.
    """
    cmd = install_command(
        tool,
        system=sys.platform,
        has_brew=shutil.which("brew") is not None,
        has_curl=shutil.which("curl") is not None,
        has_apt=shutil.which("apt-get") is not None,
        has_sudo=shutil.which("sudo") is not None,
    )
    if cmd is None:
        report.fail(problem)
        if tool == "uv":
            print(
                "          Install:  curl -LsSf https://astral.sh/uv/install.sh | sh\n"
                "          Or:       brew install uv\n"
                "          Docs:     https://docs.astral.sh/uv/",
                file=sys.stderr,
            )
        else:
            print(
                f"          Install Node {MIN_NODE_MAJOR}+ from https://nodejs.org\n"
                "          Or (macOS):  brew install node",
                file=sys.stderr,
            )
        return False

    print(f"  installing {tool} ({problem})...")
    result = run(cmd, check=False)
    if result.returncode != 0:
        report.fail(f"installing {tool} failed (see output above)")
        return False
    refresh_path()
    return True


def check_prerequisites(report: Report, *, choices: Choices) -> bool:
    """Verify uv, node and npm, installing them when a known method exists.

    uv is normally installed by `scripts/setup.sh` before this script runs,
    since this script itself runs under `uv run`; the in-script attempt covers
    a direct `python scripts/setup.py` invocation. Docker is only inspected
    when an answer actually needs it.
    """
    print("\n[1/6] Prerequisites")
    ok = True

    # uv: installs and runs Python, so nothing else works without it.
    if shutil.which("uv") is None:
        ensure_tool(report, "uv", "uv is not installed")
        if shutil.which("uv") is None:
            report.fail("uv is still not installed after the install attempt")
            ok = False
        else:
            report.ok(f"uv installed ({capture(['uv', '--version'])})")
    else:
        version = capture(["uv", "--version"]) or "unknown"
        report.ok(f"uv ({version})")

    # Node: the frontend build and svelte-check both need it.
    def node_status() -> tuple[str | None, int]:
        version = capture(["node", "--version"])
        if version is None:
            return None, 0
        try:
            major = int(version.lstrip("v").split(".")[0])
        except ValueError:
            major = 0
        return version, major

    version, major = node_status()
    if version is None or major < MIN_NODE_MAJOR:
        problem = "node is not installed" if version is None else f"node {version} is too old"
        ensure_tool(report, "node", problem)
        version, major = node_status()
        if version is None or major < MIN_NODE_MAJOR:
            report.fail(
                f"node is still not usable after the install attempt; need {MIN_NODE_MAJOR}+"
            )
            ok = False
        else:
            report.ok(f"node installed ({version})")
    else:
        report.ok(f"node ({version})")

    if shutil.which("npm") is None:
        # npm ships with Node, so reinstalling Node is the known method.
        ensure_tool(report, "node", "npm is not installed")
        if shutil.which("npm") is None:
            report.fail("npm is not installed (it normally ships with Node)")
            ok = False
        else:
            report.ok(f"npm installed ({capture(['npm', '--version'])})")
    else:
        report.ok(f"npm ({capture(['npm', '--version'])})")

    # Docker: only when a chosen answer needs a local container.
    if not choices.needs_docker:
        report.skip(f"docker not needed — {choices.docker_reason}")
        return ok

    if shutil.which("docker") is None:
        report.fail(f"docker is not installed; try {DOCKER_HINT}")
        print(
            f"          Needed because {choices.docker_reason}.\n"
            "          Use --db cloud and --test-db skip to avoid Docker entirely.",
            file=sys.stderr,
        )
        return False

    report.ok(f"docker ({capture(['docker', '--version'])})")
    # Installed is not the same as running: a stopped daemon fails later with a
    # confusing error.
    if capture(["docker", "info"]) is None:
        report.fail(
            "docker is installed but not running. Start Docker Desktop or "
            "OrbStack, then run this script again."
        )
        return False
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
    # --no-audit: setup must not block on the advisory endpoint, which stalls for
    # minutes when it is degraded. Auditing is a CI gate, not an install step.
    result = run(["npm", "ci", "--no-audit", "--no-fund"], cwd=frontend, check=False)
    if result.returncode != 0:
        report.fail("npm ci failed (see output above)")
        return False
    report.ok("frontend dependencies installed from package-lock.json")
    return True


def configure_env(report: Report, *, choices: Choices, force: bool) -> bool:
    """Create `.env` from the template, then write the chosen database settings."""
    print("\n[4/6] Configuration")
    env = ROOT / ".env"
    example = ROOT / ".env.example"

    if not example.exists():
        report.fail(".env.example is missing")
        return False

    if env.exists() and not force:
        report.skip(".env exists (pass --force to regenerate it)")
    else:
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

    content = env.read_text()

    if choices.app_db == APP_DB_LOCAL:
        local = choices.local
        for key, value in (
            ("POSTGRES_USER", local["user"]),
            ("POSTGRES_PASSWORD", local["password"]),
            ("POSTGRES_DB", local["db"]),
            ("POSTGRES_PORT", local["port"]),
        ):
            content = set_env_value(content, key, value)
        app_url = compose_database_url(
            local["user"], local["password"], "localhost", local["port"], local["db"]
        )
        content = set_env_value(content, "DATABASE_URL", app_url)
        content = set_env_value(content, "DATABASE_DIRECT_URL", app_url)
        report.ok(f"app database: local container ({redact_url(app_url)})")
    elif choices.app_db == APP_DB_CLOUD:
        content = set_env_value(content, "DATABASE_URL", choices.cloud_url)
        content = set_env_value(content, "DATABASE_DIRECT_URL", choices.direct_url)
        report.ok(f"app database: cloud ({redact_url(choices.cloud_url)})")
    else:
        report.skip("app database configuration left unchanged")

    if choices.test_db == TEST_DB_DOCKER:
        local = choices.local
        test_url = compose_database_url(
            local["user"],
            local["password"],
            "localhost",
            local["port"],
            f"{local['db']}{TEST_DB_SUFFIX}",
        )
        content = set_env_value(content, "TEST_DATABASE_URL", test_url)
        report.ok(f"test database: local container ({redact_url(test_url)})")
    elif choices.test_db == TEST_DB_URL:
        content = set_env_value(content, "TEST_DATABASE_URL", choices.test_url)
        report.ok(f"test database: supplied URL ({redact_url(choices.test_url)})")
    else:
        content = set_env_value(content, "TEST_DATABASE_URL", None)
        report.note(
            "the slow test suite will skip (no TEST_DATABASE_URL). It covers "
            "repositories, auth, sessions, migrations and the §2 last-admin "
            "guardrail; CI runs it with its own Postgres."
        )

    env.write_text(content)
    env.chmod(0o600)
    return True


def local_container_id() -> str | None:
    """The running Postgres container id, or None."""
    return capture(["docker", "compose", "ps", "-q", "postgres"], cwd=ROOT)


def start_local_container(report: Report) -> bool:
    """Pull, start and health-wait the local Postgres container."""
    print("  fetching postgres:17 image...")
    result = run(["docker", "compose", "pull", "postgres"], cwd=ROOT, check=False)
    if result.returncode != 0:
        report.fail("could not fetch the postgres image (see output above)")
        return False

    result = run(["docker", "compose", "up", "-d", "postgres"], cwd=ROOT, check=False)
    if result.returncode != 0:
        report.fail("docker compose up failed (see output above)")
        return False

    # "started" is not "ready". Wait for the healthcheck, because the next
    # command a developer runs will connect immediately.
    print("  waiting for Postgres to report healthy...")
    import time

    for _ in range(30):
        container = local_container_id()
        status = None
        if container:
            status = capture(
                ["docker", "inspect", "--format", "{{.State.Health.Status}}", container]
            )
        if status == "healthy":
            report.ok("Postgres container is running and healthy")
            return True
        time.sleep(2)

    report.note("Postgres did not report healthy within 60s; check `docker compose logs postgres`")
    return True


def apply_migrations(report: Report, url: str, *, label: str) -> bool:
    """Run migrations against `url` via an env override.

    Environment variables take precedence over `.env` in pydantic-settings, so
    the override wins without rewriting the file.
    """
    env = {**os.environ, "DATABASE_URL": url, "DATABASE_DIRECT_URL": url}
    result = run(["uv", "run", "python", "scripts/migrate.py"], cwd=ROOT, check=False, env=env)
    if result.returncode != 0:
        report.fail(f"migrations failed on {label} ({redact_url(url)})")
        return False
    report.ok(f"migrations applied to {label}")
    return True


def provision_test_database(report: Report, choices: Choices) -> bool:
    """Create, reset and migrate the disposable test database."""
    local = choices.local
    if choices.test_db == TEST_DB_URL:
        return apply_migrations(report, choices.test_url, label="the supplied test database")

    name = f"{local['db']}{TEST_DB_SUFFIX}"
    # Reset so the last-admin tests run instead of skipping on a leftover admin.
    # One statement per `-c`: PostgreSQL wraps a multi-statement simple query in
    # an implicit transaction, and DROP DATABASE cannot run inside one.
    result = run(
        [
            "docker",
            "compose",
            "exec",
            "-T",
            "postgres",
            "psql",
            "-U",
            local["user"],
            "-d",
            "postgres",
            "-c",
            f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE);',
            "-c",
            f'CREATE DATABASE "{name}" OWNER "{local["user"]}";',
        ],
        cwd=ROOT,
        check=False,
    )
    if result.returncode != 0:
        report.fail(f"could not create the {name} database (see output above)")
        return False
    report.ok(f"reset the {name} test database")

    test_url = compose_database_url(
        local["user"], local["password"], "localhost", local["port"], name
    )
    return apply_migrations(report, test_url, label="the test database")


def setup_databases(report: Report, *, choices: Choices, test_db_enabled: bool) -> bool:
    """Bring up whatever the two answers require."""
    print("\n[5/6] Databases")

    if test_db_enabled and not choices.needs_docker and not choices.test_db_explicit:
        report.note("no local container is needed for this configuration")

    if choices.needs_docker:
        started = start_local_container(report)
    else:
        report.skip(f"no local container needed — {choices.docker_reason}")
        started = True
    if not started:
        return False

    # Prove a remote URL works now rather than failing later with a typo.
    cloud_ok = choices.app_db != APP_DB_CLOUD or apply_migrations(
        report, choices.direct_url, label="the cloud database"
    )
    if not cloud_ok:
        return False

    if choices.test_db == TEST_DB_URL:
        return provision_test_database(report, choices)
    if choices.test_db == TEST_DB_DOCKER:
        if not test_db_enabled:
            report.skip("test database skipped (--no-db)")
            return True
        return provision_test_database(report, choices)
    report.skip("test database skipped; the slow suite will not run locally")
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
        ("Python imports", ["uv", "run", "python", "-c", setup_readiness.IMPORTS], ROOT),
        ("Fast tests", ["uv", "run", "pytest", "-q"], ROOT),
        ("Architecture contracts", ["uv", "run", "import-linter", "lint"], ROOT),
    ]
    if full:
        checks.append(("Frontend type check", ["npm", "run", "check"], ROOT / "frontend"))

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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Set up a development environment for The Daily Tea.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  uv run python scripts/setup.py            first-time setup (asks)\n"
            "  uv run python scripts/setup.py --db cloud --database-url postgresql://...\n"
            "  uv run python scripts/setup.py --db local --test-db docker\n"
            "  uv run python scripts/setup.py --db cloud --test-db skip   no Docker\n"
            "  uv run python scripts/setup.py --force    regenerate .env\n"
            "  uv run python scripts/setup.py --check    report only, change nothing\n"
        ),
    )
    parser.add_argument("--force", action="store_true", help="Regenerate .env.")
    parser.add_argument(
        "--db",
        choices=[APP_DB_LOCAL, APP_DB_CLOUD, APP_DB_NONE],
        help="Where the app connects. Default: ask, else local.",
    )
    parser.add_argument(
        "--database-url",
        help="Cloud/remote Postgres URL. Implies --db cloud.",
    )
    parser.add_argument(
        "--direct-database-url",
        help="Session-mode URL for migrations; defaults to the main URL.",
    )
    parser.add_argument(
        "--test-db",
        choices=[TEST_DB_DOCKER, TEST_DB_SKIP, TEST_DB_URL],
        help="Where the disposable test suite connects. Default: ask, else derived.",
    )
    parser.add_argument(
        "--test-db-url",
        help="URL for the test database. Implies --test-db url.",
    )
    parser.add_argument(
        "--no-db",
        action="store_true",
        help="Leave the database alone (alias for --db none).",
    )
    parser.add_argument(
        "--no-input",
        action="store_true",
        help="Never prompt; use the flags and their defaults.",
    )
    parser.add_argument("--full", action="store_true", help="Also run the frontend type check.")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Report what is missing without installing anything.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.no_db and not args.db:
        args.db = APP_DB_NONE
    if args.database_url and not args.db:
        args.db = APP_DB_CLOUD
    if args.test_db_url and not args.test_db:
        args.test_db = TEST_DB_URL

    print("The Daily Tea — development setup")
    print(f"Repository: {ROOT}")
    if args.check:
        print("Mode: report only (--check); nothing will be installed")

    report = Report()

    # Prompt only for a human at a terminal: a piped or agent-driven run must
    # never block on stdin.
    interactive = sys.stdin.isatty() and not args.check and not args.no_input
    current = read_env(ROOT / ".env")

    if interactive:
        print("\nTwo questions decide which databases this checkout uses.")
    choices = gather_choices(report, args=args, interactive=interactive, current=current)
    if report.failed:
        return report_summary(report, 1)

    if not check_prerequisites(report, choices=choices):
        return report_summary(report, 1)

    if args.check:
        for finding in setup_readiness.findings(ROOT):
            if finding.ready:
                report.ok(finding.message)
            else:
                report.fail(finding.message)
        return report_summary(report, 0 if not report.failed else 1)

    if args.no_db:
        # `--db none` already routes around every database step in
        # configure_env and setup_databases; nothing else changes.
        report.note("database configuration and containers left untouched (--no-db)")

    if not install_python(report):
        return report_summary(report, 1)
    if not install_node(report):
        return report_summary(report, 1)
    if not configure_env(report, choices=choices, force=args.force):
        return report_summary(report, 1)
    if not setup_databases(report, choices=choices, test_db_enabled=True):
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
            "\nReady. Start the three development servers:\n"
            "\n"
            "  uv run uvicorn app.main:create_app --factory --reload  # API on :8000\n"
            "  cd frontend && npm run dev               # Web on :5173\n"
            "  make dev-worker                          # Worker (queued jobs, first edition)\n"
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
