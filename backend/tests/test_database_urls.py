"""The disposable test database URL: one owner, password intact, explicit skips.

The #155 CI failure came from SQLAlchemy's `URL.__str__`, which masks the password as
`***`. A local Postgres with trust auth accepted the masked DSN; CI's SCRAM auth refused it.
These tests pin the safe renderer, the no-fallback lookup, the marker-gated skip contract and
a static guard that refuses any future `str(<SQLAlchemy URL>)` in test or script code.
"""

from __future__ import annotations

import ast
import re
import textwrap
from collections.abc import Mapping, Sequence
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.pool import NullPool

import tests.db_server as db_server
import tests.db_urls as db_urls

TESTS = Path(__file__).resolve().parent
ROOT = TESTS.parents[1]
SCAN_ROOTS = (TESTS, ROOT / "scripts", ROOT / "harness" / "tests")
SELF = Path(__file__).resolve()
INTENTIONAL_MASKED_LINES = frozenset(
    {
        'assert str(url) == "postgresql+psycopg://u:***@db.example:5432/dailytea_test"',
    }
)

URL_PRODUCERS = frozenset(
    {
        "make_url",
        "parse_test_url",
        "sync_test_url_or_none",
        "sync_test_url",
        "require_test_url",
    }
)
ENGINE_PRODUCERS = frozenset(
    {
        "create_engine",
        "create_async_engine",
        "create_sync_engine_from_settings",
        "create_async_engine_from_settings",
    }
)
URL_CONTEXT_PRODUCERS = frozenset({"scratch_database", "migration_database"})


def _call_name(node: ast.Call) -> str:
    func = node.func
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return ""


def _is_url_annotation(node: ast.expr | None) -> bool:
    if node is None:
        return False
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value == "URL" or node.value.endswith(".URL")
    if isinstance(node, ast.Name):
        return node.id == "URL"
    if isinstance(node, ast.Attribute):
        return node.attr == "URL"
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        return _is_url_annotation(node.left) or _is_url_annotation(node.right)
    if isinstance(node, ast.Subscript):
        return _is_url_annotation(node.slice)
    return False


def _url_expression(
    node: ast.expr, url_vars: set[str], engine_vars: set[str], producers: frozenset[str]
) -> bool:
    if isinstance(node, ast.Name):
        return node.id in url_vars
    if isinstance(node, ast.Attribute) and node.attr == "url" and isinstance(node.value, ast.Name):
        return node.value.id in engine_vars
    if isinstance(node, ast.Call):
        name = _call_name(node)
        if name in producers:
            return True
        if isinstance(node.func, ast.Attribute) and node.func.attr == "set":
            return _url_expression(node.func.value, url_vars, engine_vars, producers)
        return False
    if isinstance(node, ast.IfExp):
        return _url_expression(node.body, url_vars, engine_vars, producers) or _url_expression(
            node.orelse, url_vars, engine_vars, producers
        )
    return False


def _own_nodes(body: list[ast.stmt]):
    stack: list[ast.AST] = list(body)
    while stack:
        node = stack.pop(0)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            continue
        yield node
        stack.extend(ast.iter_child_nodes(node))


def _scope_vars(
    body: list[ast.stmt],
    parameters: list[ast.arg],
    producers: frozenset[str],
    seed_urls: set[str] | None = None,
    seed_engines: set[str] | None = None,
) -> tuple[set[str], set[str]]:
    url_vars = set(seed_urls or ())
    engine_vars = set(seed_engines or ())
    for arg in parameters:
        if _is_url_annotation(arg.annotation):
            url_vars.add(arg.arg)
    changed = True
    while changed:
        changed = False
        for node in _own_nodes(body):
            if isinstance(node, ast.Assign):
                names = [t.id for t in node.targets if isinstance(t, ast.Name)]
                value = node.value
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                names = [node.target.id]
                value = node.value
            elif isinstance(node, ast.withitem) and isinstance(node.optional_vars, ast.Name):
                names = [node.optional_vars.id]
                value = node.context_expr
            else:
                continue
            if value is None:
                continue
            for name in names:
                if name in url_vars or name in engine_vars:
                    continue
                if isinstance(value, ast.Call) and _call_name(value) in ENGINE_PRODUCERS:
                    engine_vars.add(name)
                    changed = True
                elif (
                    isinstance(value, ast.Call) and _call_name(value) in URL_CONTEXT_PRODUCERS
                ) or _url_expression(value, url_vars, engine_vars, producers):
                    url_vars.add(name)
                    changed = True
    return url_vars, engine_vars


