"""Direct HTTP call checks for the source-plugin extension front door."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "backend"))
sys.path.insert(0, str(REPO / "scripts"))

import ext  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

SCRIPT = REPO / "scripts" / "ext.py"
EXAMPLE = REPO / "backend" / "tests" / "fixtures" / "plugins" / "recipe_demo"


def run_cli(*args: str, cwd: Path = REPO) -> Any:
    return proc.run([sys.executable, str(SCRIPT), *args], cwd=cwd, timeout=30)


def copy_example(dest: Path) -> Path:
    target = dest / EXAMPLE.name
    shutil.copytree(EXAMPLE, target)
    return target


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
            "from thedailytea_sdk.feedparse", f"{imports}\nfrom thedailytea_sdk.feedparse", 1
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
