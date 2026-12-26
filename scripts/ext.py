"""The one front door for Tea source-plugin extensions: new, check, list.

Reads the backend manifest contract rather than a second copy, renders the checked recipe in
`scripts/ext_recipe/source`, and names every finding with a code and a fix. Offline; no network.

    uv run python scripts/ext.py list
    uv run python scripts/ext.py new source <id> --dir <plugins-dir> [--name <display name>]
    uv run python scripts/ext.py check [<plugin-folder>]
    make ext ARGS="check plugins/rss"

Exit: 0 clean · 1 findings/refusal · 2 NOT MEASURED (missing path or destination).
"""

from __future__ import annotations

import argparse
import ast
import os
import re
import shutil
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT / "backend"), str(ROOT)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from app.plugins.errors import ManifestError  # noqa: E402
from app.plugins.manifest import load_manifest  # noqa: E402

RECIPE_REL = Path("scripts/ext_recipe/source")
EXAMPLE_REL = Path("backend/tests/fixtures/plugins/recipe_demo")
DOCS_REL = Path("docs/extension-seams.md")
RECIPE_DIR = ROOT / RECIPE_REL
EXAMPLE_DIR = ROOT / EXAMPLE_REL
PLUGIN_ID = re.compile(r"^[a-z][a-z0-9_]{0,31}$")
PLUGIN_SDK_MODULES = (
    "app.plugins.sdk",
    "app.plugins.feedparse",
    "app.plugins.feedpages",
    "app.plugins.fullstory",
    "app.plugins.recipe",
)
DB_MODULES = ("sqlalchemy", "psycopg", "psycopg2", "asyncpg", "alembic")
DIRECT_HTTP_SYMBOLS: dict[str, str] = {
    "httpx": "get post put patch delete head options request stream Client AsyncClient",
    "requests": "get post put patch delete head options request Session",
    "aiohttp": "request ClientSession",
    "urllib3": "request PoolManager ProxyManager HTTPConnectionPool HTTPSConnectionPool",
    "http.client": "HTTPConnection HTTPSConnection",
    "urllib.request": "urlopen build_opener OpenerDirector",
}

