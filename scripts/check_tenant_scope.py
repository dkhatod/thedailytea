"""Static tenant-scope guard for repository accessors.

Every database-touching callable under `backend/app/repositories` must scope its
query by `user_id` (docs/data-model.md, docs/auth-and-api.md) or stand in the
explicit MANIFEST below with a reason. A pair gap is a statement that reaches a
user-owned table through a paper id without also constraining that alias by
`user_id`, as in EX-2's `load_pool` join.

Exit 0: measured, no findings. Exit 1: findings. Exit 2: measured nothing.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REPOS = ROOT / "backend" / "app" / "repositories"
DEFAULT_MODELS = ROOT / "backend" / "app" / "models"

CORE_NAMES = frozenset({"select", "insert", "update", "delete"})
EXEC_NAMES = frozenset({"execute", "scalar", "scalars", "executemany"})
SQL_KEYWORDS = frozenset(
    {
        "as",
        "on",
        "where",
        "join",
        "left",
        "right",
        "inner",
        "outer",
        "cross",
        "full",
        "group",
        "order",
        "limit",
        "offset",
        "union",
        "using",
        "and",
        "or",
        "set",
        "returning",
        "values",
        "select",
        "from",
        "lateral",
    }
)

MANIFEST: dict[str, str] = {
    "repositories/auth_throttle.py::record_attempt": (
        "global login throttle keyed by scope/key, not a reader-owned table, "
        "runs before authentication"
    ),
    "repositories/compose_scope.py::owner_for": (
        "internal owner lookup for callers handed only a paper id; resolves the owner "
        "before any scoped read, never a reader route"
    ),
    "repositories/edition_writes.py::EditionWriteRepo.add_cuts": (
        "executemany row mappings built with user_id by edition_publish; composite FKs "
        "prove ownership in Postgres"
    ),
    "repositories/edition_writes.py::EditionWriteRepo.add_items": (
        "executemany row mappings built with user_id by edition_publish; composite FK "
        "(edition_id,user_id) proves ownership in Postgres"
    ),
    "repositories/instance_secrets.py::delete_secret": (
        "instance-wide secret store; the table has no user owner"
    ),
    "repositories/instance_secrets.py::get_secret": (
        "instance-wide secret store; the table has no user owner"
    ),
    "repositories/instance_secrets.py::list_names": (
        "instance-wide secret store; the table has no user owner"
    ),
    "repositories/instance_secrets.py::put_secret": (
        "instance-wide secret store; the table has no user owner"
    ),
    "repositories/instance_settings.py::get_setting": (
        "instance-wide settings row; the table has no user owner"
    ),
    "repositories/item_versions.py::ItemVersionRead._read": (
        "shared executor for scoped select statements built by "
        "get/latest_for_item/require_owned, each filtering user_id"
    ),
    "repositories/library.py::LibraryRepository._counts": (
        "shared executor for scoped count statements (_DESKS/_KINDS/_BUNDLES) whose "
        "params always carry user_id"
    ),
    "repositories/notes.py::NoteRepository._keep": (
        "shared executor for scoped note_sources insert statements passed by keep_mark "
        "and keep_source"
    ),
    "repositories/plugin_manifests.py::list_manifests": (
        "instance-wide loaded plugin manifests; the plugins table has no user owner"
    ),
    "repositories/plugins.py::get_manifest": (
        "instance-wide plugin registry; the table has no user owner"
    ),
    "repositories/plugins.py::list_loaded": (
        "instance-wide plugin registry; the table has no user owner"
    ),
    "repositories/plugins.py::upsert_loaded": (
        "instance-wide plugin registry; the table has no user owner"
    ),
    "repositories/users.py::UserRepository.create": (
        "global identity table keyed by username, used by signup before a reader session exists"
    ),
    "repositories/users.py::UserRepository.get_account": (
        "global identity table keyed by username; login/password flows have no reader scope yet"
    ),
    "repositories/users.py::UserRepository.set_password_hash": (
        "global identity table keyed by user id; password flows have no reader scope yet"
    ),
}


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    symbol: str
    code: str
    detail: str

    def render(self) -> str:
        return f"{self.path}:{self.line} {self.symbol} [{self.code}] {self.detail}"


@dataclass(frozen=True)
class Statement:
    line: int
    kind: str
    scoped: bool
    tables: tuple[str, ...]
    pair_missing: tuple[str, ...]
    detail: str


@dataclass(frozen=True)
class CallableResult:
    path: str
    line: int
    symbol: str
    statements: tuple[Statement, ...]
    delegated: tuple[str, ...]
    manifest_allowed: bool


@dataclass
class ScanResult:
    findings: list[Finding]
    callables: list[CallableResult]
    manifest_used: set[str]


def _call_name(node: ast.AST) -> str:
    if isinstance(node, ast.Call):
        func = node.func
        if isinstance(func, ast.Name):
            return func.id
        if isinstance(func, ast.Attribute):
            return func.attr
    return ""


def _is_core_call(node: ast.AST) -> bool:
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        return node.func.id in CORE_NAMES
    return False


def _contains_core(node: ast.AST) -> bool:
    return any(_is_core_call(child) for child in ast.walk(node))


def _resolve(node: ast.AST, consts: dict[str, str]) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Name):
        return consts.get(node.id)
    if isinstance(node, ast.JoinedStr):
        parts: list[str] = []
        for value in node.values:
            if isinstance(value, ast.Constant) and isinstance(value.value, str):
                parts.append(value.value)
            elif isinstance(value, ast.FormattedValue):
                resolved = _resolve(value.value, consts)
                if resolved is None:
                    return None
                parts.append(resolved)
            else:
                return None
        return "".join(parts)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left = _resolve(node.left, consts)
        right = _resolve(node.right, consts)
        if left is None or right is None:
            return None
        return left + right
    if isinstance(node, ast.IfExp):
        body = _resolve(node.body, consts)
        orelse = _resolve(node.orelse, consts)
        if body is None or orelse is None:
            return None
        return body + " " + orelse
    return None


def _model_tables(models_dir: Path) -> tuple[dict[str, bool], dict[str, str]]:
    tables: dict[str, bool] = {}
    variables: dict[str, str] = {}
    for path in sorted(models_dir.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in tree.body:
            if not isinstance(node, ast.Assign) or not isinstance(node.value, ast.Call):
                continue
            if _call_name(node.value) != "Table" or not node.value.args:
                continue
            name = node.value.args[0]
            if not isinstance(name, ast.Constant) or not isinstance(name.value, str):
                continue
            table_name = name.value
            has_user_id = False
            for child in ast.walk(node.value):
                if (
                    isinstance(child, ast.Call)
                    and _call_name(child) == "Column"
                    and child.args
                    and isinstance(child.args[0], ast.Constant)
                    and child.args[0].value == "user_id"
                ):
                    has_user_id = True
            tables[table_name] = has_user_id
            for target in node.targets:
                if isinstance(target, ast.Name):
                    variables[target.id] = table_name
    return tables, variables


def _clean_sql(sql: str) -> str:
    without_block = re.sub(r"/\*.*?\*/", " ", sql, flags=re.S)
    without_line = re.sub(r"--[^\n]*", " ", without_block)
    return re.sub(r"'(?:''|[^'])*'", "''", without_line)


def _predicate_has_user_id(cleaned: str) -> bool:
    lower = cleaned.lower()
    return bool(re.search(r"(?:\bwhere\b|\bon\b)[\s\S]*?\buser_id\b", lower))


def _table_refs(cleaned: str) -> list[tuple[str, str | None]]:
    refs: list[tuple[str, str | None]] = []
    for match in re.finditer(
        r"\b(?:FROM|JOIN|UPDATE|INSERT\s+INTO|DELETE\s+FROM)\s+([a-z_][a-z0-9_]*)"
        r"(?:\s+(?:AS\s+)?([a-z_][a-z0-9_]*))?",
        cleaned,
        flags=re.I,
    ):
        table = match.group(1).lower()
        alias = match.group(2)
        if alias is not None and alias.lower() in SQL_KEYWORDS:
            alias = None
        refs.append((table, alias.lower() if alias else None))
    return refs


def _pair_missing(cleaned: str, tables: dict[str, bool]) -> tuple[str, ...]:
    lower = cleaned.lower()
    missing: list[str] = []
    for table, alias in _table_refs(cleaned):
        if table not in tables or not tables[table]:
            continue
        qualifier = alias or table
        has_paper = re.search(rf"\b{re.escape(qualifier)}\.(?:paper_id|profile_id)\b", lower)
        if not has_paper:
            continue
        scoped = re.search(
            rf"\b{re.escape(qualifier)}\.user_id\b\s*(?:=|<>|!=|\bin\b|\bis\b)"
            rf"|=\s*\b{re.escape(qualifier)}\.user_id\b",
            lower,
        )
        if not scoped:
            missing.append(f"{table} {qualifier}")
    return tuple(missing)


def _raw_statement(line: int, sql: str, tables: dict[str, bool]) -> Statement:
    cleaned = _clean_sql(sql)
    lower = cleaned.lower().lstrip()
    scoped = _predicate_has_user_id(cleaned)
    if lower.startswith("insert") and not scoped:
        scoped = bool(re.search(r"\buser_id\b", lower))
    missing = _pair_missing(cleaned, tables)
    touched = tuple(sorted({table for table, _ in _table_refs(cleaned) if table in tables}))
    return Statement(line, "sql", scoped, touched, missing, " ".join(lower.split())[:160])


def _core_tables(expr: ast.AST, table_vars: dict[str, str]) -> tuple[str, ...]:
    found: set[str] = set()
    for child in ast.walk(expr):
        if isinstance(child, ast.Name) and child.id in table_vars:
            found.add(table_vars[child.id])
    return tuple(sorted(found))


def _core_statement(line: int, expr: ast.AST, table_vars: dict[str, str]) -> Statement:
    text = ast.unparse(expr)
    scoped = bool(re.search(r"\buser_id\b", text))
    return Statement(line, "core", scoped, _core_tables(expr, table_vars), (), text[:160])


def _dynamic_statement(line: int, detail: str) -> Statement:
    return Statement(line, "dynamic", False, (), (), detail[:160])


def _module_consts(tree: ast.Module) -> dict[str, str]:
    consts: dict[str, str] = {}
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        value = node.value
        resolved: str | None = None
        if isinstance(value, ast.Call) and _call_name(value) == "text" and value.args:
            resolved = _resolve(value.args[0], consts)
        else:
            resolved = _resolve(value, consts)
        if resolved is not None:
            for target in node.targets:
                if isinstance(target, ast.Name):
                    consts[target.id] = resolved
    return consts


def _function_statements(
    fn: ast.AST, module_consts: dict[str, str], tables: dict[str, bool], table_vars: dict[str, str]
) -> tuple[Statement, ...]:
    local_strings = dict(module_consts)
    local_core: dict[str, list[ast.AST]] = {}
    for node in ast.walk(fn):
        if not isinstance(node, ast.Assign):
            continue
        target_names = [t.id for t in node.targets if isinstance(t, ast.Name)]
        value = node.value
        resolved: str | None = None
        if isinstance(value, ast.Call) and _call_name(value) == "text" and value.args:
            resolved = _resolve(value.args[0], local_strings)
        elif isinstance(value, ast.Call | ast.BinOp | ast.JoinedStr):
            resolved = _resolve(value, local_strings)
        else:
            resolved = _resolve(value, local_strings)
        if resolved is not None:
            for name in target_names:
                local_strings[name] = resolved
        if _contains_core(value):
            for name in target_names:
                local_core.setdefault(name, []).append(value)
    statements: list[Statement] = []
    for node in ast.walk(fn):
        if not isinstance(node, ast.Call) or _call_name(node) not in EXEC_NAMES:
            continue
        if not node.args:
            continue
        arg = node.args[0]
        if isinstance(arg, ast.Call) and _call_name(arg) == "text" and arg.args:
            resolved = _resolve(arg.args[0], local_strings)
            if resolved is None:
                statements.append(_dynamic_statement(node.lineno, "text(statement)"))
            else:
                statements.append(_raw_statement(node.lineno, resolved, tables))
            continue
        if isinstance(arg, ast.Name):
            resolved = local_strings.get(arg.id)
            if resolved is not None:
                statements.append(_raw_statement(node.lineno, resolved, tables))
                continue
            if arg.id in local_core:
                for expr in local_core[arg.id]:
                    statements.append(_core_statement(node.lineno, expr, table_vars))
                continue
            statements.append(_dynamic_statement(node.lineno, arg.id))
            continue
        if _contains_core(arg):
            statements.append(_core_statement(node.lineno, arg, table_vars))
            continue
        resolved = _resolve(arg, local_strings)
        if resolved is not None:
            statements.append(_raw_statement(node.lineno, resolved, tables))
            continue
        statements.append(_dynamic_statement(node.lineno, ast.unparse(arg)))
    for node in ast.walk(fn):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        owner = node.func.value
        if not isinstance(owner, ast.Name) or owner.id != "self":
            continue
        for arg in node.args:
            resolved = _resolve(arg, local_strings)
            if resolved and re.match(r"\s*(?:select|insert|update|delete|with)\b", resolved, re.I):
                statements.append(_raw_statement(node.lineno, resolved, tables))
    deduped: list[Statement] = []
    seen: set[tuple[int, str, str]] = set()
    for statement in statements:
        key = (statement.line, statement.kind, statement.detail)
        if key not in seen:
            seen.add(key)
            deduped.append(statement)
    return tuple(deduped)


def _self_calls(fn: ast.AST) -> tuple[str, ...]:
    names: list[str] = []
    for node in ast.walk(fn):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            owner = node.func.value
            if isinstance(owner, ast.Name) and owner.id == "self":
                names.append(node.func.attr)
    return tuple(dict.fromkeys(names))


def _is_db_touch(fn: ast.AST) -> bool:
    for node in ast.walk(fn):
        if not isinstance(node, ast.Call):
            continue
        name = _call_name(node)
        if name in EXEC_NAMES or name == "text":
            return True
        if _is_core_call(node):
            return True
    return False


def _scan_file(
    path: Path,
    rel: str,
    tables: dict[str, bool],
    table_vars: dict[str, str],
) -> list[CallableResult]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    consts = _module_consts(tree)
    results: list[CallableResult] = []

    def classify_direct(fn: ast.AST) -> tuple[Statement, ...]:
        return _function_statements(fn, consts, tables, table_vars)

    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            methods = {
                child.name: child
                for child in node.body
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))
            }
            own: dict[str, tuple[Statement, ...]] = {}
            for name, fn in methods.items():
                statements = _function_statements(fn, consts, tables, table_vars)
                if statements:
                    own[name] = statements
            touching = set(own)
            changed = True
            while changed:
                changed = False
                for name, fn in methods.items():
                    if name in touching:
                        continue
                    if any(c in touching for c in _self_calls(fn)):
                        touching.add(name)
                        changed = True
            for name in touching:
                fn = methods[name]
                symbol = f"{node.name}.{name}"
                delegated = tuple(c for c in _self_calls(fn) if c != name and c in touching)
                key = f"repositories/{rel}::{symbol}"
                results.append(
                    CallableResult(
                        path=rel,
                        line=fn.lineno,
                        symbol=symbol,
                        statements=own.get(name, ()),
                        delegated=delegated,
                        manifest_allowed=key in MANIFEST,
                    )
                )
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if not (_is_db_touch(node) or _function_statements(node, consts, tables, table_vars)):
                continue
            statements = classify_direct(node)
            if not statements and not _is_db_touch(node):
                continue
            key = f"repositories/{rel}::{node.name}"
            results.append(
                CallableResult(
                    path=rel,
                    line=node.lineno,
                    symbol=node.name,
                    statements=statements,
                    delegated=(),
                    manifest_allowed=key in MANIFEST,
                )
            )
    return results


def scan(repos_dir: Path, models_dir: Path | None = None) -> ScanResult:
    models = models_dir or DEFAULT_MODELS
    if not repos_dir.is_dir() or not models.is_dir():
        raise FileNotFoundError(f"repositories or models directory missing: {repos_dir}, {models}")
    tables, table_vars = _model_tables(models)
    paths = sorted(path for path in repos_dir.glob("*.py") if path.name != "__init__.py")
    callables: list[CallableResult] = []
    findings: list[Finding] = []
    for path in paths:
        rel = path.relative_to(repos_dir).as_posix()
        for result in _scan_file(path, rel, tables, table_vars):
            callables.append(result)
            if result.manifest_allowed:
                continue
            for statement in result.statements:
                if statement.kind == "dynamic":
                    findings.append(
                        Finding(
                            result.path,
                            statement.line,
                            result.symbol,
                            "DYNAMIC_SQL",
                            f"SQL statement could not be resolved statically ({statement.detail})",
                        )
                    )
                elif not statement.scoped:
                    findings.append(
                        Finding(
                            result.path,
                            statement.line,
                            result.symbol,
                            "UNSCOPED",
                            f"statement lacks a user_id scope: {statement.detail}",
                        )
                    )
                if statement.pair_missing:
                    findings.append(
                        Finding(
                            result.path,
                            statement.line,
                            result.symbol,
                            "PAIR_GAP",
                            "paper-scoped table alias lacks user_id: "
                            + ", ".join(statement.pair_missing),
                        )
                    )
    findings.extend(_delegated_findings(callables, findings))
    used = {f"repositories/{c.path}::{c.symbol}" for c in callables if c.manifest_allowed}
    return ScanResult(findings, callables, used)


def _delegated_findings(callables: list[CallableResult], findings: list[Finding]) -> list[Finding]:
    by_symbol = {(c.path, c.symbol): c for c in callables}
    extra: list[Finding] = []
    flagged = {(f.path, f.symbol) for f in findings}
    for result in callables:
        if result.manifest_allowed or (result.path, result.symbol) in flagged:
            continue
        for delegated in result.delegated:
            owner = result.symbol.split(".", 1)[0]
            target_symbol = f"{owner}.{delegated}" if "." in result.symbol else delegated
            target = by_symbol.get((result.path, target_symbol))
            if target is None or target.manifest_allowed:
                continue
            if (target.path, target.symbol) in flagged:
                extra.append(
                    Finding(
                        result.path,
                        result.line,
                        result.symbol,
                        "UNSCOPED",
                        f"delegates to unscoped {target_symbol}",
                    )
                )
                break
    return extra


def manifest_audit(repos_dir: Path, models_dir: Path | None = None) -> list[str]:
    try:
        result = scan(repos_dir, models_dir)
    except FileNotFoundError as exc:
        return [str(exc)]
    problems: list[str] = []
    discovered = {f"repositories/{c.path}::{c.symbol}": c for c in result.callables}
    for key, reason in MANIFEST.items():
        if not reason.strip():
            problems.append(f"empty reason for {key}")
        if key not in discovered:
            problems.append(f"stale manifest entry (no database callable): {key}")
    for key in result.manifest_used:
        if not MANIFEST.get(key, "").strip():
            problems.append(f"manifest entry without reason: {key}")
    return problems


def _emit(
    findings: list[Finding], callables: list[CallableResult], used: set[str], as_json: bool
) -> None:
    if as_json:
        print(
            json.dumps(
                {
                    "findings": [asdict(finding) for finding in findings],
                    "callables": len(callables),
                    "manifest_sites": sorted(used),
                    "ok": not findings,
                },
                indent=2,
            )
        )
        return
    for finding in findings:
        print(finding.render())
    if findings:
        print(
            f"tenant_scope: {len(findings)} finding(s) across {len(callables)} db callable(s); "
            f"{len(used)} manifest site(s)"
        )
    else:
        print(
            f"tenant_scope: clean ({len(callables)} db callable(s), {len(used)} manifest site(s))"
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repos", type=Path, default=DEFAULT_REPOS)
    parser.add_argument("--models", type=Path, default=DEFAULT_MODELS)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = scan(args.repos, args.models)
    except FileNotFoundError as exc:
        print(f"tenant_scope: NOT MEASURED: {exc}", file=sys.stderr)
        return 2
    if not result.callables:
        print(
            f"tenant_scope: NOT MEASURED: no database callables under {args.repos}",
            file=sys.stderr,
        )
        return 2
    findings = list(result.findings)
    if args.repos.resolve() == DEFAULT_REPOS.resolve():
        for problem in manifest_audit(args.repos, args.models):
            findings.append(Finding("MANIFEST", 0, "<manifest>", "MANIFEST", problem))
    _emit(findings, result.callables, result.manifest_used, args.json)
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
