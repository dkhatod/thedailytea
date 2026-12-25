"""Tests for `scripts/setup.py`.

The pure helpers decide what lands in `.env` and whether Docker is required, so
they are tested directly rather than through a subprocess. `scripts/` is not an
importable package, so the module is loaded by path (`test_migrate.py` drives
its script as a subprocess instead, because it needs a real database).
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[2]
SETUP_PATH = REPO / "scripts" / "setup.py"


def _load_setup():
    spec = importlib.util.spec_from_file_location("tdt_setup", SETUP_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    # Register before exec: `@dataclass` resolves the defining module through
    # `sys.modules`, and fails with AttributeError if it is absent.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


setup = _load_setup()
setup_db = sys.modules["scripts.setup_db"]  # loaded by setup's import of the URL owner

# --------------------------------------------------------------- URL building


def test_compose_database_url_builds_a_usable_url() -> None:
    url = setup_db.compose_database_url("u", "p", "localhost", "5432", "dailytea")
    assert url == "postgresql://u:p@localhost:5432/dailytea"
    assert setup.is_postgres_url(url)


@pytest.mark.parametrize(
    ("password", "expected"),
    [
        ("p@ss", "p%40ss"),
        ("p/ss", "p%2Fss"),
        ("p:ss", "p%3Ass"),
        ("p ss", "p%20ss"),
    ],
)
def test_compose_database_url_encodes_the_password(password: str, expected: str) -> None:
    """An unescaped `@` or `/` moves the host into the password.

    This is the difference between "authentication failed" and "connected to
    the wrong server", so each reserved character is pinned.
    """
    url = setup_db.compose_database_url("u", password, "localhost", "5432", "d")
    assert f"u:{expected}@localhost:5432/d" in url


def test_compose_database_url_encodes_database_names_with_spaces() -> None:
    url = setup_db.compose_database_url("u", "p", "h", "5432", "my db")
    assert url.endswith("/my%20db")
    assert setup.is_postgres_url(url)


# ------------------------------------------------------------------- redaction


def test_redact_url_hides_the_password() -> None:
    assert setup_db.redact_url("postgresql://u:secret@h:5432/d") == "postgresql://u:***@h:5432/d"


def test_redact_url_preserves_a_url_without_credentials() -> None:
    url = "postgresql://h:5432/d"
    assert setup_db.redact_url(url) == url


def test_redact_url_hides_a_password_containing_a_colon() -> None:
    """`rsplit("@")` rather than `split(":")`: passwords may contain colons."""
    redacted = setup_db.redact_url("postgresql://u:a:b@h:5432/d")
    assert "a:b" not in redacted
    assert redacted == "postgresql://u:***@h:5432/d"


# ------------------------------------------------------------------ validation


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://u:p@h:5432/d",
        "postgresql+asyncpg://u:p@h:5432/d",
    ],
)
def test_is_postgres_url_accepts_postgres_schemes(url: str) -> None:
    assert setup.is_postgres_url(url)


@pytest.mark.parametrize(
    "url",
    [
        "",
        "not-a-url",
        "mysql://u:p@h:3306/d",
        "http://example.com",
        "postgresql://",
    ],
)
def test_is_postgres_url_rejects_other_schemes_and_empty_input(url: str) -> None:
    assert not setup.is_postgres_url(url)


def test_is_postgres_url_rejects_an_unparsable_port_without_raising() -> None:
    """A typo must be reported as a bad URL, not as a traceback."""
    assert not setup.is_postgres_url("postgresql://u:p@h:notaport/d")


def test_problem_is_none_for_a_usable_url() -> None:
    assert setup.postgres_url_problem("postgresql://u:p@h:5432/d") is None


def test_problem_reports_a_spliced_second_url() -> None:
    """A paste race can land the tail of the URL in the path: `urlsplit`
    parses that fine (host `db.tp`, path is a second URL), so the check must
    look past the port. The mangled string is the one from the incident."""
    url = (
        "postgresql://u:pw@db.tppostgresql://u:pw@db.tprmzqykebdgnwfqcxwa.supabase.co:5432/postgres"
    )
    problem = setup.postgres_url_problem(url)
    assert problem is not None
    assert "paste" in problem


def test_problem_reports_other_flaws() -> None:
    assert "not a postgresql" in setup.postgres_url_problem("mysql://u:p@h:3306/d")
    assert "no host" in setup.postgres_url_problem("postgresql://")
    assert "port" in setup.postgres_url_problem("postgresql://u:p@h:99999/d")
    assert "port" in setup.postgres_url_problem("postgresql://u:p@h:notaport/d")


def test_host_reachable_reports_a_dead_hostname(monkeypatch) -> None:
    def boom(host: str, port: int) -> None:
        import socket

        raise socket.gaierror(8, "nodename nor servname provided, or not known")

    monkeypatch.setattr(setup.socket, "getaddrinfo", boom)
    assert "does not resolve" in setup.host_reachable("postgresql://u:p@db.tppostgresql:5432/d")


def test_host_reachable_passes_when_dns_resolves(monkeypatch) -> None:
    monkeypatch.setattr(setup.socket, "getaddrinfo", lambda host, port: [()])
    assert setup.host_reachable("postgresql://u:p@db.tprmzq.example:5432/d") is None


def test_ask_url_reprompts_after_a_bad_paste(monkeypatch) -> None:
    """A spliced paste must not be returned; the user gets to try again."""
    bad = "postgresql://u:pw@db.tppostgresql://u:pw@db.tprmzq.example:5432/d"
    good = "postgresql://u:pw@db.tprmzq.example:5432/d"
    answers = iter([bad, good])
    monkeypatch.setattr(setup, "ask_secret", lambda *a, **k: next(answers))
    monkeypatch.setattr(setup, "host_reachable", lambda url: "nope" if url == bad else None)
    assert setup.ask_url("Connection string", "", "format: postgresql://…") == good


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("postgresql://u:p@h:6543/d", True),
        ("postgresql://u:p@h:5432/d", False),
        ("postgresql://u:p@h/d", False),
        ("postgresql://u:p@h:notaport/d", False),
    ],
)
def test_is_pooler_url_detects_the_transaction_pooler_port(url: str, expected: bool) -> None:
    assert setup.is_pooler_url(url) is expected


# ---------------------------------------------------------------- .env editing


def test_set_env_value_replaces_an_active_line() -> None:
    assert setup.set_env_value("A=1\nB=2\n", "A", "9") == "A=9\nB=2\n"


def test_set_env_value_appends_a_missing_key() -> None:
    assert setup.set_env_value("B=2\n", "A", "9") == "B=2\nA=9\n"


def test_set_env_value_comments_out_when_value_is_none() -> None:
    assert setup.set_env_value("A=1\nB=2\n", "A", None) == "# A=1\nB=2\n"


def test_set_env_value_collapses_duplicate_active_lines() -> None:
    """`.env` must never hold two live definitions of one variable.

    This is the ambiguity that made the old hand-swapped A/B database lines
    fail silently.
    """
    assert setup.set_env_value("A=1\nA=2\n", "A", "3") == "A=3\n# A=2\n"


def test_set_env_value_keeps_comments_and_other_lines() -> None:
    content = "# a comment\nA=1\n\n# another\n"
    result = setup.set_env_value(content, "A", "2")
    assert result == "# a comment\nA=2\n\n# another\n"


def test_set_env_value_does_not_match_a_longer_key() -> None:
    assert setup.set_env_value("AB=1\n", "A", "2") == "AB=1\nA=2\n"


def test_set_env_value_preserves_a_missing_trailing_newline() -> None:
    assert setup.set_env_value("A=1", "A", "2") == "A=2"


# -------------------------------------------------------------------- read_env


def test_read_env_skips_comments_and_blank_lines(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("# comment\n\nA=1\n# B=2\nC=three=four\n", encoding="utf-8")
    assert setup.read_env(env) == {"A": "1", "C": "three=four"}


def test_read_env_returns_empty_for_a_missing_file(tmp_path: Path) -> None:
    assert setup.read_env(tmp_path / "nope") == {}


# --------------------------------------------------------------------- defaults


def test_resolve_test_db_default_follows_the_app_database() -> None:
    """A local app database implies a container; a cloud one must not."""
    assert setup.resolve_test_db_default(setup.APP_DB_LOCAL) == setup.TEST_DB_DOCKER
    assert setup.resolve_test_db_default(setup.APP_DB_CLOUD) == setup.TEST_DB_SKIP
    assert setup.resolve_test_db_default(setup.APP_DB_NONE) == setup.TEST_DB_SKIP


def test_local_defaults_come_from_the_template() -> None:
    template = {
        "POSTGRES_USER": "tu",
        "POSTGRES_PASSWORD": "tp",
        "POSTGRES_DB": "td",
        "POSTGRES_PORT": "5555",
    }
    assert setup.local_defaults(current={}, template=template) == {
        "user": "tu",
        "password": "tp",
        "db": "td",
        "port": "5555",
    }


def test_local_defaults_prefer_the_current_env() -> None:
    template = {"POSTGRES_USER": "tu", "POSTGRES_PASSWORD": "tp", "POSTGRES_DB": "td"}
    current = {"POSTGRES_USER": "cu", "POSTGRES_PASSWORD": "cp", "POSTGRES_DB": "cd"}
    result = setup.local_defaults(current=current, template=template)
    assert result["user"] == "cu"
    assert result["password"] == "cp"
    assert result["db"] == "cd"
    assert result["port"] == setup.FALLBACK_PORT


def test_env_example_defines_every_container_key() -> None:
    """`local_defaults` reads these, so a typo in the template breaks setup."""
    template = setup.read_env(REPO / ".env.example")
    for key in setup.CONTAINER_KEYS:
        assert template.get(key), f".env.example must define {key}"


def test_env_example_defaults_match_compose() -> None:
    """compose.yaml reads POSTGRES_*; the template must supply usable values."""
    template = setup.read_env(REPO / ".env.example")
    assert template["POSTGRES_USER"] == "dailytea"
    assert template["POSTGRES_DB"] == "dailytea"


# --------------------------------------------------------------- tool install


def _cmd(tool: str, **env: bool | str) -> list[str] | None:
    base: dict[str, bool | str] = {
        "system": "darwin",
        "has_brew": True,
        "has_curl": True,
        "has_apt": False,
        "has_sudo": False,
    }
    base.update(env)
    return setup.install_command(tool, **base)


def test_install_command_prefers_brew_over_the_installer() -> None:
    assert _cmd("uv") == ["brew", "install", "uv"]
    assert _cmd("node") == ["brew", "install", "node"]


def test_install_command_uv_falls_back_to_the_official_installer() -> None:
    cmd = _cmd("uv", has_brew=False, system="linux", has_apt=True, has_sudo=True)
    assert cmd is not None and "astral.sh/uv/install.sh" in cmd[-1]


def test_install_command_node_uses_apt_on_linux_only() -> None:
    assert _cmd("node", system="linux", has_brew=False, has_apt=True, has_sudo=True) == [
        "sudo",
        "apt-get",
        "install",
        "-y",
        "nodejs",
        "npm",
    ]
    # Without sudo (or on macOS without brew) there is no non-interactive way in.
    assert _cmd("node", system="linux", has_brew=False, has_apt=True, has_sudo=False) is None
    assert _cmd("node", has_brew=False) is None


def test_install_command_returns_none_when_no_method_exists() -> None:
    result = _cmd(
        "uv",
        has_brew=False,
        has_curl=False,
        has_apt=True,
        has_sudo=True,
        system="linux",
    )
    assert result is None


def test_install_command_rejects_an_unknown_tool() -> None:
    with pytest.raises(ValueError):
        _cmd("docker")


# ---------------------------------------------------------------------- choices


def _choices(**overrides: object) -> Any:
    """A `Choices` instance. `setup` is loaded dynamically, so its types are not
    statically visible here."""
    base = {
        "app_db": setup.APP_DB_LOCAL,
        "test_db": setup.TEST_DB_DOCKER,
        "test_db_explicit": True,
        "local": {"user": "u", "password": "p", "db": "d", "port": "5432"},
        "cloud_url": "",
        "direct_url": "",
        "test_url": "",
    }
    return setup.Choices(**{**base, **overrides})


@pytest.mark.parametrize(
    ("app_db", "test_db", "expected"),
    [
        (setup.APP_DB_LOCAL, setup.TEST_DB_DOCKER, True),
        (setup.APP_DB_LOCAL, setup.TEST_DB_SKIP, True),
        (setup.APP_DB_CLOUD, setup.TEST_DB_DOCKER, True),
        (setup.APP_DB_CLOUD, setup.TEST_DB_SKIP, False),
        (setup.APP_DB_NONE, setup.TEST_DB_SKIP, False),
    ],
)
def test_needs_docker_is_true_only_when_a_container_is_required(
    app_db: str, test_db: str, expected: bool
) -> None:
    """The whole point: a cloud-only setup never inspects Docker."""
    assert _choices(app_db=app_db, test_db=test_db).needs_docker is expected


def test_docker_reason_names_the_answer_that_required_it() -> None:
    cloud_app = _choices(app_db=setup.APP_DB_CLOUD, test_db=setup.TEST_DB_DOCKER)
    assert "test database" in cloud_app.docker_reason
    assert "app database" not in cloud_app.docker_reason

    local_app = _choices(app_db=setup.APP_DB_LOCAL, test_db=setup.TEST_DB_SKIP)
    assert "app database" in local_app.docker_reason

    neither = _choices(app_db=setup.APP_DB_CLOUD, test_db=setup.TEST_DB_SKIP)
    assert neither.docker_reason == "no local container is needed"


def test_a_pooled_cloud_url_defaults_direct_without_a_second_prompt(monkeypatch) -> None:
    """Cloud + pooler must not ask for a URL twice.

    The migration URL simply defaults to the app URL; the only thing that
    changes is a note. Only the app connection string is ever prompted.
    """
    report = setup.Report()
    prompts: list[str] = []

    def ask_url(prompt: str, default: str, hint: str | None = None) -> str:
        prompts.append(prompt)
        return "postgresql://u:p@h:6543/d"

    monkeypatch.setattr(setup, "ask_url", ask_url)
    args = setup.build_parser().parse_args(["--db", "cloud", "--test-db", "skip"])
    choices = setup.gather_choices(report, args=args, interactive=True, current={})

    assert prompts == ["Connection string"]
    assert choices.direct_url == "postgresql://u:p@h:6543/d"
    assert any("pooler" in note.lower() for note in report.notes)


# ------------------------------------------------------------------------- CLI


def _run_setup(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - fixed argv, no shell
        [sys.executable, str(SETUP_PATH), *args],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=False,
        stdin=subprocess.DEVNULL,
    )


def test_help_exits_zero() -> None:
    result = _run_setup("--help")
    assert result.returncode == 0
    assert "--test-db" in result.stdout


def test_cloud_skip_never_probes_docker() -> None:
    """The gate this whole change exists for.

    With a cloud app database and no test database, Docker must be skipped
    outright — reported as "docker not needed", not probed and not started.
    """
    result = _run_setup(
        "--db",
        "cloud",
        "--database-url",
        "postgresql://u:p@db.example.com:5432/postgres",
        "--test-db",
        "skip",
        "--check",
    )
    assert "docker not needed" in result.stdout
    assert "docker not installed" not in result.stderr


def test_cloud_without_a_connection_string_fails_clearly() -> None:
    result = _run_setup("--db", "cloud", "--test-db", "skip", "--check")
    assert result.returncode == 1
    assert "no connection string" in result.stderr


def test_a_non_postgres_connection_string_is_rejected() -> None:
    result = _run_setup("--db", "cloud", "--database-url", "mysql://u:p@h:3306/d", "--check")
    assert result.returncode == 1
    assert "not a Postgres connection string" in result.stderr


def test_credentials_are_never_printed() -> None:
    """No secret may reach stdout or stderr, on either path."""
    secret = "hunter2"

    # A rejected URL is echoed back to explain the failure, so it must be
    # redacted, not raw.
    rejected = _run_setup(
        "--db", "cloud", "--database-url", f"mysql://user:{secret}@h:3306/d", "--check"
    )
    combined = rejected.stdout + rejected.stderr
    assert secret not in combined
    assert "***" in combined

    # An accepted cloud URL is not echoed in --check mode at all.
    accepted = _run_setup(
        "--db",
        "cloud",
        "--database-url",
        f"postgresql://user:{secret}@db.example.com:5432/postgres",
        "--test-db",
        "skip",
        "--check",
    )
    assert secret not in accepted.stdout + accepted.stderr
