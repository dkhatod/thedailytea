"""The source-plugin extension front door: recipe, scaffold, check, list and drift.

The recipe is executable data: `ext new` renders it, the shared example is that render
byte for byte, `ext check` reads the backend manifest contract rather than a second copy,
and every error names a code and a fix an agent can apply offline.
"""

from __future__ import annotations

import asyncio
import json
import shutil
import sys
import tomllib
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "backend"))
sys.path.insert(0, str(REPO / "scripts"))

import ext  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

from app.plugins.host import PluginHost  # noqa: E402

SCRIPT = REPO / "scripts" / "ext.py"
EXAMPLE = REPO / "backend" / "tests" / "fixtures" / "plugins" / "recipe_demo"
FEED = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss xmlns:content="http://purl.org/rss/1.0/modules/content/" version="2.0"><channel>
<title>Example Feed</title>
<item>
  <title>First story</title>
  <link>https://example.com/story</link>
  <guid>story-1</guid>
  <description>One sentence of story text for the card.</description>
  <content:encoded><![CDATA[<p>The full story body the paper can print.</p>]]></content:encoded>
</item>
</channel></rss>
"""


def run_cli(*args: str, cwd: Path = REPO) -> Any:
    return proc.run([sys.executable, str(SCRIPT), *args], cwd=cwd, timeout=30)


def read_tree(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): path.read_text(encoding="utf-8")
        for path in sorted(root.rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc"
    }


class FakeHttp:
    async def get(self, url: str, headers: dict[str, str] | None = None) -> Any:
        return SimpleNamespace(status_code=200, content=FEED)


def fake_ctx() -> Any:
    return SimpleNamespace(http=FakeHttp(), state={}, log=lambda *args, **kwargs: None)


def load_one(root: Path, plugin_id: str) -> Any:
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        loaded, skipped = PluginHost(root).discover()
    finally:
        sys.dont_write_bytecode = previous
    assert skipped == [], skipped
    return next(plugin for plugin in loaded if plugin.manifest.id == plugin_id)


def copy_example(dest: Path) -> Path:
    target = dest / EXAMPLE.name
    shutil.copytree(EXAMPLE, target)
    return target


def test_recipe_renders_the_shared_example_byte_for_byte() -> None:
    assert ext.render_source("recipe_demo") == read_tree(EXAMPLE)


def test_repo_check_is_green_for_builtins_example_and_docs() -> None:
    findings = ext.check_repo(REPO)
    assert findings == [], [finding.render() for finding in findings]
    result = run_cli("check")
    assert result.code == 0, result.stdout + result.stderr
    assert "0 findings" in result.stdout


def test_list_prints_ids_docs_recipe_and_check_commands() -> None:
    result = run_cli("list")
    assert result.code == 0, result.stdout + result.stderr
    ids = sorted(path.parent.name for path in (REPO / "plugins").glob("*/plugin.toml"))
    for plugin_id in [*ids, "recipe_demo"]:
        assert plugin_id in result.stdout, plugin_id
    for marker in (
        "scripts/ext_recipe/source",
        "docs/extension-seams.md",
        'make ext ARGS="new source',
        'make ext ARGS="check',
    ):
        assert marker in result.stdout, marker


def test_new_scaffold_passes_check_and_fetches_without_core_edits(tmp_path: Path) -> None:
    parent = tmp_path / "plugins-dir"
    result = run_cli(
        "new", "source", "daily_digest", "--dir", str(parent), "--name", "Daily Digest"
    )
    assert result.code == 0, result.stdout + result.stderr
    folder = parent / "daily_digest"
    assert (folder / "plugin.toml").is_file()
    assert (folder / "daily_digest" / "__init__.py").is_file()
    manifest = tomllib.loads((folder / "plugin.toml").read_text(encoding="utf-8"))
    assert manifest["id"] == "daily_digest"
    assert manifest["name"] == "Daily Digest"
    schema = json.loads((folder / "config.schema.json").read_text(encoding="utf-8"))
    assert [key for key, prop in schema["properties"].items() if prop.get("readOnly")] == ["url"]
    checked = run_cli("check", str(folder))
    assert checked.code == 0, checked.stdout + checked.stderr
    plugin = load_one(parent, "daily_digest")
    items = asyncio.run(plugin.module.fetch(fake_ctx(), {"url": "https://example.com/feed.xml"}))
    assert isinstance(items, list), items
    assert items[0]["title"] == "First story"
    assert items[0]["type"] == "article"


def test_shared_example_loads_and_fetches_in_the_real_host() -> None:
    plugin = load_one(EXAMPLE.parent, "recipe_demo")
    items = asyncio.run(plugin.module.fetch(fake_ctx(), {"url": "https://example.com/feed.xml"}))
    assert isinstance(items, list), items
    assert items[0]["url"] == "https://example.com/story"


def test_manual_edit_keeps_the_contract_without_core_edits(tmp_path: Path) -> None:
    folder = copy_example(tmp_path)
    toml = (folder / "plugin.toml").read_text(encoding="utf-8")
    toml = toml.replace('name = "Recipe Demo"', 'name = "My Manual Feed"')
    toml = toml.replace('version = "0.1.0"', 'version = "0.2.0"')
    (folder / "plugin.toml").write_text(toml, encoding="utf-8")
    readme = (folder / "README.md").read_text(encoding="utf-8")
    (folder / "README.md").write_text(
        readme.replace("# Recipe Demo", "# My Manual Feed"), encoding="utf-8"
    )
    schema = json.loads((folder / "config.schema.json").read_text(encoding="utf-8"))
    schema["title"] = "My Manual Feed"
    schema["properties"]["include_images"]["default"] = False
    (folder / "config.schema.json").write_text(
        json.dumps(schema, indent=2) + "\n", encoding="utf-8"
    )
    assert ext.check_folder(folder) == []
    plugin = load_one(tmp_path, "recipe_demo")
    assert plugin.manifest.version == "0.2.0"
    items = asyncio.run(
        plugin.module.fetch(
            fake_ctx(), {"url": "https://example.com/feed.xml", "include_images": False}
        )
    )
    assert isinstance(items, list) and items[0]["title"] == "First story"
    assert ext.check_repo(REPO) == []


def test_agent_copy_adapt_rename_passes_check_and_loads(tmp_path: Path) -> None:
    folder = copy_example(tmp_path)
    renamed = tmp_path / "news_radar"
    folder.rename(renamed)
    (renamed / "recipe_demo").rename(renamed / "news_radar")
    for path in renamed.rglob("*"):
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        text = text.replace("recipe_demo", "news_radar").replace("Recipe Demo", "News Radar")
        path.write_text(text, encoding="utf-8")
    assert ext.check_folder(renamed) == []
    plugin = load_one(tmp_path, "news_radar")
    items = asyncio.run(plugin.module.fetch(fake_ctx(), {"url": "https://example.com/feed.xml"}))
    assert isinstance(items, list) and items[0]["title"] == "First story"


def test_misnamed_and_invalid_extensions_fail_with_actionable_fix_text(tmp_path: Path) -> None:
    renamed = copy_example(tmp_path)
    renamed.rename(tmp_path / "wrong_folder")
    findings = ext.check_folder(tmp_path / "wrong_folder")
    assert [(f.code, f.path) for f in findings] == [("id_dir_mismatch", "wrong_folder/plugin.toml")]
    assert "rename the folder to recipe_demo" in findings[0].fix
    result = run_cli("check", str(tmp_path / "wrong_folder"))
    assert result.code == 1
    assert "id_dir_mismatch" in result.stdout
    assert "fix:" in result.stdout


def test_each_contract_and_docs_defect_names_its_code_and_fix(tmp_path: Path) -> None:
    cases: list[tuple[str, str, Any]] = []

    def case(name: str, expected: str, mutate: Any) -> None:
        folder = copy_example(tmp_path / name)
        mutate(folder)
        findings = ext.check_folder(folder)
        assert expected in [f.code for f in findings], [f.render() for f in findings]
        chosen = next(f for f in findings if f.code == expected)
        assert chosen.fix.strip(), chosen
        cases.append((name, expected, chosen.fix))

    def bad_sdk(folder: Path) -> None:
        path = folder / "plugin.toml"
        path.write_text(
            path.read_text(encoding="utf-8").replace('sdk = ">=1.0,<2.0"', 'sdk = ">=2.0"'),
            encoding="utf-8",
        )

    def bad_id(folder: Path) -> None:
        path = folder / "plugin.toml"
        text = path.read_text(encoding="utf-8").replace('id = "recipe_demo"', 'id = "Bad-Id"')
        path.write_text(text, encoding="utf-8")

    def no_identity(folder: Path) -> None:
        path = folder / "config.schema.json"
        schema = json.loads(path.read_text(encoding="utf-8"))
        schema["properties"]["url"].pop("readOnly")
        path.write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")

    def bad_identity(folder: Path) -> None:
        path = folder / "config.schema.json"
        schema = json.loads(path.read_text(encoding="utf-8"))
        schema["properties"]["url"]["secret"] = True
        path.write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")

    def no_schema(folder: Path) -> None:
        path = folder / "plugin.toml"
        path.write_text(
            path.read_text(encoding="utf-8").replace(
                '[config]\nschema = "config.schema.json"\n', ""
            ),
            encoding="utf-8",
        )

    def no_module(folder: Path) -> None:
        shutil.rmtree(folder / "recipe_demo")

    def sync_fetch(folder: Path) -> None:
        path = folder / "recipe_demo" / "__init__.py"
        path.write_text(
            path.read_text(encoding="utf-8").replace("async def fetch", "def fetch"),
            encoding="utf-8",
        )

    def bad_fetch_signature(folder: Path) -> None:
        path = folder / "recipe_demo" / "__init__.py"
        path.write_text(
            path.read_text(encoding="utf-8").replace(
                "async def fetch(ctx, config: dict[str, object])", "async def fetch()"
            ),
            encoding="utf-8",
        )

    def internal_import(folder: Path) -> None:
        path = folder / "recipe_demo" / "__init__.py"
        path.write_text(
            "from app.services.sources import follow\n" + path.read_text(encoding="utf-8"),
            encoding="utf-8",
        )

    def no_readme(folder: Path) -> None:
        (folder / "README.md").unlink()

    def stale_readme(folder: Path) -> None:
        path = folder / "README.md"
        path.write_text(
            path.read_text(encoding="utf-8").replace("# Recipe Demo", "# Old Name"),
            encoding="utf-8",
        )

    case("sdk", "manifest_sdk_incompatible", bad_sdk)
    case("bad_id", "manifest_bad_id", bad_id)
    case("no_identity", "manifest_missing_identity", no_identity)
    case("bad_identity", "manifest_bad_config_schema", bad_identity)
    case("no_schema", "manifest_missing_identity", no_schema)
    case("no_module", "missing_module", no_module)
    case("sync_fetch", "missing_fetch", sync_fetch)
    case("bad_fetch_signature", "bad_fetch_signature", bad_fetch_signature)
    case("internal_import", "forbidden_import", internal_import)
    case("no_readme", "missing_readme", no_readme)
    case("stale_readme", "readme_name_drift", stale_readme)
    assert len(cases) == 11


def mutate_example(
    tmp_path: Path,
    name: str,
    *,
    imports: str = "",
    call: str | None = None,
    body: str | None = None,
) -> Path:
    folder = copy_example(tmp_path / name)
    path = folder / "recipe_demo" / "__init__.py"
    source = path.read_text(encoding="utf-8")
    if imports:
        source = source.replace(
            "from app.plugins.feedparse", f"{imports}\nfrom app.plugins.feedparse", 1
        )
    if call is not None:
        original = '    response = await ctx.http.get(url, headers={"Accept": FEED_ACCEPT})'
        assert original in source
        source = source.replace(original, f"    response = {call}", 1)
    if body is not None:
        original = '    response = await ctx.http.get(url, headers={"Accept": FEED_ACCEPT})'
        assert original in source
        source = source.replace(original, body, 1)
    path.write_text(source, encoding="utf-8")
    return folder


def test_direct_http_mutants_fail_with_ctx_http_remedy_and_internal_import_rejects(
    tmp_path: Path,
) -> None:
    original = copy_example(tmp_path / "original")
    assert ext.check_folder(original) == []
    clean = run_cli("check", str(original))
    assert clean.code == 0, clean.stdout + clean.stderr
    assert "0 findings" in clean.stdout

    internal = copy_example(tmp_path / "internal_import")
    init = internal / "recipe_demo" / "__init__.py"
    init.write_text(
        "from app.services.sources import follow\n" + init.read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    internal_findings = ext.check_folder(internal)
    assert [(f.code, f.path) for f in internal_findings] == [
        ("forbidden_import", "recipe_demo/recipe_demo/__init__.py")
    ]
    internal_cli = run_cli("check", str(internal))
    assert internal_cli.code == 1, internal_cli.stdout + internal_cli.stderr
    assert "forbidden_import" in internal_cli.stdout

    direct = mutate_example(
        tmp_path,
        "direct_http",
        imports="import httpx",
        call='httpx.get(url, headers={"Accept": FEED_ACCEPT})',
    )
    findings = ext.check_folder(direct)
    assert [(f.code, f.path) for f in findings] == [
        ("direct_http", "recipe_demo/recipe_demo/__init__.py")
    ]
    assert "use ctx.http" in findings[0].fix
    assert "httpx.get" in findings[0].message
    direct_cli = run_cli("check", str(direct))
    assert direct_cli.code == 1, direct_cli.stdout + direct_cli.stderr
    assert "direct_http" in direct_cli.stdout
    assert "use ctx.http" in direct_cli.stdout
    assert "fix:" in direct_cli.stdout
    assert "NOT MEASURED" not in direct_cli.stdout


def test_direct_http_calls_client_construction_and_import_aliases_are_rejected(
    tmp_path: Path,
) -> None:
    cases = {
        "httpx_get": (
            "import httpx",
            'httpx.get(url, headers={"Accept": FEED_ACCEPT})',
        ),
        "httpx_client": ("import httpx", "httpx.Client()"),
        "httpx_async_client": ("import httpx", "httpx.AsyncClient()"),
        "httpx_import_alias_call": (
            "import httpx as net",
            'net.get(url, headers={"Accept": FEED_ACCEPT})',
        ),
        "httpx_import_alias_client": ("import httpx as net", "net.AsyncClient()"),
        "httpx_from_alias_call": (
            "from httpx import get as fetch_feed",
            'fetch_feed(url, headers={"Accept": FEED_ACCEPT})',
        ),
        "httpx_from_alias_client": (
            "from httpx import AsyncClient as Http",
            "Http()",
        ),
        "requests_session": ("import requests", "requests.Session()"),
        "requests_alias_get": (
            "import requests as web",
            'web.get(url, headers={"Accept": FEED_ACCEPT})',
        ),
        "requests_from_session": ("from requests import Session as S", "S()"),
        "aiohttp_session": ("import aiohttp", "aiohttp.ClientSession()"),
        "aiohttp_alias_request": ("import aiohttp as aio", "aio.request('GET', url)"),
        "urllib_request_urlopen": (
            "import urllib.request as web",
            "web.urlopen(url)",
        ),
        "urllib_from_urlopen": (
            "from urllib.request import urlopen as fetch_url",
            "fetch_url(url)",
        ),
        "urllib_open_urlopen": ("import urllib", "urllib.request.urlopen(url)"),
        "http_client_connection": (
            "import http.client",
            'http.client.HTTPSConnection("example.com")',
        ),
        "urllib3_pool": ("import urllib3", "urllib3.PoolManager()"),
    }
    for name, (imports, call) in cases.items():
        folder = mutate_example(tmp_path, name, imports=imports, call=call)
        findings = ext.check_folder(folder)
        assert [f.code for f in findings] == ["direct_http"], (
            name,
            [f.render() for f in findings],
        )
        assert findings[0].path == "recipe_demo/recipe_demo/__init__.py"
        assert "use ctx.http" in findings[0].fix, name


def test_direct_http_exception_only_references_and_ctx_http_stay_clean(
    tmp_path: Path,
) -> None:
    imported_error = mutate_example(
        tmp_path,
        "httpx_imported_error",
        imports="import httpx",
        body=(
            "    try:\n"
            '        response = await ctx.http.get(url, headers={"Accept": FEED_ACCEPT})\n'
            "    except httpx.HTTPError:\n"
            '        return TypedFailure("unreachable", "feed failed")'
        ),
    )
    assert ext.check_folder(imported_error) == []

    from_error = mutate_example(
        tmp_path,
        "httpx_from_error",
        imports="from httpx import HTTPError",
        body=(
            "    try:\n"
            '        response = await ctx.http.get(url, headers={"Accept": FEED_ACCEPT})\n'
            "    except HTTPError:\n"
            '        return TypedFailure("unreachable", "feed failed")'
        ),
    )
    assert ext.check_folder(from_error) == []

    reference_only = copy_example(tmp_path / "httpx_reference_only")
    init = reference_only / "recipe_demo" / "__init__.py"
    init.write_text(
        "import httpx\n_ = httpx.HTTPError\n" + init.read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    assert ext.check_folder(reference_only) == []
    clean = run_cli("check", str(reference_only))
    assert clean.code == 0, clean.stdout + clean.stderr
    assert "0 findings" in clean.stdout


def test_shipped_plugins_are_clean_and_substack_exception_use_is_not_io(tmp_path: Path) -> None:
    assert ext.check_folder(REPO / "plugins" / "substack") == []
    substack = (REPO / "plugins" / "substack" / "substack" / "__init__.py").read_text(
        encoding="utf-8"
    )
    assert "import httpx" in substack
    assert "except httpx.HTTPError" in substack
    for folder in sorted(path for path in (REPO / "plugins").iterdir() if path.is_dir()):
        assert ext.check_folder(folder) == [], folder.name

    copy = tmp_path / "substack"
    shutil.copytree(REPO / "plugins" / "substack", copy)
    init = copy / "substack" / "__init__.py"
    init.write_text(
        init.read_text(encoding="utf-8")
        + "\ndef _direct(url: str) -> object:\n    return httpx.get(url)\n",
        encoding="utf-8",
    )
    findings = ext.check_folder(copy)
    assert [(f.code, f.path) for f in findings] == [
        ("direct_http", "substack/substack/__init__.py")
    ]
    assert "use ctx.http" in findings[0].fix


def test_fetch_signature_must_be_callable_with_ctx_and_config(tmp_path: Path) -> None:
    original = "async def fetch(ctx, config: dict[str, object])"
    bad_signatures = {
        "no_args": "async def fetch()",
        "one_arg": "async def fetch(ctx)",
        "kw_only": "async def fetch(ctx, *, config)",
        "extra_required": "async def fetch(ctx, config, extra)",
    }
    for name, replacement in bad_signatures.items():
        folder = copy_example(tmp_path / name)
        path = folder / "recipe_demo" / "__init__.py"
        text = path.read_text(encoding="utf-8")
        assert original in text
        path.write_text(text.replace(original, replacement), encoding="utf-8")
        findings = ext.check_folder(folder)
        assert "bad_fetch_signature" in [f.code for f in findings], (
            name,
            [f.render() for f in findings],
        )
        chosen = next(f for f in findings if f.code == "bad_fetch_signature")
        assert chosen.fix.strip()
    folder = copy_example(tmp_path / "no_args_cli")
    path = folder / "recipe_demo" / "__init__.py"
    path.write_text(
        path.read_text(encoding="utf-8").replace(original, "async def fetch()"),
        encoding="utf-8",
    )
    result = run_cli("check", str(folder))
    assert result.code == 1, result.stdout + result.stderr
    assert "bad_fetch_signature" in result.stdout
    good = copy_example(tmp_path / "good_signature")
    assert ext.check_folder(good) == []


def test_sibling_modules_are_scanned_and_sdk_package_imports_are_accepted(
    tmp_path: Path,
) -> None:
    folder = copy_example(tmp_path)
    package = folder / "recipe_demo"
    (package / "helper.py").write_text("VALUE = 1\n", encoding="utf-8")
    init = package / "__init__.py"
    original = init.read_text(encoding="utf-8")
    init.write_text(
        "from app.plugins import feedparse, fullstory, recipe, sdk\n"
        "from .helper import VALUE\n" + original,
        encoding="utf-8",
    )
    assert ext.check_folder(folder) == []
    nested = package / "sub"
    nested.mkdir()
    leak = nested / "leak.py"
    leak.write_text(
        "from app.services.sources import follow\n"
        "import psycopg\n"
        "from app.plugins import story_pending\n"
        "from app.plugins.host import PluginHost\n"
        "from app import plugins\n",
        encoding="utf-8",
    )
    findings = ext.check_folder(folder)
    leak_path = "recipe_demo/recipe_demo/sub/leak.py"
    forbidden = [f for f in findings if f.code == "forbidden_import"]
    assert len(forbidden) == 5, [f.render() for f in findings]
    assert {f.path for f in forbidden} == {leak_path}
    messages = " ".join(f.message for f in forbidden)
    for module in (
        "app.services.sources",
        "psycopg",
        "app.plugins.story_pending",
        "app.plugins.host",
        "app.plugins",
    ):
        assert module in messages, messages
    result = run_cli("check", str(folder))
    assert result.code == 1, result.stdout + result.stderr
    assert "forbidden_import" in result.stdout


def test_docs_drift_matches_finding_codes_as_whole_backticked_entries(
    tmp_path: Path,
) -> None:
    markers = "\n".join(ext.DOC_MARKERS)
    codes = " ".join(f"`{code}`" for code in ext.FIXES)
    page = f"{markers}\n{codes}\n"
    doc = tmp_path / "extension-seams.md"
    doc.write_text(page, encoding="utf-8")
    assert ext.docs_drift(doc) == []
    doc.write_text(page.replace("`bad_id`", "`manifest_bad_id`"), encoding="utf-8")
    findings = ext.docs_drift(doc)
    assert [f.code for f in findings] == ["docs_drift"]
    assert "bad_id" in findings[0].message


def test_new_strips_display_name_whitespace_before_rendering(tmp_path: Path) -> None:
    parent = tmp_path / "plugins-dir"
    result = run_cli(
        "new", "source", "daily_digest", "--dir", str(parent), "--name", " Daily Digest "
    )
    assert result.code == 0, result.stdout + result.stderr
    folder = parent / "daily_digest"
    manifest = (folder / "plugin.toml").read_text(encoding="utf-8")
    assert 'name = "Daily Digest"' in manifest
    assert ext.check_folder(folder) == []


def test_new_refuses_unknown_kind_missing_destination_and_existing_target(tmp_path: Path) -> None:
    bad_kind = run_cli("new", "widget", "foo", "--dir", str(tmp_path))
    assert bad_kind.code == 1
    assert "bad_kind" in bad_kind.stdout and "fix:" in bad_kind.stdout
    missing = run_cli("new", "source", "foo")
    assert missing.code == 2
    assert "missing_destination" in missing.stdout and "NOT MEASURED" in missing.stdout
    first = run_cli("new", "source", "foo", "--dir", str(tmp_path))
    assert first.code == 0, first.stdout + first.stderr
    second = run_cli("new", "source", "foo", "--dir", str(tmp_path))
    assert second.code == 1
    assert "target_exists" in second.stdout and "fix:" in second.stdout
    assert (tmp_path / "foo" / "plugin.toml").is_file()


def test_new_allows_the_repository_plugins_folder_but_refuses_the_repo_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = tmp_path / "repo"
    (repo / "plugins").mkdir(parents=True)
    monkeypatch.setattr(ext, "ROOT", repo)
    target, created = ext.scaffold("source", "first_party", repo / "plugins", "First Party")
    assert target == repo / "plugins" / "first_party"
    assert sorted(created) == [
        "README.md",
        "config.schema.json",
        "first_party/__init__.py",
        "plugin.toml",
    ]
    with pytest.raises(ext.ExtError) as refused:
        ext.scaffold("source", "repo_root_plugin", repo)
    assert refused.value.code == "bad_destination"
    assert "plugins/" in ext.FIXES["bad_destination"]


def test_plugins_page_names_the_front_door_and_repo_plugins_route() -> None:
    page = (REPO / "docs" / "plugins.md").read_text(encoding="utf-8")
    assert "make ext" in page
    assert "extension-seams.md" in page


def test_check_refuses_a_missing_folder_as_not_measured(tmp_path: Path) -> None:
    missing = tmp_path / "absent"
    result = run_cli("check", str(missing))
    assert result.code == 2
    assert "NOT MEASURED" in result.stdout
    assert "not_measured" in result.stdout


def test_example_drift_and_docs_drift_are_named_with_fixes(tmp_path: Path) -> None:
    folder = copy_example(tmp_path)
    (folder / "README.md").write_text("# Drifted\n", encoding="utf-8")
    drift = ext.example_drift(REPO, folder)
    assert [f.code for f in drift] == ["example_drift"]
    assert "scripts/ext_recipe/source" in drift[0].fix
    doc = tmp_path / "extension-seams.md"
    doc.write_text("# Extension seams\n", encoding="utf-8")
    docs = ext.docs_drift(tmp_path / "nonexistent.md")
    assert [f.code for f in docs] == ["docs_drift"]
    assert "docs/extension-seams.md" in docs[0].fix


def test_every_finding_code_is_documented_in_the_owner_page() -> None:
    page = (REPO / "docs" / "extension-seams.md").read_text(encoding="utf-8")
    for code in ext.FIXES:
        assert f"`{code}`" in page, f"{code} is a finding code missing from docs/extension-seams.md"
