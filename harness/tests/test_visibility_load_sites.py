"""The consumer that is not an import: a declared load site, printed as declared.

The plugin host finds a package with ``root.iterdir()`` and executes
``<folder>/<manifest.id>/__init__.py`` through
``importlib.util.spec_from_file_location``. No import statement and no path
constant names that file, so no AST walk can see the edge, and ``make impact``
printed *"nothing imports this; a change here cannot reach a consumer"* for all
nine plugin packages -- the sentence that makes a deletion look safe.

The graph's contract is **static imports only**, so the edge is not
synthesised: the site is *declared* in ``selector_closure.LOAD_SITES`` and
printed as declared, in a line a reader can check against the loader in one
look. These tests pin the four things that declaration has to hold:

* a file the row's glob covers is never called unimported;
* the row does not make ``fan_in`` lie -- imports stay imports;
* a stray directory matching the shape but with no manifest is not claimed;
* a row whose loader this tree does not have says so instead of claiming a
  consumer.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "harness" / "bin"))
sys.path.insert(0, str(HERE))

from impact_fixture import _commit, _impact_module, _repo, _write  # noqa: E402
from tdt_test_visibility import selector_closure  # noqa: E402

SENTENCE = "nothing imports this; a change here cannot reach a consumer"
HOST = "backend/app/plugins/host.py"
PLUGIN_INIT = "plugins/rss/rss/__init__.py"
#: Enough of the real loader to be the same shape: a directory scan plus a
#: path-bound module. The declaration names the line, so the fixture's loader
#: has to be a loader, not an empty file.
HOST_BODY = (
    "from __future__ import annotations\n"
    "\n"
    "import importlib.util\n"
    "from pathlib import Path\n"
    "\n"
    "\n"
    "def load(root: Path, plugin_id: str):\n"
    "    init = root / plugin_id / '__init__.py'\n"
    "    spec = importlib.util.spec_from_file_location(f'tdt_plugin.{plugin_id}', init)\n"
    "    module = importlib.util.module_from_spec(spec)\n"
    "    spec.loader.exec_module(module)\n"
    "    return module\n"
)


def _plugin(root: Path, folder: str = "rss", manifest: bool = True, base: str = "plugins") -> None:
    """A plugin package the loader would find: folder, manifest, and the module."""
    if manifest:
        _write(root, f"{base}/{folder}/plugin.toml", f'id = "{folder}"\n')
    _write(root, f"{base}/{folder}/{folder}/__init__.py", "async def fetch(ctx):\n    return []\n")


def _run(capsys: Any, root: Path, rel: str) -> str:
    module = _impact_module()
    assert module.main(["--root", str(root), rel]) == 0
    return capsys.readouterr().out


def test_a_plugin_package_is_a_declared_load_site_not_an_unimported_file(
    tmp_path: Path, capsys: Any
) -> None:
    """`fan-in 0: —` above the sentence is what makes a plugin look deletable."""
    root, _base = _repo(tmp_path)
    _write(root, HOST, HOST_BODY)
    _plugin(root)
    _commit(root, "plugin")

    printed = _run(capsys, root, PLUGIN_INIT)

    assert SENTENCE not in printed
    assert "declared load site" in printed
    assert HOST in printed
    assert "not by an import" in printed


def test_the_declared_row_does_not_make_fan_in_lie_about_imports(tmp_path: Path) -> None:
    """The graph stays *static imports only*: the declaration is a separate fact."""
    root, _base = _repo(tmp_path)
    _write(root, HOST, HOST_BODY)
    _plugin(root)
    _commit(root, "plugin")

    graph = selector_closure.ModuleGraph(root)

    assert graph.fan_in(PLUGIN_INIT) == []
    assert [site.loader for site, present in graph.declared_load_sites(PLUGIN_INIT) if present] == [
        HOST
    ]


def test_a_stray_directory_matching_the_shape_is_not_claimed(tmp_path: Path, capsys: Any) -> None:
    """The loader skips a folder with no ``plugin.toml``; the declaration must too."""
    root, _base = _repo(tmp_path)
    _write(root, HOST, HOST_BODY)
    _plugin(root, folder="stray", manifest=False)
    _commit(root, "stray")

    graph = selector_closure.ModuleGraph(root)
    assert graph.declared_load_sites("plugins/stray/stray/__init__.py") == []

    printed = _run(capsys, root, "plugins/stray/stray/__init__.py")
    assert "declared load site" not in printed
    assert "not by an import" not in printed
    assert SENTENCE in printed  # no loader opens it, so the sentence is true here


def test_a_row_claims_one_path_not_every_path_that_ends_like_it(tmp_path: Path) -> None:
    """``Path.match`` is right-anchored, so it claimed one file twice.

    ``plugins/*/*/__init__.py`` matched
    ``backend/tests/fixtures/plugins/secretdemo/secretdemo/__init__.py`` from
    the right as well, and the real tree printed two loaders for the one
    fixture package. Anchored at the repo root, each row claims its own.
    """
    root, _base = _repo(tmp_path)
    _write(root, HOST, HOST_BODY)
    _plugin(root)
    _plugin(root, folder="secretdemo", base="backend/tests/fixtures/plugins")
    _commit(root, "both roots")

    graph = selector_closure.ModuleGraph(root)

    assert len(graph.declared_load_sites(PLUGIN_INIT)) == 1
    assert (
        len(
            graph.declared_load_sites(
                "backend/tests/fixtures/plugins/secretdemo/secretdemo/__init__.py"
            )
        )
        == 1
    )


def test_a_row_whose_loader_is_gone_names_the_absence(tmp_path: Path, capsys: Any) -> None:
    """A declaration is a consumer only while the loader it names exists.

    A scratched copy, a moved file: the row still covers the plugin, and the
    one thing the tool must not do is keep claiming a consumer it cannot find.
    """
    root, _base = _repo(tmp_path)
    _write(root, HOST, HOST_BODY)
    _plugin(root)
    _commit(root, "plugin")

    assert "not by an import" in _run(capsys, root, PLUGIN_INIT)

    (root / HOST).unlink()

    printed = _run(capsys, root, PLUGIN_INIT)

    assert "not by an import" not in printed
    assert f"declared load site {HOST} is a file this tree does not have" in printed
