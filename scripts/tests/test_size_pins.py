"""`size_pins.py`: the merged tree's size budgets and both `>= 50` name pins are mechanical.

Every claim on the same fixture tree (temp dir with the real size gate scripts and the real
`test_check_sizes_write_tree.py`): a shrink lowers the recorded row and leaves the sub-50 rows and
every other row alone; a raise refuses (exit 2 naming the file) and writes nothing; a new `>= 50`
file moves both pin hashes and removing it restores them; a synthetic train conflict on each of
the two budget paths resolves mechanically and the fixture's own pin test passes; a conflict on a
path kept out of DERIVED (`harness/harness.toml`, `evidence/projection/census.py`) still stops the
train.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = Path(__file__).resolve().parents[2]
for _path in (str(SCRIPTS), str(REPO), str(Path(__file__).resolve().parent)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import land_train  # noqa: E402  # pyrefly: ignore[missing-import]
import rederive  # noqa: E402  # pyrefly: ignore[missing-import]
import rederive_docs  # noqa: E402  # pyrefly: ignore[missing-import]
import size_pins  # noqa: E402  # pyrefly: ignore[missing-import]
import test_land_train as lt  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

BUDGETS = "scripts/size_budgets.json"
TEST_REL = "scripts/tests/test_check_sizes_write_tree.py"
SIZE_SCRIPTS = (
    "scripts/check_sizes.py",
    "scripts/check_sizes_write.py",
    "scripts/check_sizes_guard.py",
    "scripts/check_sizes_paths.py",
    "scripts/check_sizes_base.py",
    "scripts/size_pins.py",
)
HARNESS = (
    "harness/__init__.py",
    "harness/core/__init__.py",
    "harness/core/proc.py",
    "harness/core/ran.py",
)
PIN_ROWS = re.compile(r'^PINNED_ROWS_50 = "([0-9a-f]{64})"$', re.M)
PIN_WRITTEN = re.compile(r'^PINNED_WRITTEN_50 = "([0-9a-f]{64})"$', re.M)


def _lines(n: int, prefix: str) -> str:
    return "".join(f"{prefix}{index} = {index}\n" for index in range(n))


def _table(budgets: dict[str, int]) -> str:
    return json.dumps(budgets, indent=2, sort_keys=True) + "\n"


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _copy_gate(root: Path) -> None:
    """The real size gate scripts, the real pin test and the harness `proc` they import."""
    for rel in (*SIZE_SCRIPTS, *HARNESS, TEST_REL):
        _write(root / rel, (REPO / rel).read_text(encoding="utf-8"))


FILES = {
    "backend/tests/probe.py": _lines(100, "P"),
    "backend/tests/other.py": _lines(80, "O"),
    "backend/tests/free.py": _lines(60, "F"),  # unrecorded, >= 50: written only
    "backend/tests/tiny.py": _lines(20, "T"),  # stale sub-50 row, must survive untouched
}
BUDGETS_TABLE = {
    "backend/tests/probe.py": 100,
    "backend/tests/other.py": 80,
    "backend/tests/tiny.py": 38,
}


def _fixture(tmp_path: Path, *, normalize: bool = True) -> Path:
    """A tree whose gate scripts, budget table and pin test all read the same fixture files."""
    root = tmp_path / "root"
    _copy_gate(root)
    for rel, text in FILES.items():
        _write(root / rel, text)
    _write(root / BUDGETS, _table(BUDGETS_TABLE))
    _write(root / "scripts/size_debt_reasons.json", "{}\n")
    if normalize:
        assert size_pins.run(root, write=True) == 0
    return root


def _pins(root: Path) -> tuple[str, str]:
    text = (root / TEST_REL).read_text(encoding="utf-8")
    rows, written = PIN_ROWS.search(text), PIN_WRITTEN.search(text)
    assert rows is not None and written is not None, "the pin test lost a pin constant"
    return rows.group(1), written.group(1)


def _pin_test_passes(root: Path) -> None:
    """Run the fixture's own copy of the pin test, without bytecode caches across re-pins."""
    for cache in list(root.rglob("__pycache__")) + list(root.rglob(".pytest_cache")):
        shutil.rmtree(cache, ignore_errors=True)
    ran = proc.run(
        [sys.executable, "-B", "-m", "pytest", TEST_REL, "-q", "-p", "no:cacheprovider"],
        cwd=root,
        timeout=120,
    )
    assert ran.code == 0, f"{ran.stdout[-600:]}{ran.stderr[-600:]}"


