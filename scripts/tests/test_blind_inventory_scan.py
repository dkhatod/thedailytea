"""The blind inventory answers from one shared repository scan and one edge pass."""

from __future__ import annotations

import sys
from functools import cache
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from scripts import impact  # noqa: E402


@cache
def repository_blind_files() -> tuple[str, ...]:
    return tuple(impact.blind_files(ROOT))


def test_blind_files_answers_from_one_edge_pass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from test_blind_inventory import _tree  # pyrefly: ignore[missing-import]

    root = _tree(
        tmp_path,
        **{
            "pyproject.toml": '[tool.tdt.visibility]\npath_roots = ["scripts/", ""]\n'
            'scan_roots = ["scripts"]\n',
            "scripts__mod.py": "VALUE = 1\n",
            "scripts__lonely.py": "VALUE = 1\n",
            "scripts__tests__test_mod.py": "from scripts.mod import VALUE\n\ndef test_v():\n"
            "    assert VALUE == 1\n",
        },
    )

    def fail(self: object, rel_file: str) -> list[str]:
        raise AssertionError(f"per-file importer walk for {rel_file}")

    monkeypatch.setattr(impact.selector_closure.ModuleGraph, "importers_of", fail)
    assert impact.blind_files(root) == ["scripts/lonely.py"]
