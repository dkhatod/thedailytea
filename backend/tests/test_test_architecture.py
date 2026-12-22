"""Guards on the test suite's own structure, not on the product's.

Five defects each cost a test lane a re-run, and every one of them looked
correct in review. Each check below names its defect and fails on it, and the
`..._fires_on_...` tests plant a violating module to prove the check fires
instead of trusting tonight's green tree.

AST, not grep: a fixture is a `def` carrying a `pytest.fixture` decorator, so a
helper function named `database` is not one and a test named `test_client`
cannot trip the guard.

1. `fixtures_db.py` owns `database`, `session` and `cleanup`. A copy in another
   module is how a teardown fix ships in one file and not in seven.
2. `fixtures_app.app_client` owns the app mount. A module keeps a local
   `client` only for a reason its own comment gives, and the allowlist here
   registers it, so the exception is visible in review.
3. A hand-rolled `ASGITransport` is that same mount rebuilt; same rule.
4. A `DELETE FROM users WHERE username` sweep whose pattern cannot match a
   username the module generates (`make_user` mints `u…`, so a copied `^t…`
   pattern deletes nothing) is worse than no sweep: it reads as a guard.
5. A test module does not import another module's fixture. The fixture comes
   from `conftest.py`, so no deletion of a definition can break collection;
   a test module offering fixtures to its siblings is the same trap.

Every allowlist maps a name to the reason it is an exception. An empty reason
fails, so an exception can never be silent.
"""

from __future__ import annotations

import ast
import re
import textwrap
from functools import cache
from pathlib import Path

TESTS = Path(__file__).resolve().parent

#: This file plants violating sources as strings, so it must not scan itself.
SELF = Path(__file__).resolve()

# --- 1. the database fixtures have one owner ---------------------------------

DB_OWNER = "fixtures_db.py"
DB_FIXTURES = frozenset({"database", "session", "cleanup"})

# --- 2. a local `client` is an exception with a published reason -------------
#
# Module -> what its fixture adds that `fixtures_app.api` cannot.
CLIENT_EXCEPTIONS = {
    "test_account.py": "mounts one router on a bare FastAPI with a mocked session",
    "test_login_db.py": "a factory that builds an app per patched settings",
    "test_main.py": "sync TestClient over a settings-only app, no database",
    "test_notes_api.py": "sweeps the ids its committed requests created",
    "test_nul_bytes_api.py": "sweeps the ids `_CREATED` collected through the API",
    "test_pictures_api.py": "a per-test picture cache directory",
    "test_plugins_catalog.py": "seeds the catalog the worker writes, and clears it after",
    "test_reader_prefs.py": "sweeps the `t…` readers `_reader` commits",
    "test_reads.py": "sweeps the ids its committed requests created",
    "test_signup_db.py": "sweeps the `t…` users, `signup_mode` and the throttle rows",
    "test_signup_rules.py": "sync TestClient; signup validation without a database",
}

#: The reason comment a local `client` fixture must carry, in its own text (on
#: its fixture decorator or in its body).
CLIENT_REASON = re.compile(r"#\s*Local, not `api`:\s*(\S.*)")

# --- 3. one owner for the app mount -----------------------------------------

# Module -> why it builds a second app of its own.
MOUNT_EXCEPTIONS = {
    "connect_support.py": "one client per simulated browser, each with its own cookie jar",
    "test_account.py": "one router on a bare FastAPI, no `create_app`",
    "test_appearance_contract.py": "overrides the session and prefs service to pin the token",
    "test_login_db.py": "a second app so the test can watch its background tasks",
    "test_login_origin.py": "a two-route probe app for the origin allow-list",
    "test_signup_db.py": "a patched signup throttle budget per client address",
    "test_appearance_activity.py": "overrides the session and prefs service to pin the token",
    "test_error_contract.py": "bare FastAPI apps probe the error kernel without a database",
    "test_signup_review.py": "a patched signup budget to observe x-forwarded-for bucketing",
    "test_weather_mode_contract.py": "overrides the session and weather prefs to pin the token",
    "test_weather_session.py": "overrides the session and weather prefs to pin the token",
}

# --- 5. fixtures arrive through conftest, not through a sibling --------------

