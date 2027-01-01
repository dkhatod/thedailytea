"""The train absorbs manifest tree classes and pinned line conflicts; hand paths and unknown stop.

Synthetic repo: tree-class conflicts resolve mechanically and the re-derive seam rewrites them; a
line-class conflict whose block is only pinned lines resolves while merged hand content stays; a
hand-owned path (scripts/view.py) or hand line conflict stops naming lane, path and owner.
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

import derive_manifest  # noqa: E402  # pyrefly: ignore[missing-import]
import rederive_docs  # noqa: E402  # pyrefly: ignore[missing-import]
import test_land_train as lt  # noqa: E402  # pyrefly: ignore[missing-import]

TRUNK = lt.TRUNK
TREE_PATHS = sorted(
    path
    for path in rederive_docs.PATHS
    if derive_manifest.ownership_class(path) == derive_manifest.TREE
)
LINE_FILE = "scripts/tests/test_check_sizes_write_tree.py"
LINE_BASE = (
    "def test_floor():\n"
    "    assert True\n\n"
    'PINNED_ROWS_50 = "' + "a" * 64 + '"\n'
    'PINNED_WRITTEN_50 = "' + "b" * 64 + '"\n'
)
SCHEMA_FILE = "docs/schema.md"
SCHEMA_BASE = (
    "# Schema\n\n"
    "<!-- GENERATED-DDL: begin (scripts/gen_schema_doc.py) -->\n\n"
    "CREATE TABLE old_table (id UUID);\n\n"
    "<!-- GENERATED-DDL: end -->\n\n"
    "Hand prose stays source-owned.\n"
)
DOCS = {
    SCHEMA_FILE: SCHEMA_BASE,
    "frontend/src/lib/settingsV5/generated/styleRows.ts": "// floor rows\n",
    "frontend/src/lib/curated/curated-fonts.css": "/* floor faces */\n",
    "frontend/static/fonts/curated/shipped-assets-pins.json": "{}\n",
    "docs/concepts.md": "# Concepts\n\nfloor ledger\n",
    "scripts/concepts.json": "{}\n",
    "scripts/size_budgets.json": "{}\n",
    LINE_FILE: LINE_BASE,
    "scripts/scripts_inventory.json": "{}\n",
    "docs/ARCHITECTURE.md": "# Architecture\n\nfloor architecture\n",
    "scripts/view.py": '"""hand source view.\n"""\n\nVALUE = 1\n',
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


@pytest.mark.parametrize("rel", TREE_PATHS)
def test_a_conflict_on_each_tree_path_resolves_and_rederives(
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


@pytest.mark.parametrize("rel", TREE_PATHS)
def test_each_tree_path_is_in_the_manifest_derived_set(rel: str) -> None:
    assert rel in derive_manifest.DERIVED_PATHS
    assert rel not in lt.land_train.TRAIN_OWNED


def test_line_class_pinned_conflict_resolves_and_keeps_merged_hand_content(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _doc_repo(tmp_path)
    lane_a = LINE_BASE.replace("a" * 64, "c" * 64) + "\n\ndef test_lane_a():\n    assert 1\n"
    lane_b = LINE_BASE.replace("a" * 64, "d" * 64)
    lt._lane(root, "lane/a", {LINE_FILE: lane_a})
    lt._lane(root, "lane/b", {LINE_FILE: lane_b})
    lt._verdict(root, "lane/a")
    lt._verdict(root, "lane/b")
    rec = DocRecorder(LINE_FILE)
    assert lt._train(root, ["lane/a", "lane/b"], rec, tmp_path) == 0
    tree = rec.tree
    assert tree is not None
    assert rec.rederive_calls == 2
    assert "lane" in capsys.readouterr().out.lower()


def test_line_class_hand_conflict_stops_naming_lane_and_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _doc_repo(tmp_path)
    floor = lt._floor(root)
    lane_a = LINE_BASE.replace("    assert True\n", "    assert lane_a\n")
    lane_b = LINE_BASE.replace("    assert True\n", "    assert lane_b\n")
    lt._lane(root, "lane/a", {LINE_FILE: lane_a})
    lt._lane(root, "lane/b", {LINE_FILE: lane_b})
    lt._verdict(root, "lane/a")
    lt._verdict(root, "lane/b")
    rec = DocRecorder(LINE_FILE)
    assert lt._train(root, ["lane/a", "lane/b"], rec, tmp_path) == 1
    out = capsys.readouterr().out
    assert LINE_FILE in out and "line hand content" in out and "STOP" in out
    assert lt._remote(root) == floor


def test_hand_owned_view_conflict_never_resolves_to_ours(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _doc_repo(tmp_path)
    floor = lt._floor(root)
    base_view = DOCS["scripts/view.py"]
    lt._lane(root, "lane/a", {"scripts/view.py": base_view.replace("VALUE = 1", "VALUE = 2")})
    lt._lane(root, "lane/b", {"scripts/view.py": base_view.replace("VALUE = 1", "VALUE = 3")})
    lt._verdict(root, "lane/a")
    lt._verdict(root, "lane/b")
    rec = DocRecorder("scripts/view.py")
    assert lt._train(root, ["lane/a", "lane/b"], rec, tmp_path) == 1
    out = capsys.readouterr().out
    assert "scripts/view.py" in out and "hand-owned" in out and "source/scripts" in out
    assert lt._remote(root) == floor
    tree = rec.tree
    assert tree is None


def test_generated_section_conflict_stops_and_never_takes_ours(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _doc_repo(tmp_path)
    floor = lt._floor(root)
    lane_a = SCHEMA_BASE.replace("CREATE TABLE old_table", "CREATE TABLE lane_a")
    lane_b = SCHEMA_BASE.replace("CREATE TABLE old_table", "CREATE TABLE lane_b")
    lt._lane(root, "lane/a", {SCHEMA_FILE: lane_a})
    lt._lane(root, "lane/b", {SCHEMA_FILE: lane_b})
    lt._verdict(root, "lane/a")
    lt._verdict(root, "lane/b")
    rec = DocRecorder(SCHEMA_FILE)
    assert lt._train(root, ["lane/a", "lane/b"], rec, tmp_path) == 1
    out = capsys.readouterr().out
    assert SCHEMA_FILE in out and "section" in out and "STOP" in out
    assert lt._remote(root) == floor
    assert rec.tree is None


def test_schema_doc_rederive_output_is_committed_at_the_train_tip(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _doc_repo(tmp_path)
    lt._lane(root, "lane/a", {"a_new.py": "X = 1\n"})
    lt._verdict(root, "lane/a")

    class SchemaRecorder(lt.Recorder):
        def rederive(self, tree: Path) -> int:
            self.rederive_calls += 1
            (tree / SCHEMA_FILE).write_text(
                SCHEMA_BASE.replace("old_table", f"derived_{self.rederive_calls}"),
                encoding="utf-8",
            )
            return 0

    rec = SchemaRecorder()
    assert lt._train(root, ["lane/a"], rec, tmp_path) == 0
    tree = rec.tree
    assert tree is not None
    assert "derived_1" in lt._git(tree, "show", f"HEAD:{SCHEMA_FILE}")
    assert lt._remote(root) == lt._git(tree, "rev-parse", "HEAD").strip()


def test_schema_doc_rederive_not_measured_returns_2_and_pushes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _doc_repo(tmp_path)
    floor = lt._floor(root)
    lt._lane(root, "lane/a", {"a_new.py": "X = 1\n"})
    lt._verdict(root, "lane/a")
    rec = lt.Recorder()
    rec.rederive = lambda tree: 2
    assert lt._train(root, ["lane/a"], rec, tmp_path) == 2
    assert lt._remote(root) == floor
    assert "rederive" in capsys.readouterr().out.lower()


def test_unlisted_generated_style_path_stops_without_silent_ours(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _doc_repo(tmp_path)
    floor = lt._floor(root)
    unlisted = "frontend/src/lib/settingsV5/generated/newRows.ts"
    lt._lane(root, "lane/a", {unlisted: "// lane a\n"})
    lt._lane(root, "lane/b", {unlisted: "// lane b\n"})
    lt._verdict(root, "lane/a")
    lt._verdict(root, "lane/b")
    rec = DocRecorder(unlisted)
    assert lt._train(root, ["lane/a", "lane/b"], rec, tmp_path) == 1
    out = capsys.readouterr().out
    assert unlisted in out and "NOT derived" in out and "STOP" in out
    assert lt._remote(root) == floor
    assert rec.tree is None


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
