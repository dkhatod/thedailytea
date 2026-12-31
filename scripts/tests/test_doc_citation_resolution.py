"""A bare module citation with a symbol resolves to the one file that defines it."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]


def load_sweep() -> Any:
    spec = importlib.util.spec_from_file_location(
        "check_doc_citations_under_test", ROOT / "scripts" / "check_doc_citations.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def check() -> Any:
    return load_sweep()


def write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def doc(root: Path, line: str) -> None:
    write(root, "docs/adr/0001-a-record.md", f"# A record\n\n{line}\n")


def test_a_guard_manifest_key_resolves_the_module_that_defines_its_symbol(
    check: Any, tmp_path: Path
) -> None:
    write(tmp_path, "backend/app/api/notes.py", "def list_notes():\n    ...\n")
    write(tmp_path, "backend/app/schemas/notes.py", "class NoteCreate:\n    pass\n")
    write(tmp_path, "backend/app/services/notes.py", "def keep_note():\n    ...\n")
    write(
        tmp_path,
        "backend/app/repositories/notes.py",
        "class NoteRepository:\n    def _keep(self):\n        ...\n",
    )
    write(
        tmp_path,
        "scripts/check_tenant_scope.py",
        'MANIFEST = {"notes.py::NoteRepository._keep": "shared executor"}\n',
    )
    assert check.scan(tmp_path) == []
    assert check.populations(tmp_path)["scripts/"] == 1


def test_a_symbol_defined_in_two_bare_name_files_is_still_ambiguous(
    check: Any, tmp_path: Path
) -> None:
    write(tmp_path, "backend/app/api/reads.py", "class Reader:\n    pass\n")
    write(tmp_path, "backend/app/services/reads.py", "class Reader:\n    pass\n")
    doc(tmp_path, "the reader (`reads.py::Reader`)")
    (finding,) = check.scan(tmp_path)
    assert finding.problem == "ambiguous file"
    assert finding.cited == "reads.py::Reader"


def test_a_guard_manifest_key_with_a_gone_symbol_is_a_finding(check: Any, tmp_path: Path) -> None:
    write(tmp_path, "backend/app/api/notes.py", "def list_notes():\n    ...\n")
    write(
        tmp_path,
        "backend/app/repositories/notes.py",
        "class NoteRepository:\n    def _keep(self):\n        ...\n",
    )
    write(
        tmp_path,
        "scripts/check_tenant_scope.py",
        'MANIFEST = {"notes.py::GoneRepository._keep": "stale"}\n',
    )
    (finding,) = check.scan(tmp_path)
    assert finding.cited == "notes.py::GoneRepository"
    assert finding.problem == "ambiguous file"