def _scope_violations(
    body: list[ast.stmt],
    url_vars: set[str],
    engine_vars: set[str],
    producers: frozenset[str],
    relative: str,
) -> list[str]:
    found: list[str] = []
    for node in _own_nodes(body):
        if (
            isinstance(node, ast.Call)
            and _call_name(node) == "str"
            and len(node.args) == 1
            and not node.keywords
            and _url_expression(node.args[0], url_vars, engine_vars, producers)
        ):
            found.append(
                f"{relative}:{node.lineno}: `str(<SQLAlchemy URL>)` masks the password as"
                " `***`; render with `db_urls.dsn(url)`"
            )
        elif isinstance(node, ast.JoinedStr):
            if any(
                isinstance(part, ast.FormattedValue)
                and _url_expression(part.value, url_vars, engine_vars, producers)
                for part in node.values
            ):
                found.append(
                    f"{relative}:{node.lineno}: an f-string of a SQLAlchemy URL masks the"
                    " password as `***`; render with `db_urls.dsn(url)`"
                )
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "format"
            and any(
                _url_expression(arg, url_vars, engine_vars, producers)
                for arg in (*node.args, *(keyword.value for keyword in node.keywords))
            )
        ):
            found.append(
                f"{relative}:{node.lineno}: formatting a SQLAlchemy URL masks the password"
                " as `***`; render with `db_urls.dsn(url)`"
            )
        elif (
            isinstance(node, ast.BinOp)
            and isinstance(node.op, ast.Mod)
            and _url_expression(node.right, url_vars, engine_vars, producers)
        ):
            found.append(
                f"{relative}:{node.lineno}: %-formatting a SQLAlchemy URL masks the password"
                " as `***`; render with `db_urls.dsn(url)`"
            )
    return found


def _allowed_self_lines(path: Path, text: str) -> set[int]:
    if path.resolve() != SELF:
        return set()
    return {
        number
        for number, line in enumerate(text.splitlines(), 1)
        if line.strip() in INTENTIONAL_MASKED_LINES
    }


def _kept(violations: list[str], allowed_lines: set[int]) -> list[str]:
    return [item for item in violations if int(item.split(":", 2)[1]) not in allowed_lines]


def masked_database_urls(roots: tuple[Path, ...] | list[Path] = SCAN_ROOTS) -> list[str]:
    """Every str()/f-string/format of a SQLAlchemy URL in tests and scripts."""
    found: list[str] = []
    for root in roots:
        paths = sorted(root.rglob("*.py")) if root.is_dir() else [root]
        for path in paths:
            if "__pycache__" in path.parts:
                continue
            text = path.read_text(encoding="utf-8")
            tree = ast.parse(text)
            relative = str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else path.name
            allowed = _allowed_self_lines(path, text)
            producers = URL_PRODUCERS | frozenset(
                node.name
                for node in ast.walk(tree)
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                and _is_url_annotation(node.returns)
            )
            module_urls, module_engines = _scope_vars(tree.body, [], producers)
            found.extend(
                _kept(
                    _scope_violations(tree.body, module_urls, module_engines, producers, relative),
                    allowed,
                )
            )
            for node in ast.walk(tree):
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                parameters = [
                    *node.args.posonlyargs,
                    *node.args.args,
                    *node.args.kwonlyargs,
                ]
                url_vars, engine_vars = _scope_vars(
                    node.body,
                    parameters,
                    producers,
                    seed_urls=module_urls,
                    seed_engines=module_engines,
                )
                found.extend(
                    _kept(
                        _scope_violations(node.body, url_vars, engine_vars, producers, relative),
                        allowed,
                    )
                )
    return sorted(dict.fromkeys(found))


def _plant(directory: Path, name: str, source: str) -> Path:
    path = directory / name
    path.write_text(textwrap.dedent(source).lstrip(), encoding="utf-8")
    return path


def _unnumbered(violations: list[str]) -> list[str]:
    return [re.sub(r":(\d+):", ":", violation) for violation in violations]


def test_no_test_or_script_passes_a_masked_sqlalchemy_url() -> None:
    assert masked_database_urls() == []