FIXES: dict[str, str] = {
    "missing_manifest": (
        "add plugin.toml to the folder; copy scripts/ext_recipe/source/plugin.toml.tmpl"
    ),
    "missing_recipe": "restore scripts/ext_recipe/source from version control",
    "id_dir_mismatch": (
        "rename the folder to the manifest id, or set id in plugin.toml to the folder name"
    ),
    "missing_module": (
        "create <id>/__init__.py exporting async def fetch(ctx, config); "
        "see scripts/ext_recipe/source/fetch.py.tmpl"
    ),
    "bad_module": "fix the Python syntax in the plugin module file",
    "missing_fetch": "export a top-level async def fetch(ctx, config) from <id>/__init__.py",
    "bad_fetch_signature": (
        "make fetch callable with two positional arguments, async def fetch(ctx, config), "
        "with no other required parameters"
    ),
    "forbidden_import": (
        "import only the plugin SDK (app.plugins.sdk, app.plugins.feedparse, "
        "app.plugins.feedpages, app.plugins.fullstory, app.plugins.recipe), relative sibling "
        "modules and the standard library; drop other app modules and DB drivers"
    ),
    "direct_http": (
        "use ctx.http for network requests (for example await ctx.http.get(url)), remove direct "
        "HTTP client calls or construction; exception-only references such as httpx.HTTPError "
        "are fine"
    ),
    "missing_readme": (
        "add README.md whose first # heading is the plugin name; "
        "copy scripts/ext_recipe/source/README.md.tmpl"
    ),
    "readme_name_drift": (
        "set README.md's first heading to the manifest name, or update name in plugin.toml"
    ),
    "example_drift": (
        "delete backend/tests/fixtures/plugins/recipe_demo and run "
        'make ext ARGS="new source recipe_demo --dir backend/tests/fixtures/plugins" '
        "(the render comes from scripts/ext_recipe/source); never hand-edit the example"
    ),
    "docs_drift": (
        "restore the source plugin front door section in docs/extension-seams.md "
        "(recipe path, example path, commands and finding codes)"
    ),
    "manifest_unreadable": (
        "make plugin.toml valid TOML; copy scripts/ext_recipe/source/plugin.toml.tmpl"
    ),
    "manifest_missing_field": (
        "add the missing field to plugin.toml; required fields are id, name, version, sdk, produces"
    ),
    "manifest_unknown_field": (
        "remove the unknown field; allowed fields are id, name, version, sdk, produces, "
        "data_class, timeout_s, config, auth, credit"
    ),
    "manifest_bad_id": (
        "set id to lowercase letters, digits and underscores starting with a letter, "
        'max 32 chars (e.g. "recipe_demo")'
    ),
    "manifest_bad_produces": (
        'set produces to a non-empty list of "type@version" entries (e.g. ["article@1"])'
    ),
    "manifest_bad_data_class": 'set data_class = "public" ("personal" is reserved)',
    "manifest_bad_sdk_range": 'set sdk = ">=1.0,<2.0" and timeout_s to a positive integer',
    "manifest_sdk_incompatible": (
        'widen sdk so it includes the installed SDK_VERSION (use ">=1.0,<2.0")'
    ),
    "manifest_missing_identity": (
        'add a [config] schema with one top-level "readOnly": true property listed in required '
        "(or given a default); identity is read-only config fields"
    ),
    "manifest_bad_config_schema": (
        "fix config.schema.json to a valid Draft 2020-12 object schema with string secret fields; "
        'a "readOnly" identity field must not be secret and must be required or have a default'
    ),
    "manifest_bad_auth": ("set auth.provider to a supported provider, or remove the [auth] table"),
    "manifest_bad_credit": (
        'set [credit] to a table with non-empty single-line \"text\" and an optional absolute '
        'http(s) \"url\", or remove the table for default-off credit metadata'
    ),
    "bad_kind": (
        'only "source" has a checked recipe; add a second real seam before extending kinds'
    ),
    "bad_id": (
        "use lowercase letters, digits and underscores starting with a letter, max 32 chars"
    ),
    "bad_name": (
        "use a printable single-line name under 80 characters without quotes or backslashes"
    ),
    "missing_destination": (
        "pass --dir <plugins-dir> (the folder PLUGINS_DIR points at, "
        "or plugins/ for a first-party plugin)"
    ),
    "target_exists": (
        "choose a new id or remove the existing target folder first; scaffolding never overwrites"
    ),
    "bad_destination": (
        "pass a plugins folder (plugins/ for a first-party plugin, or the folder PLUGINS_DIR "
        "points at outside the repository); the repository root itself is never scaffolded into"
    ),
    "not_measured": (
        "pass a plugin folder that exists, or omit the path to check the whole repository"
    ),
}

DOC_MARKERS = (
    "scripts/ext.py",
    "scripts/ext_recipe/source",
    "backend/tests/fixtures/plugins/recipe_demo",
    "make ext",
)


@dataclass(frozen=True)
class Finding:
    code: str
    path: str
    message: str
    fix: str

    def render(self) -> str:
        return f"{self.path}: {self.code}: {self.message}\n  fix: {self.fix}"


class ExtError(Exception):
    def __init__(self, code: str, message: str, exit_code: int = 1) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.exit_code = exit_code


def finding(code: str, path: str, message: str, fix: str | None = None) -> Finding:
    return Finding(code, path, message, fix or FIXES[code])