#: Fixture provider -> why a test module may import its fixtures by name.
FIXTURE_IMPORT_EXCEPTIONS = {
    "db_server": "the migrated scratch database the migration suites each own",
    "fixtures_db": "`_no_committed_row_leaks`: opt-in, because autouse would open a db everywhere",
    "highlight_fixtures": "a seeded edition with an item to mark, shared by five modules",
    "paper_library_fixtures": "one paper's seeded sources, swept per test, shared by four modules",
    "preview_fixtures": "the preview suites' seeded reader and paper, shared by three modules",
}

#: (importer, fixture) -> why a *test* module still provides a fixture. Debt:
#: each entry is a fixture that belongs in a `fixtures_<subject>.py` instead.
TEST_MODULE_FIXTURES = {
    ("test_plugin_all_events_live.py", "all_events"): "a plugin bundle; needs a fixture module",
    ("test_plugin_substack_login.py", "substack"): "a plugin bundle; needs a fixture module",
    ("test_plugins_manifest_auth.py", "p"): "a `tmp_path` alias; pass `tmp_path`, delete `p`",
}

# --- 4. a sweep pattern has to match a username this module makes -----------

#: `DELETE FROM users WHERE username ~ '<regex>'` or `LIKE '<pattern>'`.
SWEEP = re.compile(r"DELETE\s+FROM\s+users\s+WHERE\s+username\s*(~|LIKE)\s*'([^']*)'", re.I)
#: The note a module owes when it sweeps rows it cannot name a generator for.
SWEEP_NOTE = re.compile(r"#\s*sweeps:\s*(\S.*)")
#: Cheap superset test: only a file naming both words can hold a sweep at all.
SWEEP_CANDIDATE = ("delete", "username")
#: The sweep a report names: a message the guard prints, never a query.
SWEEP_REPORT = "`DELETE FROM users WHERE username {operator} '{pattern}'`"
#: A bare token a username generator could produce (`ta1b2c3d4e5f6`, `probe_a1b2`).
USERNAME = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{2,40}")
_HEX = "a1b2c3d4e5f6a7b8c9d0"
_HEX_TRUNCATION = re.compile(r"\[:(\d+)\]")


# --- reading the suite -------------------------------------------------------


def _modules(root: Path) -> list[Path]:
    return sorted(
        path
        for path in root.rglob("*.py")
        if "__pycache__" not in path.parts and path.resolve() != SELF
    )


@cache
def _parse(path: str) -> ast.Module:
    return ast.parse(Path(path).read_text(encoding="utf-8"))


def _is_fixture(node: ast.AST) -> bool:
    for decorator in getattr(node, "decorator_list", ()):
        target = decorator.func if isinstance(decorator, ast.Call) else decorator
        name = target.attr if isinstance(target, ast.Attribute) else getattr(target, "id", "")
        if name == "fixture":
            return True
    return False


def _fixtures(tree: ast.Module) -> dict[str, int]:
    """Fixture name -> line, for the fixtures pytest collects from the module."""
    return {
        node.name: node.lineno
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and _is_fixture(node)
    }


def _functions(tree: ast.Module) -> list[ast.FunctionDef | ast.AsyncFunctionDef]:
    return [
        node for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]