def test_the_masked_url_guard_fires_on_str_fstring_format_and_engine_url(tmp_path: Path) -> None:
    _plant(
        tmp_path,
        "probe_str.py",
        """
        from sqlalchemy import create_engine
        from sqlalchemy.engine import URL

        def connect(url: URL):
            return create_engine(str(url))
    """,
    )
    _plant(
        tmp_path,
        "probe_fstring.py",
        """
        from sqlalchemy.engine import URL

        def label(url: URL) -> str:
            return f"database={url}"
    """,
    )
    _plant(
        tmp_path,
        "probe_engine.py",
        """
        from sqlalchemy import create_engine

        def connect() -> str:
            engine = create_engine("postgresql://u:p@h/d")
            return str(engine.url)
    """,
    )
    _plant(
        tmp_path,
        "probe_format.py",
        """
        from sqlalchemy.engine import URL

        def label(url: URL) -> str:
            return "database={}".format(url)
    """,
    )

    assert _unnumbered(masked_database_urls([tmp_path])) == [
        "probe_engine.py: `str(<SQLAlchemy URL>)` masks the password as `***`;"
        " render with `db_urls.dsn(url)`",
        "probe_format.py: formatting a SQLAlchemy URL masks the password as `***`;"
        " render with `db_urls.dsn(url)`",
        "probe_fstring.py: an f-string of a SQLAlchemy URL masks the password as `***`;"
        " render with `db_urls.dsn(url)`",
        "probe_str.py: `str(<SQLAlchemy URL>)` masks the password as `***`;"
        " render with `db_urls.dsn(url)`",
    ]


def test_the_masked_url_guard_allows_safe_render_and_pydantic_settings(tmp_path: Path) -> None:
    _plant(
        tmp_path,
        "probe_safe.py",
        """
        from sqlalchemy import create_engine
        from sqlalchemy.engine import URL

        def connect(url: URL, settings: object):
            assert str(settings.database_url)
            return create_engine(url.render_as_string(hide_password=False))
    """,
    )

    assert masked_database_urls([tmp_path]) == []


def test_the_masked_url_guard_only_exempts_the_intentional_self_assertion(
    tmp_path: Path,
) -> None:
    _plant(
        tmp_path,
        "probe_copy.py",
        """
        from sqlalchemy.engine import make_url

        url = make_url("postgresql+psycopg://u:s3cret@db.example:5432/dailytea_test")
        assert str(url) == "postgresql+psycopg://u:***@db.example:5432/dailytea_test"
    """,
    )

    assert _unnumbered(masked_database_urls([tmp_path])) == [
        "probe_copy.py: `str(<SQLAlchemy URL>)` masks the password as `***`;"
        " render with `db_urls.dsn(url)`"
    ]


def test_dsn_keeps_a_password_that_str_url_masks() -> None:
    url = make_url("postgresql+psycopg://u:s3cret@db.example:5432/dailytea_test")

    assert str(url) == "postgresql+psycopg://u:***@db.example:5432/dailytea_test"
    assert db_urls.dsn(url) == "postgresql+psycopg://u:s3cret@db.example:5432/dailytea_test"
    assert (
        db_urls.dsn(url.set(database="scratch"))
        == "postgresql+psycopg://u:s3cret@db.example:5432/scratch"
    )


