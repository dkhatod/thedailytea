"""The train absorbs the generated docs: a conflict on each resolves, a non-derived doc stops.

Synthetic repo: every path `rederive_docs.PATHS` owns conflicts when two lanes edit it, resolves
with `--ours` and the re-derive seam rewrites it; a conflict on a hand-written doc still stops
the train naming the lane and the file.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = Path(__file__).resolve().parents[2]
for _path in (str(SCRIPTS), str(REPO), str(Path(__file__).resolve().parent)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import land_train  # noqa: E402  # pyrefly: ignore[missing-import]
import rederive_docs  # noqa: E402  # pyrefly: ignore[missing-import]
import test_land_train as lt  # noqa: E402  # pyrefly: ignore[missing-import]

TRUNK = lt.TRUNK
DOCS = {
    "docs/concepts.md": "# Concepts\n\nfloor ledger\n",
    "scripts/concepts.json": "{}\n",
    "scripts/size_budgets.json": "{}\n",
    "scripts/tests/test_check_sizes_write_tree.py": "def test_x():\n    pass\n",
    "scripts/scripts_inventory.json": "{}\n",
    "docs/ARCHITECTURE.md": "# Architecture\n\nfloor architecture\n",
}


class DocRecorder(lt.Recorder):
    """The fixture seams with a rederive that writes the conflicted generated doc."""

    def __init__(self, rel: str) -> None:
        super().__init__()
        self.rel = rel

    def rederive(self, tree: Path) -> int:
        self.rederive_calls += 1
        path = tree / self.rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"derived by re-derive: {self.rel}\n", encoding="utf-8")
        return 0


def _doc_repo(tmp_path: Path) -> Path:
    """The synthetic floor with every generated doc plus a hand-written one."""
    root = lt._repo(tmp_path)
    for rel, text in DOCS.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    lt._git(root, "add", "-A")
    lt._git(root, "commit", "-qm", "floor docs")
    lt._git(root, "push", "-q", "origin", f"{TRUNK}:refs/heads/{TRUNK}")
    return root


@pytest.mark.parametrize("rel", sorted(rederive_docs.PATHS))
def test_a_conflict_on_each_generated_doc_resolves_and_rederives(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], rel: str
) -> None:
    root = _doc_repo(tmp_path)
    lt._lane(root, "lane/a", {rel: f"lane a {rel}\n"})
    lt._lane(root, "lane/b", {rel: f"lane b {rel}\n"})
    lt._verdict(root, "lane/a")
    lt._verdict(root, "lane/b")
    rec = DocRecorder(rel)
    assert lt._train(root, ["lane/a", "lane/b"], rec, tmp_path) == 0
    tree = rec.tree
    assert tree is not None
    assert (tree / rel).read_text(encoding="utf-8") == f"derived by re-derive: {rel}\n"
    assert rec.rederive_calls == 2, "once after the conflict resolution and once at the tip"
    assert "derived" in capsys.readouterr().out.lower()
    assert lt._remote(root) == lt._git(tree, "rev-parse", "HEAD").strip()


@pytest.mark.parametrize("rel", sorted(rederive_docs.PATHS))
def test_each_generated_doc_is_in_the_trains_derived_set(rel: str) -> None:
    assert rel in land_train.DERIVED
    assert rel not in land_train.TRAIN_OWNED


def test_a_conflict_on_a_non_derived_doc_still_stops_naming_lane_and_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _doc_repo(tmp_path)
    floor = lt._floor(root)
    base_doc = (root / "docs/ARCHITECTURE.md").read_text(encoding="utf-8")
    lt._lane(root, "lane/a", {"docs/ARCHITECTURE.md": base_doc + "lane a\n"})
    lt._lane(root, "lane/b", {"docs/ARCHITECTURE.md": base_doc + "lane b\n"})
    lt._verdict(root, "lane/a")
    lt._verdict(root, "lane/b")
    rec = DocRecorder("docs/ARCHITECTURE.md")
    assert lt._train(root, ["lane/a", "lane/b"], rec, tmp_path) == 1
    out = capsys.readouterr().out
    assert "docs/ARCHITECTURE.md" in out and "STOP" in out
    assert lt._remote(root) == floor