def _own_source(source: str, node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    """A fixture's own text, decorators included, so its reason can sit there."""
    start = min([node.lineno, *(d.lineno for d in node.decorator_list)])
    return "".join(source.splitlines(keepends=True)[start - 1 : node.end_lineno])


# --- 1. the database fixtures have one owner ---------------------------------


def copied_database_fixtures(root: Path) -> list[str]:
    """A module other than `fixtures_db.py` defining or re-exporting its fixtures."""
    found: list[str] = []
    for path in _modules(root):
        if path.name == DB_OWNER:
            continue
        tree = _parse(str(path))
        for name, line in _fixtures(tree).items():
            if name in DB_FIXTURES:
                found.append(
                    f"{path.name}:{line}: defines a `{name}` fixture; `{DB_OWNER}` owns it"
                    " — import it from `conftest.py` instead of copying it"
                )
        for node in tree.body:  # `database = fixtures_db.database` is the same copy
            if not isinstance(node, ast.Assign):
                continue
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in DB_FIXTURES:
                    found.append(
                        f"{path.name}:{node.lineno}: re-exports `{target.id}`;"
                        " a fixture reaches a test through `conftest.py`, never through a module"
                    )
    return found


def test_the_database_fixtures_have_one_owner() -> None:
    assert copied_database_fixtures(TESTS) == []


def test_the_database_guard_fires_on_a_copied_fixture(tmp_path: Path) -> None:
    _plant(
        tmp_path,
        "test_copy.py",
        """
        import pytest

        @pytest.fixture()
        async def database():
            yield None
    """,
    )

    assert _unnumbered(copied_database_fixtures(tmp_path)) == [
        "test_copy.py: defines a `database` fixture; `fixtures_db.py` owns it"
        " — import it from `conftest.py` instead of copying it"
    ]


# --- 2. a local `client` is an exception with a published reason -------------


def unregistered_clients(root: Path) -> list[str]:
    """A test module's local `client` fixture that is not a registered exception."""
    found: list[str] = []
    for path in _modules(root):
        if not path.name.startswith("test_"):
            continue
        source: str | None = None
        for node in _functions(_parse(str(path))):
            if node.name != "client" or not _is_fixture(node):
                continue
            if source is None:
                source = path.read_text(encoding="utf-8")
            reason = CLIENT_REASON.search(_own_source(source, node))
            if not reason:
                found.append(
                    f"{path.name}:{node.lineno}: local `client` fixture has no"
                    " `# Local, not `api`: <why>` comment"
                )
            if path.name not in CLIENT_EXCEPTIONS:
                found.append(
                    f"{path.name}:{node.lineno}: local `client` fixture is not in"
                    " CLIENT_EXCEPTIONS; take `api` from `fixtures_app.py`"
                )
    return found


def test_a_local_client_is_a_registered_exception() -> None:
    assert unregistered_clients(TESTS) == []


def test_the_client_guard_fires_on_an_unexplained_fixture(tmp_path: Path) -> None:
    _plant(
        tmp_path,
        "test_own_client.py",
        """
        import pytest

        @pytest.fixture()
        async def client():
            yield None
    """,
    )

    assert _unnumbered(unregistered_clients(tmp_path)) == [
        "test_own_client.py: local `client` fixture has no `# Local, not `api`: <why>` comment",
        "test_own_client.py: local `client` fixture is not in CLIENT_EXCEPTIONS;"
        " take `api` from `fixtures_app.py`",
    ]


# --- 3. one owner for the app mount -----------------------------------------


def _calls(node: ast.Call, name: str) -> bool:
    """True for `name(...)` and `module.name(...)`, without unparsing."""
    return getattr(node.func, "id", None) == name or getattr(node.func, "attr", None) == name


def hand_rolled_mounts(root: Path) -> list[str]:
    """Every `ASGITransport` outside `fixtures_app.py`, unless registered."""
    found: list[str] = []
    for path in _modules(root):
        if path.name == "fixtures_app.py":
            continue
        for node in ast.walk(_parse(str(path))):
            if (
                isinstance(node, ast.Call)
                and _calls(node, "ASGITransport")
                and path.name not in MOUNT_EXCEPTIONS
            ):
                found.append(
                    f"{path.name}:{node.lineno}: hand-rolled app mount"
                    " (`ASGITransport`); open `fixtures_app.app_client` instead"
                )
    return found


def test_the_app_mount_has_one_owner() -> None:
    assert hand_rolled_mounts(TESTS) == []


def test_the_mount_guard_fires_on_a_second_transport(tmp_path: Path) -> None:
    _plant(
        tmp_path,
        "test_own_app.py",
        """
        import httpx

        def mount(app):
            return httpx.AsyncClient(transport=httpx.ASGITransport(app=app))
    """,
    )

    assert _unnumbered(hand_rolled_mounts(tmp_path)) == [
        "test_own_app.py: hand-rolled app mount (`ASGITransport`);"
        " open `fixtures_app.app_client` instead"
    ]


# --- 4. a sweep pattern has to match a username this module makes -----------


def _interpolation_sample(expression: ast.expr) -> str | None:
    """A stand-in for one interpolated part of a username f-string.

    Only a uuid-derived part is provable: `uuid.uuid4().hex[:12]` is twelve
    hex characters, so a pattern can be tested against a stand-in. Anything
    else (a counter, a parameter) says nothing about the shape of the name, so
    the module has to state what its sweep matches instead.
    """
    text = ast.unparse(expression)
    if "uuid" not in text:
        return None
    truncation = _HEX_TRUNCATION.search(text)
    return _HEX[: int(truncation.group(1))] if truncation else _HEX[:12]


def _formatted_sample(node: ast.JoinedStr) -> str | None:
    parts: list[str] = []
    for part in node.values:
        if isinstance(part, ast.Constant) and isinstance(part.value, str):
            parts.append(part.value)
        elif isinstance(part, ast.FormattedValue):
            sample = _interpolation_sample(part.value)
            if sample is None:
                return None
            parts.append(sample)
        else:
            return None
    return "".join(parts)


@cache
def _make_user_default() -> str:
    """The username `support.make_user` mints when the caller names none."""
    for node in _functions(_parse(str(TESTS / "support.py"))):
        if node.name != "make_user":
            continue
        for inner in ast.walk(node):
            if isinstance(inner, ast.JoinedStr):
                return _formatted_sample(inner) or ""
    return ""


def username_samples(tree: ast.Module) -> list[str]:
    """Usernames this module could create, as far as its AST shows."""
    samples: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr):
            sample = _formatted_sample(node)
            if sample and USERNAME.fullmatch(sample):
                samples.append(sample)
        elif isinstance(node, ast.Call) and _calls(node, "make_user"):
            if not any(keyword.arg == "username" for keyword in node.keywords):
                samples.append(_make_user_default())
    return list(dict.fromkeys(sample for sample in samples if sample))


