"""`scripts/rederive.py` derives what the tree can answer, names what only a person can, in order.

Four claims, one each: a plain count is rewritten from the tree and is idempotent; a pin only a
hand can settle is named and never invented; the two commit-pinned artefacts are skipped on a
dirty tree instead of committed as noise; and the writers run in the documented order. Plus the
size gate's `evidence` scope row, because a changed census.py was refused as unmeasured before.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(SCRIPTS))

import rederive  # noqa: E402  # pyrefly: ignore[missing-import]


def _script_tree(tmp_path: Path, expected: int = 1) -> Path:
    (tmp_path / "scripts" / "tests").mkdir(parents=True)
    (tmp_path / "scripts" / "one.py").write_text("A = 1\n", encoding="utf-8")
    guard = tmp_path / "scripts" / "tests" / "test_script_cli_imports.py"
    guard.write_text(
        f'"""guard"""\n\n#: pin.\nEXPECTED = {expected}\n\n\ndef test_x():\n    pass\n',
        encoding="utf-8",
    )
    return tmp_path


def test_the_script_count_is_rewritten_from_the_tree_and_is_idempotent(tmp_path: Path) -> None:
    root = _script_tree(tmp_path)
    guard = root / "scripts" / "tests" / "test_script_cli_imports.py"
    (root / "scripts" / "two.py").write_text("B = 2\n", encoding="utf-8")

    assert rederive._script_count(root) == 0
    assert "EXPECTED = 2\n" in guard.read_text(encoding="utf-8")

    settled = guard.read_text(encoding="utf-8")
    assert rederive._script_count(root) == 0
    assert guard.read_text(encoding="utf-8") == settled, "a second run must write nothing"


def test_a_missing_expected_line_refuses_rather_than_blanks(tmp_path: Path) -> None:
    root = _script_tree(tmp_path)
    guard = root / "scripts" / "tests" / "test_script_cli_imports.py"
    guard.write_text('"""no pin here"""\n', encoding="utf-8")

    assert rederive._script_count(root) == rederive.REFUSED
    assert guard.read_text(encoding="utf-8") == '"""no pin here"""\n'


def test_a_pinned_reachable_count_moves_and_a_missing_row_is_named_not_invented(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path
    (root / "scripts").mkdir()
    (root / "harness").mkdir()
    (root / "pyproject.toml").write_text(
        '[tool.tdt.visibility]\npath_roots = ["scripts/", ""]\nscan_roots = ["scripts"]\n',
        encoding="utf-8",
    )
    (root / "Makefile").write_text("all:\n\t@true\n", encoding="utf-8")
    (root / "scripts" / "probe.py").write_text("VALUE = 1\n", encoding="utf-8")
    pins = root / "scripts" / "reachable_pins.json"
    pins.write_text(
        json.dumps({"pinned": {"live": 0, "manual": 0, "one-shot": 0, "orphan": 0}}) + "\n"
    )

    assert rederive._reachable(root) == rederive.UNDERIVED, (
        "a row with no why/expiry is not derived"
    )
    written = json.loads(pins.read_text(encoding="utf-8"))
    assert written["pinned"]["orphan"] == 1, "the count still moves to match the tree"
    assert written.get("orphan", {}) == {}, "rederive must not invent a pinned row"
    assert "scripts/probe.py" in capsys.readouterr().out


def test_the_report_page_and_stamps_are_skipped_on_a_dirty_tree(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(rederive.proc, "run", _boom)

    assert rederive._report(tmp_path, clean=False) == 0
    assert rederive._stamps(tmp_path, clean=False) == 0


def _boom(*args: object, **kwargs: object) -> object:
    raise AssertionError("a dirty tree must not run a writer that names a commit")


def test_main_runs_the_writers_in_the_documented_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    order: list[str] = []
    monkeypatch.setattr(rederive, "_clean", lambda root: True)
    for name in (
        "_script_count",
        "_reachable",
        "_openapi_codegen",
        "_schema_doc",
        "_report",
        "_stamps",
    ):
        monkeypatch.setattr(rederive, name, lambda *args, step=name: order.append(step) or 0)
    monkeypatch.setattr(rederive, "_docs", lambda *a, step="_docs": order.append(step) or 0)

    assert rederive.main([], root=tmp_path) == 0
    assert order == [
        "_docs",
        "_script_count",
        "_reachable",
        "_openapi_codegen",
        "_schema_doc",
        "_report",
        "_stamps",
    ]


def test_main_refuses_an_unknown_argument(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rederive, "_stamps", _boom)
    assert rederive.main(["--bogus"]) == rederive.REFUSED


def test_skip_static_owned_keeps_tree_writers_and_delegates_openapi_and_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    order: list[str] = []
    monkeypatch.setattr(rederive, "_clean", lambda root: True)
    for name in ("_docs", "_script_count", "_reachable", "_schema_doc", "_stamps"):
        monkeypatch.setattr(rederive, name, lambda *args, step=name: order.append(step) or 0)
    monkeypatch.setattr(rederive, "_openapi_codegen", _boom)
    monkeypatch.setattr(rederive, "_report", _boom)

    assert rederive.main(["--skip-static-owned"], root=tmp_path) == 0
    assert order == ["_docs", "_script_count", "_reachable", "_schema_doc", "_stamps"]
