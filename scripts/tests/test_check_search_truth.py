"""The search-truth page must be able to go red, or it is the silence it was built to remove.

A checker that only ever prints "ok" would be the same disease with a progress bar, so every case
here builds a real git repository that breaks exactly one half and asserts that the page names it:
present and absent phrases, a product doc hidden by ignore rules, and per-developer local material
walked because a whitelist re-included it.

Real trees, not mocks: the tool's whole input is *what `rg` walks*, and a mocked walk would test
the mock. `git init` is enough — ripgrep applies `.gitignore` only inside a repository.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]

PHRASE = "single cost rule"
KNOWN = "backend/app/curated/contracts/minutes.py"


def load() -> Any:
    """`scripts/check_search_truth.py` is a script, not a package module: load it by path."""
    spec = importlib.util.spec_from_file_location(
        "check_search_truth_under_test", ROOT / "scripts" / "check_search_truth.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def tree(tmp_path: Path, files: dict[str, str]) -> Path:
    """A git repository holding exactly `files`, so `rg` applies the ignore rules written there."""
    proc.run(["git", "init", "-q", str(tmp_path)])  # the repo's one proc primitive
    for name, body in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
    return tmp_path


def rows(module: Any, root: Path) -> dict[str, Any]:
    _code, found, _counts = module.check(root)
    return {row.name: row for row in found}


def verdict(module: Any, root: Path) -> int:
    return module.check(root)[0]


def base() -> dict[str, str]:
    """The smallest tree the page calls whole: one witness, one source root, one product doc."""
    return {
        KNOWN: f'"""The cost rule, and its words."""\n# the {PHRASE}: the editor and flow agree\n',
        "backend/other.py": "x = 1\n",
        "harness/README.md": "# product harness\n",
        ".gitignore": "harness-local/\n",
        ".ignore": "/harness-local/\n",
    }


def test_a_whole_tree_is_green(tmp_path: Path) -> None:
    module = load()
    root = tree(tmp_path, base())
    assert verdict(module, root) == module.EXIT_OK, rows(module, root)


def test_a_present_phrase_the_search_cannot_see_is_red_and_names_the_file(tmp_path: Path) -> None:
    """The incident's first half: the phrase is in the tree, the answer is empty, and it says so."""
    module = load()
    root = tree(tmp_path, base())
    (root / KNOWN).write_text('"""The cost rule."""\n# the single cost RULE, capitalised\n')
    assert verdict(module, root) == module.EXIT_BLIND
    row = rows(module, root)["present"]
    assert not row.ok and KNOWN in row.detail


def test_a_stale_absent_probe_is_red_rather_than_silently_green(tmp_path: Path) -> None:
    """A probe that the tree has grown into stops testing absence; green would be a lie."""
    module = load()
    files = base()
    files["backend/planted.py"] = f"x = '{module.ABSENT_PHRASE}'\n"
    root = tree(tmp_path, files)
    assert verdict(module, root) == module.EXIT_BLIND
    row = rows(module, root)["absent"]
    assert not row.ok and "stale" in row.detail


def test_a_missing_tool_is_not_an_absent_phrase(tmp_path: Path, monkeypatch: Any) -> None:
    """No `rg` on the host is "not measured", never "the phrase is absent"."""
    module = load()
    root = tree(tmp_path, base())
    monkeypatch.setattr(module, "search", lambda *_a, **_k: (127, [], "no such tool: rg"))
    code, found, _counts = module.check(root)
    assert code == module.EXIT_UNMEASURED
    assert {row.name for row in found if row.refused} == {"present", "absent"}
    assert not any(row.ok for row in found if row.refused)


def test_a_product_doc_hidden_by_ignore_is_red(tmp_path: Path) -> None:
    """An ignore rule that hides the product documentation is a blind spot, not a clean search."""
    module = load()
    files = base()
    files[".ignore"] = "harness/README.md\n"
    root = tree(tmp_path, files)
    row = rows(module, root)["product-doc"]
    assert not row.ok and "cannot see" in row.detail


def test_walking_per_developer_local_material_is_red(tmp_path: Path) -> None:
    """A whitelist that re-includes local data walks material the default search must hide."""
    module = load()
    files = base()
    files[".ignore"] = "!/harness-local/\n!/harness-local/cache/\n!/harness-local/cache/**\n"
    files["harness-local/cache/pictures/page.html"] = "<p>local</p>\n"
    root = tree(tmp_path, files)
    row = rows(module, root)["local"]
    assert not row.ok and "harness-local/cache 1" in row.detail


def test_the_scope_block_names_what_a_search_does_not_look_at(tmp_path: Path) -> None:
    """A search that hides paths without printing them is the whole disease."""
    module = load()
    root = tree(tmp_path, base())
    counts, paths = module.census(root)
    block = "\n".join(module.scope_block(root, counts))
    assert "walked" in block and "harness-local" in block
    assert "--no-ignore" in block and "git grep" in block
    assert PHRASE not in block
    assert paths and counts["backend"] >= 1