def _matches(pattern: str, sample: str, *, like: bool) -> bool:
    if not like:
        return re.search(pattern, sample) is not None
    body: list[str] = []
    index = 0
    while index < len(pattern):
        char = pattern[index]
        if char == "\\" and index + 1 < len(pattern):
            body.append(re.escape(pattern[index + 1]))
            index += 2
            continue
        body.append(".*" if char == "%" else "." if char == "_" else re.escape(char))
        index += 1
    return re.fullmatch("".join(body), sample) is not None


def dead_sweeps(root: Path) -> list[str]:
    """Sweeps that cannot match a username their own module creates.

    A module that mints `u…` and sweeps `^t…` deletes nothing and reads as a
    guard, so the pattern must match a username the module can produce. When
    the module only sweeps names another module minted, the AST cannot prove
    it, so it must say what it matches in a `# sweeps: <what>` comment.
    """
    found: list[str] = []
    for path in _modules(root):
        text = path.read_text(encoding="utf-8")
        lowered = text.lower()
        if not all(word in lowered for word in SWEEP_CANDIDATE):
            continue
        tree = _parse(str(path))
        samples = username_samples(tree)
        source: str | None = None
        seen: set[tuple[str, int]] = set()
        for function in _functions(tree):
            for node in ast.walk(function):
                if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
                    continue
                for match in SWEEP.finditer(node.value):
                    operator, pattern = match.group(1).upper(), match.group(2)
                    if (path.name, node.lineno) in seen:
                        continue
                    seen.add((path.name, node.lineno))
                    if samples and any(
                        _matches(pattern, s, like=operator == "LIKE") for s in samples
                    ):
                        continue
                    if source is None:
                        source = text
                    if SWEEP_NOTE.search(_own_source(source, function)):
                        continue
                    where = f"{path.name}:{node.lineno}: " + SWEEP_REPORT.format(
                        operator=operator, pattern=pattern
                    )
                    if samples:
                        found.append(
                            f"{where} matches none of this module's usernames"
                            f" ({', '.join(samples)}), so it deletes nothing"
                        )
                    else:
                        found.append(
                            f"{where} has no username here to check it against;"
                            " say what it matches with `# sweeps: <what>`"
                        )
    return found


def test_a_sweep_pattern_matches_a_username_its_module_makes() -> None:
    assert dead_sweeps(TESTS) == []