def _display(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.name


def render_source(plugin_id: str, name: str | None = None) -> dict[str, str]:
    if not PLUGIN_ID.match(plugin_id):
        raise ExtError("bad_id", f"id {plugin_id!r} must match {PLUGIN_ID.pattern}")
    display = (name if name is not None else plugin_id.replace("_", " ").title()).strip()
    if (
        not display
        or len(display) > 80
        or any(ch in display for ch in ('"', "\\", "\n", "\r"))
        or not display.isprintable()
    ):
        raise ExtError("bad_name", f"name {display!r} is not printable single-line text")
    if not RECIPE_DIR.is_dir():
        raise ExtError("missing_recipe", f"recipe folder {RECIPE_DIR} is missing")
    rendered: dict[str, str] = {}
    for source in sorted(RECIPE_DIR.glob("*.tmpl")):
        target_name = source.name.removesuffix(".tmpl")
        if target_name == "fetch.py":
            target_name = f"{plugin_id}/__init__.py"
        text = source.read_text(encoding="utf-8")
        rendered[target_name] = text.replace("__ID__", plugin_id).replace("__NAME__", display)
    if not rendered:
        raise ExtError("missing_recipe", f"recipe folder {RECIPE_DIR} contains no *.tmpl files")
    return rendered


def _import_targets(tree: ast.AST) -> list[tuple[str, int]]:
    targets: list[tuple[str, int]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            targets.extend((alias.name, 0) for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                targets.append((base, node.level))
                continue
            for alias in node.names:
                targets.append((f"{base}.{alias.name}" if base else alias.name, 0))
    return targets


def _forbidden_import(module: str) -> str | None:
    root = module.split(".", 1)[0]
    if root in DB_MODULES:
        return f"imports {module!r}, a database driver"
    if module == "app" or module.startswith("app."):
        allowed = any(
            module == permitted or module.startswith(f"{permitted}.")
            for permitted in PLUGIN_SDK_MODULES
        )
        if not allowed:
            return f"imports {module!r}, outside the plugin SDK"
    return None


def _import_findings(tree: ast.AST, rel: str) -> list[Finding]:
    findings: list[Finding] = []
    seen: set[str] = set()
    for module, level in _import_targets(tree):
        if level:
            if level == 1:
                continue
            marker = f"relative:{level}:{module}"
            if marker in seen:
                continue
            seen.add(marker)
            findings.append(
                finding(
                    "forbidden_import",
                    rel,
                    f"relative import {'.' * level}{module} escapes the plugin package",
                )
            )
            continue
        reason = _forbidden_import(module)
        if reason is None or module in seen:
            continue
        seen.add(module)
        findings.append(finding("forbidden_import", rel, reason))
    return findings


def _direct_http_kind(symbol: str) -> str | None:
    for module, members in DIRECT_HTTP_SYMBOLS.items():
        prefix = f"{module}."
        if symbol.startswith(prefix):
            member = symbol[len(prefix) :]
            if member in members.split():
                construction = member.endswith(
                    ("Client", "Session", "Manager", "Pool", "Connection")
                )
                return "client construction" if construction else "call"
    return None


def _import_bindings(tree: ast.AST) -> dict[str, str]:
    bindings: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".", 1)[0]
                bindings[alias.asname or root] = alias.name if alias.asname else root
        elif isinstance(node, ast.ImportFrom) and not node.level and node.module:
            for alias in node.names:
                if alias.name != "*":
                    bindings[alias.asname or alias.name] = f"{node.module}.{alias.name}"
    return bindings


def _resolved_symbol(node: ast.expr, bindings: dict[str, str]) -> str | None:
    attrs: list[str] = []
    while isinstance(node, ast.Attribute):
        attrs.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name) or node.id not in bindings:
        return None
    return ".".join([bindings[node.id], *reversed(attrs)])


def _http_findings(tree: ast.AST, rel: str) -> list[Finding]:
    bindings = _import_bindings(tree)
    located: list[tuple[int, int, str]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        symbol = _resolved_symbol(node.func, bindings)
        kind = _direct_http_kind(symbol) if symbol is not None else None
        if symbol is None or kind is None:
            continue
        written = ast.unparse(node.func)
        detail = f"{written} ({symbol})" if written != symbol else symbol
        message = (
            f"line {node.lineno}: direct HTTP {kind} {detail} bypasses the shared fetch client"
        )
        located.append((node.lineno, node.col_offset, message))
    return [finding("direct_http", rel, message) for _, _, message in sorted(located)]


def _fetch_accepts_two_positional(args: ast.arguments) -> bool:
    positional = [*args.posonlyargs, *args.args]
    if len(positional) - len(args.defaults) > 2:
        return False
    if args.vararg is None and len(positional) < 2:
        return False
    return all(default is not None for default in args.kw_defaults)


def _fetch_findings(tree: ast.Module, rel: str) -> list[Finding]:
    fetches = [
        node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "fetch"
    ]
    if not fetches or not isinstance(fetches[-1], ast.AsyncFunctionDef):
        return [finding("missing_fetch", rel, "no top-level async def fetch(ctx, config)")]
    if not _fetch_accepts_two_positional(fetches[-1].args):
        return [
            finding(
                "bad_fetch_signature",
                rel,
                "fetch must take two positional arguments (ctx, config) "
                "and no other required parameters",
            )
        ]
    return []


def _check_schema(manifest: object, folder: Path) -> list[Finding]:
    if getattr(manifest, "config_schema", None) is not None:
        return []
    return [
        finding(
            "manifest_missing_identity",
            f"{folder.name}/plugin.toml",
            "plugin has no [config] schema, so it declares no source identity",
        )
    ]


def _check_module(folder: Path, plugin_id: str) -> list[Finding]:
    package = folder / plugin_id
    init = package / "__init__.py"
    init_rel = f"{folder.name}/{plugin_id}/__init__.py"
    if not init.is_file():
        return [finding("missing_module", init_rel, "plugin module file is missing")]
    findings: list[Finding] = []
    init_tree: ast.Module | None = None
    for path in sorted(package.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        rel = f"{folder.name}/{path.relative_to(folder).as_posix()}"
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except SyntaxError as exc:
            findings.append(finding("bad_module", rel, f"line {exc.lineno}: {exc.msg}"))
            continue
        if path == init:
            init_tree = tree
        findings.extend(_import_findings(tree, rel))
        findings.extend(_http_findings(tree, rel))
    if init_tree is not None:
        findings.extend(_fetch_findings(init_tree, init_rel))
    return findings


def _check_readme(folder: Path, name: str) -> list[Finding]:
    readme = folder / "README.md"
    rel = f"{folder.name}/README.md"
    if not readme.is_file():
        return [finding("missing_readme", rel, "README.md is missing")]
    match = re.search(r"^#\s+(.+?)\s*$", readme.read_text(encoding="utf-8"), re.MULTILINE)
    if match is None:
        return [finding("readme_name_drift", rel, "README.md has no # heading")]
    heading = match.group(1)
    if heading != name:
        return [
            finding(
                "readme_name_drift",
                rel,
                f"heading {heading!r} does not match plugin name {name!r}",
            )
        ]
    return []


def check_folder(folder: Path, root: Path | None = None) -> list[Finding]:
    folder = folder.resolve()
    shown = folder.name if root is None else _display(root, folder)
    manifest_path = folder / "plugin.toml"
    if not manifest_path.is_file():
        return [
            finding(
                "missing_manifest",
                f"{shown}/plugin.toml",
                "folder has no plugin.toml",
            )
        ]
    try:
        manifest = load_manifest(manifest_path)
    except ManifestError as exc:
        return [finding(f"manifest_{exc.kind}", f"{shown}/plugin.toml", exc.detail)]
    findings: list[Finding] = []
    if manifest.id != folder.name:
        findings.append(
            finding(
                "id_dir_mismatch",
                f"{shown}/plugin.toml",
                f"manifest id {manifest.id!r} does not match folder name {folder.name!r}",
                f"rename the folder to {manifest.id}, or set id = {folder.name!r} in plugin.toml",
            )
        )
    findings.extend(_check_schema(manifest, folder))
    findings.extend(_check_module(folder, manifest.id))
    findings.extend(_check_readme(folder, manifest.name))
    return findings


def _read_tree(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): path.read_text(encoding="utf-8")
        for path in sorted(root.rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc"
    }


def example_drift(root: Path, example: Path | None = None) -> list[Finding]:
    target = example if example is not None else root / EXAMPLE_REL
    try:
        expected = render_source("recipe_demo")
    except ExtError as exc:
        return [finding(exc.code, "scripts/ext_recipe/source", exc.message)]
    if not target.is_dir():
        return [
            finding(
                "example_drift",
                _display(root, target),
                "shared example folder is missing",
            )
        ]
    actual = _read_tree(target)
    findings: list[Finding] = []
    for rel in sorted(set(expected) | set(actual)):
        if rel not in actual:
            findings.append(
                finding("example_drift", f"{target.name}/{rel}", "missing from the shared example")
            )
        elif rel not in expected:
            findings.append(
                finding("example_drift", f"{target.name}/{rel}", "not produced by the recipe")
            )
        elif actual[rel] != expected[rel]:
            findings.append(
                finding(
                    "example_drift",
                    f"{target.name}/{rel}",
                    "differs from the recipe render",
                )
            )
    return findings


def docs_drift(doc: Path) -> list[Finding]:
    rel = DOCS_REL.as_posix()
    if not doc.is_file():
        return [finding("docs_drift", rel, "owner page is missing")]
    text = doc.read_text(encoding="utf-8")
    missing_markers = [marker for marker in DOC_MARKERS if marker not in text]
    missing_codes = [code for code in FIXES if f"`{code}`" not in text]
    if not missing_markers and not missing_codes:
        return []
    parts: list[str] = []
    if missing_markers:
        parts.append("missing " + ", ".join(missing_markers))
    if missing_codes:
        parts.append("missing finding codes " + ", ".join(missing_codes))
    return [finding("docs_drift", rel, "; ".join(parts))]


def check_repo(root: Path) -> list[Finding]:
    findings: list[Finding] = []
    findings.extend(docs_drift(root / DOCS_REL))
    findings.extend(example_drift(root))
    example = root / EXAMPLE_REL
    if example.is_dir():
        findings.extend(check_folder(example, root))
    plugins = root / "plugins"
    if plugins.is_dir():
        for folder in sorted(path for path in plugins.iterdir() if path.is_dir()):
            findings.extend(check_folder(folder, root))
    return findings


def _schema_columns(schema: dict[str, object] | None) -> tuple[str, str]:
    if not isinstance(schema, dict):
        return "-", "-"
    properties = schema.get("properties", {})
    if not isinstance(properties, dict):
        return "-", "-"
    identity: list[str] = []
    settings: list[str] = []
    for key, prop in sorted(properties.items()):
        if not isinstance(prop, dict):
            continue
        if prop.get("readOnly") is True:
            identity.append(key)
        elif prop.get("secret") is True:
            settings.append(f"{key}(secret)")
        else:
            settings.append(key)
    return ",".join(identity) or "-", ",".join(settings) or "-"


def _catalog_row(root: Path, folder: Path) -> list[str]:
    shown = _display(root, folder)
    try:
        manifest = load_manifest(folder / "plugin.toml")
    except ManifestError as exc:
        return [
            folder.name,
            f"! manifest_{exc.kind}: {exc.detail}",
            "-",
            "-",
            "-",
            "-",
            "-",
            f'make ext ARGS="check {shown}"',
        ]
    identity, settings = _schema_columns(manifest.config_schema)
    docs = f"{shown}/README.md" if (folder / "README.md").is_file() else "MISSING README"
    return [
        manifest.id,
        manifest.name,
        manifest.version,
        ",".join(manifest.produces),
        identity,
        settings,
        docs,
        f'make ext ARGS="check {shown}"',
    ]


def catalog_lines(root: Path = ROOT) -> list[str]:
    rows: list[list[str]] = []
    for folder in sorted((root / "plugins").glob("*")):
        if folder.is_dir() and (folder / "plugin.toml").is_file():
            rows.append(_catalog_row(root, folder))
    example = root / EXAMPLE_REL
    if example.is_dir():
        rows.append(_catalog_row(root, example))
    header = ["id", "name", "version", "produces", "identity", "settings", "docs", "check"]
    widths = [max(len(row[index]) for row in [header, *rows]) for index in range(len(header))]
    lines = ["  ".join(cell.ljust(widths[index]) for index, cell in enumerate(header))]
    lines.append("  ".join("-" * width for width in widths))
    lines.extend(
        "  ".join(cell.ljust(widths[index]) for index, cell in enumerate(row)) for row in rows
    )
    lines += [
        "",
        "recipe: scripts/ext_recipe/source  (source plugin; placeholders __ID__, __NAME__)",
        "example: backend/tests/fixtures/plugins/recipe_demo",
        "docs: docs/extension-seams.md",
        'new: make ext ARGS="new source <id> --dir <plugins-dir>"',
        'check: make ext ARGS="check <folder>"',
    ]
    return lines


def scaffold(
    kind: str, plugin_id: str, destination: Path | None, name: str | None = None
) -> tuple[Path, list[str]]:
    if kind != "source":
        raise ExtError("bad_kind", f"unknown extension kind {kind!r}")
    if destination is None:
        raise ExtError("missing_destination", "no destination directory was passed", exit_code=2)
    files = render_source(plugin_id, name)
    parent = destination.resolve()
    if str(parent) == str(ROOT.resolve()):
        raise ExtError(
            "bad_destination",
            "refusing to scaffold into the repository root",
            exit_code=1,
        )
    target = parent / plugin_id
    if target.exists():
        raise ExtError("target_exists", f"{target} already exists")
    parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=f".{plugin_id}-", dir=parent))
    try:
        created: list[str] = []
        for rel, content in files.items():
            path = stage / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            created.append(rel)
        os.rename(stage, target)
    except Exception:
        shutil.rmtree(stage, ignore_errors=True)
        raise
    return target, sorted(created)


def _fail(error: ExtError) -> int:
    if error.exit_code == 2:
        print(f"NOT MEASURED: {error.code}: {error.message}")
        print(f"  fix: {FIXES.get(error.code, error.message)}")
    else:
        print(f"{error.code}: {error.message}")
        print(f"  fix: {FIXES.get(error.code, error.message)}")
    return error.exit_code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="ext.py", description="Tea source-plugin extensions: new, check, list"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="list source plugins with owner docs, recipe and check")
    new = commands.add_parser("new", help="render the checked recipe into a new plugin folder")
    new.add_argument("kind")
    new.add_argument("id")
    new.add_argument("--dir", dest="destination")
    new.add_argument("--name")
    check = commands.add_parser("check", help="check one plugin folder, or the repo when no path")
    check.add_argument("path", nargs="?")
    args = parser.parse_args(argv)

    if args.command == "list":
        print("\n".join(catalog_lines(ROOT)))
        return 0
    if args.command == "new":
        destination = Path(args.destination) if args.destination else None
        try:
            target, created = scaffold(args.kind, args.id, destination, args.name)
        except ExtError as exc:
            return _fail(exc)
        print(f"created {target} ({len(created)} files):")
        for rel in created:
            print(f"  {rel}")
        print(f'next: make ext ARGS="check {target}"')
        return 0
    if args.path is None:
        findings = check_repo(ROOT)
        checked = len(list((ROOT / "plugins").glob("*/plugin.toml"))) + 1
    else:
        path = Path(args.path).resolve()
        if not path.is_dir():
            return _fail(ExtError("not_measured", f"{path} is not a plugin folder", exit_code=2))
        findings = check_folder(path, ROOT)
        checked = 1
    for item in findings:
        print(item.render())
    if findings:
        print(f"{len(findings)} findings — fix each line above")
        return 1
    print(f"0 findings — {checked} extension(s) checked")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