def test_the_real_tree_is_green_and_a_write_is_byte_identical() -> None:
    before = {rel: (REPO / rel).read_bytes() for rel in (BUDGETS, TEST_REL)}
    assert size_pins.run(REPO, write=False) == 0
    assert size_pins.run(REPO, write=True) == 0
    assert {rel: (REPO / rel).read_bytes() for rel in (BUDGETS, TEST_REL)} == before


def test_the_two_budget_paths_are_in_the_trains_derived_set_and_kept_out_stays_out() -> None:
    assert {BUDGETS, TEST_REL} <= rederive_docs.PATHS
    assert rederive_docs.PATHS == rederive.DOC_PINS
    assert {BUDGETS, TEST_REL} <= land_train.DERIVED
    assert "harness/harness.toml" not in land_train.DERIVED
    assert "evidence/projection/census.py" not in land_train.DERIVED


def test_a_shrink_lowers_the_row_and_leaves_every_other_row_alone(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _fixture(tmp_path)
    _write(root / "backend/tests/probe.py", _lines(85, "P"))
    before = {rel: (root / rel).read_bytes() for rel in (BUDGETS, TEST_REL)}

    assert size_pins.run(root, write=False) == 1
    assert "backend/tests/probe.py" in capsys.readouterr().out
    assert {rel: (root / rel).read_bytes() for rel in (BUDGETS, TEST_REL)} == before

    assert size_pins.run(root, write=True) == 0
    table = json.loads((root / BUDGETS).read_text(encoding="utf-8"))
    assert table["backend/tests/probe.py"] == 85
    assert table["backend/tests/other.py"] == 80
    assert table["backend/tests/tiny.py"] == 38, "a sub-50 row is never dropped or rewritten"
    assert "backend/tests/free.py" not in table, "an unrecorded file is not invented a row"
    _pin_test_passes(root)

    settled = {rel: (root / rel).read_bytes() for rel in (BUDGETS, TEST_REL)}
    assert size_pins.run(root, write=False) == 0
    assert size_pins.run(root, write=True) == 0
    assert {rel: (root / rel).read_bytes() for rel in (BUDGETS, TEST_REL)} == settled


def test_a_raise_refuses_naming_the_file_and_writes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _fixture(tmp_path)
    _write(root / "backend/tests/probe.py", _lines(105, "P"))
    before = {rel: (root / rel).read_bytes() for rel in (BUDGETS, TEST_REL)}

    assert size_pins.run(root, write=False) == 2
    assert "backend/tests/probe.py" in capsys.readouterr().err
    assert size_pins.run(root, write=True) == 2
    err = capsys.readouterr().err
    assert "backend/tests/probe.py" in err
    assert "105" in err and "100" in err
    assert {rel: (root / rel).read_bytes() for rel in (BUDGETS, TEST_REL)} == before


def test_a_systemexit_in_the_verifying_pass_restores_both_files_and_exits_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`check_sizes.lines` raises SystemExit on an unreadable file: the rollback must catch it.

    Both files are written (a lowered row and a moved pin) before the verifying pass reads the
    tree, so an uncaught SystemExit leaves the tree half-written and the exit code is its own.
    """
    root = _fixture(tmp_path)
    _write(root / "backend/tests/probe.py", _lines(85, "P"))  # the write lowers this row
    _write(root / "backend/tests/fresh.py", _lines(60, "N"))  # a new >= 50 file moves the pin
    before = {rel: (root / rel).read_bytes() for rel in (BUDGETS, TEST_REL)}
    victim = root / "backend/tests/probe.py"
    victim.chmod(0)
    try:
        victim.read_text()
    except OSError:
        pass
    else:
        pytest.skip("this user can read a chmod 000 file, so the case cannot be built")
    finally:
        victim.chmod(0o644)
    real, seen = size_pins.check_sizes.tracked_files, []

    def blind_after_the_write(root: Path | None = None) -> list[tuple[str, int, int]]:
        seen.append(root)
        if len(seen) == 2:  # the verifying pass, not the one that planned the write
            victim.chmod(0)
        return real(root)

    monkeypatch.setattr(size_pins.check_sizes, "tracked_files", blind_after_the_write)
    try:
        assert size_pins.run(root, write=True) == 2
        assert "cannot read" in capsys.readouterr().err
    finally:
        victim.chmod(0o644)
    assert {rel: (root / rel).read_bytes() for rel in (BUDGETS, TEST_REL)} == before


def test_the_pin_hashes_move_with_a_new_ge_50_file_and_come_back(tmp_path: Path) -> None:
    root = _fixture(tmp_path)
    rows_before, written_before = _pins(root)

    new = "backend/tests/new_probe.py"
    _write(root / new, _lines(60, "N"))
    table = json.loads((root / BUDGETS).read_text(encoding="utf-8"))
    table[new] = 60
    _write(root / BUDGETS, _table(table))
    assert size_pins.run(root, write=True) == 0
    rows_new, written_new = _pins(root)
    assert rows_new != rows_before, "a recorded new >= 50 row moves PINNED_ROWS_50"
    assert written_new != written_before, "a new >= 50 file moves PINNED_WRITTEN_50"
    _pin_test_passes(root)

    (root / new).unlink()
    table.pop(new)
    _write(root / BUDGETS, _table(table))
    assert size_pins.run(root, write=True) == 0
    assert _pins(root) == (rows_before, written_before)
    _pin_test_passes(root)


def test_a_dead_row_is_dropped_and_a_shrink_below_the_line_is_dropped(tmp_path: Path) -> None:
    root = _fixture(tmp_path)
    table = json.loads((root / BUDGETS).read_text(encoding="utf-8"))
    table["backend/tests/gone.py"] = 70
    table["backend/tests/shrunk.py"] = 60
    _write(root / BUDGETS, _table(table))
    _write(root / "backend/tests/shrunk.py", _lines(20, "S"))
    assert size_pins.run(root, write=True) == 0
    written = json.loads((root / BUDGETS).read_text(encoding="utf-8"))
    assert "backend/tests/gone.py" not in written
    assert "backend/tests/shrunk.py" not in written
    assert written["backend/tests/tiny.py"] == 38
    _pin_test_passes(root)


# --- the train: conflicts on the two budget paths resolve; a kept-out path still stops ----------


class PinsRecorder(lt.Recorder):
    """The train seams with a re-derive that runs the real `size_pins` writer on the tree."""

    def rederive(self, tree: Path) -> int:
        self.rederive_calls += 1
        return size_pins.run(tree, write=True)


def _budget_repo(tmp_path: Path) -> Path:
    """`lt._repo` plus the real size gate, its pin test and the fixture files at the floor."""
    root = lt._repo(tmp_path)
    _copy_gate(root)
    for rel, text in FILES.items():
        _write(root / rel, text)
    _write(root / BUDGETS, _table(BUDGETS_TABLE))
    _write(root / "scripts/size_debt_reasons.json", "{}\n")
    _write(root / "harness/harness.toml", "[x]\nvalue = 1\n")
    _write(root / "evidence/projection/census.py", '"""census fixture."""\nVALUE = 1\n')
    lt._git(root, "add", "-A")
    lt._git(root, "commit", "-qm", "floor: size gate and budget files")
    lt._git(root, "push", "-q", "origin", f"{lt.TRUNK}:refs/heads/{lt.TRUNK}")
    assert size_pins.run(root, write=True) == 0
    lt._git(root, "add", "-A")
    lt._git(root, "commit", "-qm", "floor: pins")
    lt._git(root, "push", "-q", "origin", f"{lt.TRUNK}:refs/heads/{lt.TRUNK}")
    return root


def _new_row_lane(root: Path, name: str, rel_new: str) -> None:
    """A lane that adds a new >= 50 file and its budget row (the row insert conflicts)."""
    lt._git(root, "checkout", "-q", "-b", name)
    _write(root / rel_new, _lines(60, rel_new.rsplit("/", 1)[-1][:1].upper()))
    table = json.loads((root / BUDGETS).read_text(encoding="utf-8"))
    table[rel_new] = 60
    _write(root / BUDGETS, _table(table))
    lt._git(root, "add", "-A")
    lt._git(root, "commit", "-qm", f"{name}: new budgeted file")
    lt._git(root, "checkout", "-q", lt.TRUNK)


def test_a_conflict_on_size_budgets_resolves_and_the_pin_test_is_green(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _budget_repo(tmp_path)
    _new_row_lane(root, "lane/a", "backend/tests/zz_probe_a.py")
    _new_row_lane(root, "lane/b", "backend/tests/zz_probe_b.py")
    lt._verdict(root, "lane/a")
    lt._verdict(root, "lane/b")
    rec = PinsRecorder()
    assert lt._train(root, ["lane/a", "lane/b"], rec, tmp_path) == 0, capsys.readouterr().out
    out = capsys.readouterr().out
    assert "resolving mechanically" in out and "STOP" not in out
    tree = rec.tree
    assert tree is not None
    _pin_test_passes(tree)


def test_a_conflict_on_the_pin_test_resolves_and_the_pin_test_is_green(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _budget_repo(tmp_path)
    base = (root / TEST_REL).read_text(encoding="utf-8")
    for lane, value in (
        ("lane/a", "a" * 64),
        ("lane/b", "b" * 64),
    ):
        lt._git(root, "checkout", "-q", "-b", lane)
        _write(root / TEST_REL, PIN_WRITTEN.sub(f'PINNED_WRITTEN_50 = "{value}"', base))
        lt._git(root, "add", "-A")
        lt._git(root, "commit", "-qm", f"{lane}: move the pin")
        lt._git(root, "checkout", "-q", lt.TRUNK)
    lt._verdict(root, "lane/a")
    lt._verdict(root, "lane/b")
    rec = PinsRecorder()
    assert lt._train(root, ["lane/a", "lane/b"], rec, tmp_path) == 0, capsys.readouterr().out
    out = capsys.readouterr().out
    assert "resolving mechanically" in out and "STOP" not in out
    tree = rec.tree
    assert tree is not None
    _pin_test_passes(tree)


@pytest.mark.parametrize("rel", ["harness/harness.toml", "evidence/projection/census.py"])
def test_a_conflict_on_a_kept_out_path_still_stops_the_train(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], rel: str
) -> None:
    root = _budget_repo(tmp_path)
    floor = lt._floor(root)
    base = (root / rel).read_text(encoding="utf-8")
    lt._lane(root, "lane/a", {rel: base + "a = 1\n"})
    lt._lane(root, "lane/b", {rel: base + "b = 2\n"})
    lt._verdict(root, "lane/a")
    lt._verdict(root, "lane/b")
    rec = PinsRecorder()
    assert lt._train(root, ["lane/a", "lane/b"], rec, tmp_path) == 1
    out = capsys.readouterr().out
    assert "lane/b" in out and rel in out
    assert rec.suite_calls == 0
    assert lt._remote(root) == floor, "nothing is pushed on a stop"


def test_a_budget_conflict_beside_a_kept_out_conflict_still_stops_the_train(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _budget_repo(tmp_path)
    floor = lt._floor(root)
    toml = (root / "harness/harness.toml").read_text(encoding="utf-8")
    for lane, value in (("lane/a", "a"), ("lane/b", "b")):
        lt._git(root, "checkout", "-q", "-b", lane)
        _write(root / "harness/harness.toml", toml + f"{value} = 1\n")
        table = json.loads((root / BUDGETS).read_text(encoding="utf-8"))
        table["backend/tests/zz_probe.py"] = 60 + (0 if value == "a" else 1)
        _write(root / BUDGETS, _table(table))
        lt._git(root, "add", "-A")
        lt._git(root, "commit", "-qm", f"{lane}: budget plus kept-out change")
        lt._git(root, "checkout", "-q", lt.TRUNK)
    lt._verdict(root, "lane/a")
    lt._verdict(root, "lane/b")
    rec = PinsRecorder()
    assert lt._train(root, ["lane/a", "lane/b"], rec, tmp_path) == 1
    out = capsys.readouterr().out
    assert "lane/b" in out and "harness/harness.toml" in out
    assert rec.suite_calls == 0
    assert lt._remote(root) == floor