def test_configured_test_url_has_no_implicit_localhost_or_app_url_fallback(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("TEST_DATABASE_URL", raising=False)
    monkeypatch.setenv("DATABASE_URL", "postgresql://dailytea:dailytea@localhost:5432/dailytea")
    monkeypatch.setattr(db_urls, "ENV_FILE", tmp_path / "missing.env")

    assert db_urls.configured_test_url() is None
    assert db_urls.sync_test_url_or_none() is None


def test_configured_test_url_reads_env_and_dotenv_with_the_password_intact(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    raw = "postgresql://dailytea:s3cret@127.0.0.1:5432/dailytea_test"
    monkeypatch.delenv("TEST_DATABASE_URL", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text(
        f"DATABASE_URL=postgresql://other:other@localhost/other\nTEST_DATABASE_URL={raw}\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(db_urls, "ENV_FILE", env_file)

    assert db_urls.configured_test_url() == raw
    url = db_urls.sync_test_url_or_none()
    assert url is not None
    assert url.password == "s3cret"
    assert db_urls.dsn(url) == "postgresql+psycopg://dailytea:s3cret@127.0.0.1:5432/dailytea_test"
    monkeypatch.setenv("TEST_DATABASE_URL", raw)
    assert db_urls.configured_test_url() == raw


def test_sync_test_url_skips_with_a_reason_that_names_test_database_url(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("TEST_DATABASE_URL", raising=False)
    monkeypatch.setattr(db_urls, "ENV_FILE", tmp_path / "missing.env")

    with pytest.raises(pytest.skip.Exception) as skipped:
        db_urls.sync_test_url()

    assert "no TEST_DATABASE_URL" in str(skipped.value)


def test_db_url_returns_the_real_password_after_the_head_guard(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    url = make_url("postgresql+psycopg://u:s3cret@localhost:5432/dailytea_test")
    seen: list[object] = []
    monkeypatch.setattr(db_server, "sync_test_url", lambda: url)
    monkeypatch.setattr(
        db_server,
        "require_database_at_head",
        lambda checked: seen.append(checked) or db_server.code_head(),
    )

    assert db_server.db_url() == "postgresql+psycopg://u:s3cret@localhost:5432/dailytea_test"
    assert seen and getattr(seen[0], "password", None) == "s3cret"


class _Item:
    def __init__(
        self,
        fixturenames: list[str],
        marker: object | None = None,
        fixturedefs: Mapping[str, Sequence[object]] | None = None,
    ) -> None:
        self.fixturenames = fixturenames
        self._marker = marker
        self._fixtureinfo = SimpleNamespace(name2fixturedefs=fixturedefs or {})

    def get_closest_marker(self, name: str) -> object | None:
        return self._marker if name == "slow" else None


def test_only_slow_marked_database_tests_may_skip_without_test_database(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(db_urls, "configured_test_url", lambda: None)

    assert db_urls.require_database_marker(_Item(["database"], marker=SimpleNamespace())) is None
    assert db_urls.require_database_marker(_Item(["tmp_path"])) is None
    with pytest.raises(pytest.fail.Exception) as failed:
        db_urls.require_database_marker(_Item(["database"]))
    assert "TEST_DATABASE_URL" in str(failed.value)


def test_a_transitive_fixture_chain_reaches_the_database_marker_guard(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(db_urls, "configured_test_url", lambda: None)
    chain = {
        "client": (SimpleNamespace(argnames=("api",)),),
        "api": (SimpleNamespace(argnames=("database",)),),
        "database": (SimpleNamespace(argnames=()),),
    }

    assert (
        db_urls.require_database_marker(
            _Item(["client"], marker=SimpleNamespace(), fixturedefs=chain)
        )
        is None
    )
    with pytest.raises(pytest.fail.Exception) as failed:
        db_urls.require_database_marker(_Item(["client", "tmp_path"], fixturedefs=chain))
    assert "TEST_DATABASE_URL" in str(failed.value)


def test_the_suite_cannot_skip_unmarked_when_a_fixture_body_needs_the_test_database() -> None:
    missing = (
        "backend/tests/test_account.py",
        100,
        f"Skipped: {db_urls.MISSING_TEST_DATABASE_URL}",
    )
    unmarked = _Item(["client"])
    converted = SimpleNamespace(outcome="skipped", skipped=True, longrepr=missing)

    db_urls.enforce_database_marker(unmarked, converted)

    assert converted.outcome == "failed"
    assert "TEST_DATABASE_URL" in str(converted.longrepr)
    assert "slow" in str(converted.longrepr)

    allowed = SimpleNamespace(outcome="skipped", skipped=True, longrepr=missing)
    db_urls.enforce_database_marker(_Item(["client"], marker=SimpleNamespace()), allowed)
    assert allowed.outcome == "skipped"

    other = SimpleNamespace(
        outcome="skipped",
        skipped=True,
        longrepr=("x", 1, "Skipped: the private corpus is not here"),
    )
    db_urls.enforce_database_marker(unmarked, other)
    assert other.outcome == "skipped"

    passed = SimpleNamespace(outcome="passed", skipped=False, longrepr=None)
    db_urls.enforce_database_marker(unmarked, passed)
    assert passed.outcome == "passed"


def test_migrate_real_engine_uses_the_shared_test_url_not_localhost(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from tests import test_migrate

    monkeypatch.delenv("TEST_DATABASE_URL", raising=False)
    monkeypatch.setattr(db_urls, "ENV_FILE", tmp_path / "missing.env")
    engine = None
    try:
        with pytest.raises(pytest.skip.Exception) as skipped:
            engine = test_migrate._local_test_engine()
    finally:
        if engine is not None:
            engine.dispose()

    assert "TEST_DATABASE_URL" in str(skipped.value)


@pytest.mark.slow
def test_a_real_pg_connection_survives_password_auth_from_the_test_url() -> None:
    url = db_urls.sync_test_url()
    engine = create_engine(
        db_urls.dsn(url), poolclass=NullPool, connect_args={"connect_timeout": 5}
    )
    try:
        with engine.connect() as connection:
            assert connection.execute(text("SELECT 1")).scalar_one() == 1
    finally:
        engine.dispose()
