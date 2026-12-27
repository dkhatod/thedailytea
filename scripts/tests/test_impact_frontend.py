"""The frontend half of the impact selection: colocated e2e, vitest's relation, and its fallback.

`scripts/impact.py` reads the python import closure only, so a Svelte/TS change used to select
nothing at all: the gate printed "no python changed" and ran no frontend test. These tests drive
`scripts/impact_frontend.select` in a real `git init` checkout, with vitest's relation injected
so the selection is proven without node_modules; the real `vitest list --changed` call is
measured in the lane, not here.

The three paths, and the one rule that never silently empties:

* a route change selects the `*.e2e.ts` files colocated in its route directory, plus whatever
  vitest names;
* a shared lib module reached by vitest tests selects those tests; one no test reaches is a
  fallback (`make tests-fe`: vitest suite + `@smoke` playwright), never an empty pass;
* an asset/docs change selects no frontend source at all (the static stage is the whole answer).
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from scripts import impact_frontend  # noqa: E402


def _git(root: Path, *args: str) -> str:
    done = proc.run(("git", *args), cwd=root)
    assert done.code == 0, done.stderr
    return done.stdout


def _write(root: Path, rel: str, text: str) -> None:
    target = root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def _committed(tmp_path: Path, **files: str) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "impact@test.invalid")
    _git(root, "config", "user.name", "Impact Test")
    _write(root, "Makefile", "selftest:\n\t@echo ok\n")
    for rel, text in files.items():
        _write(root, rel.replace("__", "/"), text)
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base")
    return root


def _none(_root: Path, _base: str) -> tuple[tuple[str, ...], str]:
    return (), ""


def _vitest(*tests: str):
    def answer(_root: Path, _base: str) -> tuple[tuple[str, ...], str]:
        return tests, ""

    return answer


HOME = {
    "frontend__src__routes__home__+page.svelte": "<h1>home</h1>\n",
    "frontend__src__routes__home__covers.e2e.ts": "test('covers', () => {});\n",
    "frontend__src__routes__home__weather.e2e.ts": "test('weather', () => {});\n",
    "frontend__src__routes__home__home.test.ts": "test('home', () => {});\n",
    "frontend__src__lib__weather__WeatherPanel.svelte": "<div>panel</div>\n",
    "frontend__src__lib__weather__format.ts": "export const f = 1;\n",
    "frontend__tests__reader.e2e.ts": "test('reader', () => {});\n",
}


def test_a_route_change_selects_its_colocated_e2e_files_and_vitest(tmp_path: Path) -> None:
    root = _committed(tmp_path, **HOME)
    _write(root, "frontend/src/routes/home/+page.svelte", "<h1>home 2</h1>\n")
    found = impact_frontend.select(
        root,
        "HEAD",
        vitest=_vitest("frontend/src/routes/home/home.test.ts"),
    )
    assert found.changed == ("frontend/src/routes/home/+page.svelte",)
    assert found.runner == "frontend"
    assert found.fallback == "", found.fallback
    assert found.tests == (
        "frontend/src/routes/home/covers.e2e.ts",
        "frontend/src/routes/home/home.test.ts",
        "frontend/src/routes/home/weather.e2e.ts",
    ), found.tests
    assert found.command() == 'make tests-fe FILES="' + " ".join(found.tests) + '"'
    assert "colocated e2e" in found.rule and "vitest" in found.rule, found.rule


def test_a_shared_lib_change_with_a_vitest_test_selects_that_test(tmp_path: Path) -> None:
    root = _committed(tmp_path, **HOME)
    _write(root, "frontend/src/lib/weather/format.ts", "export const f = 2;\n")
    found = impact_frontend.select(
        root, "HEAD", vitest=_vitest("frontend/src/lib/weather/format.test.ts")
    )
    assert found.fallback == "", found.fallback
    assert found.tests == ("frontend/src/lib/weather/format.test.ts",)
    assert "vitest" in found.rule


def test_a_shared_lib_change_no_test_reaches_falls_back_not_empty(tmp_path: Path) -> None:
    root = _committed(tmp_path, **HOME)
    _write(
        root,
        "frontend/src/lib/weather/WeatherPanel.svelte",
        "<div>panel 2</div>\n",
    )
    found = impact_frontend.select(root, "HEAD", vitest=_none)
    assert found.tests == ()
    assert found.fallback, "an unattributable frontend change must name its fallback"
    assert "WeatherPanel.svelte" in found.fallback


def test_generated_api_client_change_selects_declared_tests_not_whole_suite(
    monkeypatch,
) -> None:
    rel = "frontend/src/lib/api/generated/client.ts"
    universe = impact_frontend._universe(REPO)
    manifest = impact_frontend.obligations.load(REPO)
    monkeypatch.setattr(impact_frontend, "_changed", lambda root, base: [rel])
    monkeypatch.setattr(impact_frontend, "_deletions", lambda root, base: [])
    monkeypatch.setattr(impact_frontend, "_universe", lambda root: universe)
    monkeypatch.setattr(impact_frontend.obligations, "load", lambda root: manifest)
    monkeypatch.setattr(impact_frontend.obligations, "changed_paths", lambda root, base: (rel,))
    found = impact_frontend.select(REPO, "HEAD", vitest=_none)
    assert found.fallback == "", found.fallback
    assert found.changed == (rel,)
    assert found.tests == (
        "frontend/src/lib/curated/wire-schema.render.test.ts",
        "frontend/src/lib/layout/adapt.test.ts",
        "frontend/src/lib/layout/credits.test.ts",
        "frontend/src/lib/layout/indexRows.test.ts",
        "frontend/src/lib/server/editions.test.ts",
        "frontend/src/routes/extensions/page.server.test.ts",
        "frontend/src/routes/extensions/render.test.ts",
        "frontend/src/routes/papers/[slug]/editions/[number]/print/page.server.test.ts",
    )
    assert len(found.tests) < found.universe
    assert "obligations" in found.rule


def test_vitest_unavailable_is_a_fallback_not_an_empty_pass(tmp_path: Path) -> None:
    root = _committed(tmp_path, **HOME)
    _write(root, "frontend/src/routes/home/+page.svelte", "<h1>home 2</h1>\n")

    def broken(_root: Path, _base: str) -> tuple[tuple[str, ...], str]:
        return (), "vitest is not installed in frontend/node_modules"

    found = impact_frontend.select(root, "HEAD", vitest=broken)
    assert found.fallback, "a failed vitest relation must hand the suite back"
    assert "vitest" in found.fallback


def test_a_changed_e2e_file_outside_routes_runs_itself(tmp_path: Path) -> None:
    root = _committed(tmp_path, **HOME)
    _write(root, "frontend/tests/reader.e2e.ts", "test('reader 2', () => {});\n")
    found = impact_frontend.select(root, "HEAD", vitest=_none)
    assert found.fallback == "", found.fallback
    assert found.tests == ("frontend/tests/reader.e2e.ts",)


def test_a_docs_or_css_change_selects_no_frontend_source(tmp_path: Path) -> None:
    root = _committed(tmp_path, **HOME)
    _write(root, "frontend/src/routes/home/DeliveryScene.css", "body {}\n")
    _write(root, "docs/note.md", "a sentence\n")
    found = impact_frontend.select(root, "HEAD", vitest=_none)
    assert found.changed == ()
    assert found.tests == ()
    assert found.fallback == "", "an asset change is skipped, not an unattributable source change"


_SOURCE_SUFFIXES = (".ts", ".js", ".mjs", ".svelte")
_CONFIG_NAMES = {
    "package.json",
    "vite.config.ts",
    "svelte.config.js",
    "tsconfig.json",
}


def _tracked(*paths: str) -> list[str]:
    done = proc.run(("git", "ls-files", "--", *paths), cwd=REPO)
    assert done.code == 0, done.stderr
    return [line for line in done.stdout.splitlines() if line.strip()]


def _real_inputs() -> list[str]:
    """Every tracked frontend source file and every config directly under `frontend/`."""
    sources = [
        path
        for path in _tracked("frontend/src", "frontend/tests")
        if path.endswith(_SOURCE_SUFFIXES)
    ]
    configs = []
    for path in _tracked("frontend"):
        if path.count("/") != 1:
            continue
        name = Path(path).name
        if (
            name in _CONFIG_NAMES
            or name.startswith("tsconfig.")
            or (name.startswith(("playwright", "vite")) and name.endswith(".config.ts"))
        ):
            configs.append(path)
    return sorted(set(sources) | set(configs))


def test_every_tracked_frontend_input_selects_tests_or_a_named_fallback(
    monkeypatch,
) -> None:
    """The invariant over the real tree: no tracked frontend source or config selects nothing.

    Walks every tracked `frontend/src` and `frontend/tests` source file plus every config directly
    under `frontend/`, feeds each to `select` as the one changed file with vitest's relation
    injected empty (the worst case: only colocated e2e, self-selection or the fallback can answer),
    and requires tests or a named fallback naming the file. CSS, static assets and docs are
    excluded by suffix, so a new input the ladder forgets, or a dropped guard, fails here instead
    of letting a merge run zero frontend tests.
    """
    files = _real_inputs()
    assert len(files) > 500, f"the sweep found only {len(files)} tracked frontend inputs"
    assert "frontend/src/lib/weather/WeatherPanel.svelte" in files
    assert "frontend/package.json" in files
    current = {"rel": ""}
    universe = impact_frontend._universe(REPO)
    manifest = impact_frontend.obligations.load(REPO)
    monkeypatch.setattr(impact_frontend, "_changed", lambda root, base: [current["rel"]])
    monkeypatch.setattr(impact_frontend, "_deletions", lambda root, base: [])
    monkeypatch.setattr(impact_frontend, "_universe", lambda root: universe)
    monkeypatch.setattr(impact_frontend.obligations, "load", lambda root: manifest)
    monkeypatch.setattr(
        impact_frontend.obligations,
        "changed_paths",
        lambda root, base: (current["rel"],),
    )
    empty: list[str] = []
    unnamed: list[str] = []
    both: list[str] = []
    for rel in files:
        assert impact_frontend._is_input(rel), f"{rel} is a frontend input but not classified"
        current["rel"] = rel
        found = impact_frontend.select(REPO, "HEAD", vitest=_none)
        if found.tests and found.fallback:
            both.append(rel)
        elif not found.tests and not found.fallback:
            empty.append(rel)
        elif found.fallback and rel not in found.fallback:
            unnamed.append(rel)
    assert not empty, f"{len(empty)} frontend inputs select nothing: {empty[:5]}"
    assert not unnamed, f"{len(unnamed)} fallbacks do not name the file: {unnamed[:5]}"
    assert not both, f"{len(both)} inputs select tests and a fallback: {both[:5]}"
