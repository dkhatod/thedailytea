"""A kill map's identity is the module's path, never the name of the file it lands in.

The defect this file exists for: the map was keyed by `module.stem`, and three modules called
`plan.py` in three packages wrote one `plan.json`, each overwriting the last. The number that
came out ("plan.py 83 %") could not be reproduced because it belonged to whichever module the
probe happened to finish last, so the file said nothing about the module it named.

Two things then have to hold, and both are tested here rather than trusted:

* **a document cannot collide** — two modules with one stem are two files, and the second write
  does not overwrite the first (that is the whole proof: the old key produced *one* file);
* **every reader agrees with the writer** — `kill_map.maps()` is the one owner of "which files
  are the maps here", and both readers (`value_signals.kill_maps_in`, the report page) call it,
  so a nested map cannot be invisible to one of them and visible to the other.
"""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import kill_map  # noqa: E402  # pyrefly: ignore[missing-import]
import mutation_probe as probe  # noqa: E402  # pyrefly: ignore[missing-import]
import value_signals  # noqa: E402  # pyrefly: ignore[missing-import]

EDITOR = "backend/app/curated/editor/edition_plan.py"
REPORT = "backend/app/curated/report/plan.py"


def _module(root: Path, name: str) -> Path:
    """A module on disk at `name`, so `resolve()` and `relative_to(root)` are the real thing."""
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("VALUE = 1\n", encoding="utf-8")
    return path


def _written(root: Path, target: Path, name: str) -> dict:
    """Run the probe's own writer for one module and hand back the document it left."""
    module = _module(root, name)
    path = kill_map.write(
        probe.Report(module=module),
        module,
        source="lake",
        root=root,
        head="deadbeef",
        file_sha256="0" * 64,
        target=target,
        out=io.StringIO(),
    )
    return json.loads(path.read_text(encoding="utf-8"))


def test_two_modules_with_one_stem_are_two_documents(tmp_path: Path) -> None:
    """`editor/edition_plan.py` and `report/plan.py` are two modules; one path is not enough."""
    maps = tmp_path / "kill-map"
    first = kill_map.path_for(maps, _module(tmp_path, EDITOR), root=tmp_path)
    second = kill_map.path_for(maps, _module(tmp_path, REPORT), root=tmp_path)
    assert first != second, "the old stem key turned both modules into `plan.json`"
    assert first == maps / "backend/app/curated/editor/edition_plan.json", first
    assert second == maps / "backend/app/curated/report/plan.json", second


def test_the_second_module_does_not_overwrite_the_first(tmp_path: Path) -> None:
    """The measured defect: write both, count the files. The old key leaves one."""
    maps = tmp_path / "kill-map"
    _written(tmp_path, maps, EDITOR)
    _written(tmp_path, maps, REPORT)
    written = sorted(path.relative_to(maps).as_posix() for path in maps.rglob("*.json"))
    assert written == [
        "backend/app/curated/editor/edition_plan.json",
        "backend/app/curated/report/plan.json",
    ]
    named = {json.loads((maps / one).read_text())["module"] for one in written}
    assert named == {EDITOR, REPORT}, "each document must name the module it measured"


def test_a_module_outside_the_root_is_still_distinct(tmp_path: Path) -> None:
    """`--keep-kills` takes whatever path it is given; the key may not raise or collide."""
    outside = _module(tmp_path / "elsewhere", "pkg/a/plan.py")
    sibling = _module(tmp_path / "elsewhere", "pkg/b/plan.py")
    maps = tmp_path / "kill-map"
    first = kill_map.path_for(maps, outside, root=tmp_path / "inside")
    second = kill_map.path_for(maps, sibling, root=tmp_path / "inside")
    assert first != second
    assert first.is_relative_to(maps.resolve()), "an outside module stays under the target"


def _map(module: str) -> dict:
    return {
        "tool": kill_map.TOOL,
        "module": module,
        "sha": "0" * 40,
        "at": "2026-12-14",
        "mutants": [],
    }


def _stored(cache: Path, name: str, module: str) -> Path:
    path = cache / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(_map(module)), encoding="utf-8")
    return path


def test_a_stem_keyed_map_is_read_once_and_named(tmp_path: Path) -> None:
    """Both keys exist for one module: read the path-keyed one, and say the other is legacy."""
    cache = tmp_path / "kill-map"
    legacy = _stored(cache, "plan.json", EDITOR)
    current = _stored(cache, "backend/app/curated/editor/edition_plan.json", EDITOR)
    assert kill_map.maps(cache) == [current], "two names for one module is one row, not two"
    assert kill_map.is_legacy(cache, legacy, _map(EDITOR)) is True
    assert kill_map.is_legacy(cache, current, _map(EDITOR)) is False


def test_a_stem_keyed_map_with_no_replacement_is_still_read(tmp_path: Path) -> None:
    """Dropping it would lose the only map a module has; the reader says which file it was."""
    cache = tmp_path / "kill-map"
    legacy = _stored(cache, "plan.json", EDITOR)
    assert kill_map.maps(cache) == [legacy]


def test_the_value_report_finds_a_map_under_the_module_path(tmp_path: Path) -> None:
    """The second caller, named: `make test-value` reads the same directory. A nested map that
    one reader cannot see is a module reported as "no kill map" while its map sits on disk."""
    cache = tmp_path / "kill-map"
    current = _stored(cache, "backend/app/curated/editor/edition_plan.json", EDITOR)
    assert value_signals.kill_maps_in(cache) == [current]


def test_the_value_report_counts_one_module_once_with_both_keys(tmp_path: Path) -> None:
    """The day after this change, the cache holds both; a module counted twice halves its share."""
    cache = tmp_path / "kill-map"
    _stored(cache, "plan.json", EDITOR)
    current = _stored(cache, "backend/app/curated/editor/edition_plan.json", EDITOR)
    assert value_signals.kill_maps_in(cache) == [current]