def test_the_sweep_guard_fires_on_a_copied_pattern(tmp_path: Path) -> None:
    """`make_user` mints `u…`; the copied `t…` sweep is the leak that cost a lane."""
    _plant(
        tmp_path,
        "test_copied_sweep.py",
        """
        import uuid

        from tests.support import make_user

        async def test_it(session, client):
            user_id = await make_user(session, username=f"u{uuid.uuid4().hex[:12]}")
            await session.execute(text("DELETE FROM users WHERE username ~ '^t[0-9a-f]{12}$'"))
            assert user_id
    """,
    )

    assert _unnumbered(dead_sweeps(tmp_path)) == [
        "test_copied_sweep.py: `DELETE FROM users WHERE username ~ '^t[0-9a-f]{12}$'`"
        " matches none of this module's usernames (ua1b2c3d4e5f6), so it deletes nothing"
    ]


def test_the_sweep_guard_demands_a_note_when_it_cannot_check(tmp_path: Path) -> None:
    _plant(
        tmp_path,
        "test_unknown_users.py",
        """
        async def test_it(session, client):
            await session.execute(text("DELETE FROM users WHERE username LIKE 'probe_%'"))
    """,
    )

    assert _unnumbered(dead_sweeps(tmp_path)) == [
        "test_unknown_users.py: `DELETE FROM users WHERE username LIKE 'probe_%'`"
        " has no username here to check it against; say what it matches with `# sweeps: <what>`"
    ]


# --- 5. fixtures arrive through conftest, not through a sibling --------------


def sibling_fixture_imports(root: Path) -> list[str]:
    """A test module importing a fixture another module defines."""
    defined: dict[str, set[str]] = {
        path.stem: set(_fixtures(_parse(str(path)))) for path in _modules(root)
    }
    found: list[str] = []
    for path in _modules(root):
        if not path.name.startswith("test_"):
            continue
        for node in ast.walk(_parse(str(path))):
            if not (isinstance(node, ast.ImportFrom) and node.module):
                continue
            if not node.module.startswith("tests."):
                continue
            provider = node.module.split(".")[-1]
            for alias in node.names:
                if alias.name not in defined.get(provider, set()):
                    continue
                if provider in FIXTURE_IMPORT_EXCEPTIONS:
                    continue
                if (path.name, alias.name) in TEST_MODULE_FIXTURES:
                    continue
                where = "a test module" if provider.startswith("test_") else provider
                found.append(
                    f"{path.name}:{node.lineno}: imports the `{alias.name}` fixture from"
                    f" {where}; a fixture arrives through `conftest.py`, so deleting it"
                    " cannot break collection"
                )
    return found


def test_fixtures_arrive_through_conftest() -> None:
    assert sibling_fixture_imports(TESTS) == []


def test_the_import_guard_fires_on_a_fixture_borrowed_from_a_test_module(
    tmp_path: Path,
) -> None:
    _plant(
        tmp_path,
        "test_provider.py",
        """
        import pytest

        @pytest.fixture()
        def seeded():
            return 1
    """,
    )
    _plant(
        tmp_path,
        "test_borrower.py",
        """
        from tests.test_provider import seeded

        def test_it(seeded):
            assert seeded == 1
    """,
    )

    assert _unnumbered(sibling_fixture_imports(tmp_path)) == [
        "test_borrower.py: imports the `seeded` fixture from a test module;"
        " a fixture arrives through `conftest.py`, so deleting it cannot break"
        " collection"
    ]


# --- every exception says why -----------------------------------------------

ALLOWLISTS = (
    ("CLIENT_EXCEPTIONS", CLIENT_EXCEPTIONS),
    ("MOUNT_EXCEPTIONS", MOUNT_EXCEPTIONS),
    ("FIXTURE_IMPORT_EXCEPTIONS", FIXTURE_IMPORT_EXCEPTIONS),
    ("TEST_MODULE_FIXTURES", TEST_MODULE_FIXTURES),
)


def test_every_allowlist_entry_carries_a_reason() -> None:
    for name, table in ALLOWLISTS:
        for key, reason in table.items():
            assert (reason or "").strip(), f"{name}[{key!r}] is an exception with no reason"


def _plant(directory: Path, name: str, source: str) -> Path:
    """Write a violating module so the check above can be seen to fire."""
    path = directory / name
    path.write_text(textwrap.dedent(source).lstrip(), encoding="utf-8")
    return path


def _unnumbered(violations: list[str]) -> list[str]:
    """The messages without their `:<line>` part, so a probe can spell them out."""
    return [re.sub(r":(\d+):", ":", violation) for violation in violations]
