"""The UNHOMED family reports: Svelte components and Python modules sharing a last word.

Split from `scripts/tests/test_concepts.py` when `--families-py` arrived: that file sat at its
recorded size budget, and the two report shapes (a component family and a Python module family)
test one module, `scripts/concept_families.py`. The index tests stay in `test_concepts.py`.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import concepts  # noqa: E402  # pyrefly: ignore[missing-import]

FAMILIES = {
    "frontend/src/lib/settings/SourceSettingsCard.svelte": "<div><slot /></div>\n",
    "frontend/src/lib/capture/CaptureCard.svelte": "<div><slot /></div>\n",
    "frontend/src/lib/ui/Sheet.svelte": "<div><slot /></div>\n",
    "frontend/src/lib/reader/Sheet.svelte": "<div><slot /></div>\n",
    "frontend/src/lib/reader/Row.svelte": "<div><slot /></div>\n",
    "frontend/src/lib/reader/Header.svelte": "<header><slot /></header>\n",
}

PY_FAMILIES = {
    "backend/app/composition/plan.py": '"""Legacy plan."""\n',
    "backend/app/curated/contracts/plan.py": '"""Contract plan."""\nX = 1\n',
    "backend/app/curated/flow/plan.py": "from app.curated.contracts.plan import X\n",
    "backend/app/curated/contracts/breaks_memo.py": '"""Break memo."""\n',
    "backend/app/curated/flow/render_memo.py": '"""Render memo."""\n',
    "backend/app/curated/flow/unique.py": '"""Alone."""\n',
}


def scratch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, files: dict[str, str]) -> Path:
    """Write `files` into a scratch tree and point the detector at it. No git, no cache."""
    for rel, text in files.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    monkeypatch.setattr(concepts, "ROOT", tmp_path)
    monkeypatch.setattr(concepts, "tracked_files", lambda: sorted(files))
    monkeypatch.setattr(concepts, "CACHE", tmp_path / ".cache" / "concepts.json")
    monkeypatch.setattr(concepts, "CONCEPTS_MD", tmp_path / "docs" / "concepts.md")
    return tmp_path


def test_families_lists_every_member_of_every_shared_suffix(tmp_path, monkeypatch, capsys):
    scratch(tmp_path, monkeypatch, FAMILIES)
    assert concepts.main(["--families"]) == 0, "the report never fails a build"
    out = capsys.readouterr().out

    assert "Card 2" in out
    assert "frontend/src/lib/settings/SourceSettingsCard.svelte" in out
    assert "frontend/src/lib/capture/CaptureCard.svelte" in out
    assert "Sheet 2" in out
    assert out.count("Sheet.svelte") == 2, "two files with one name is the defect being reported"
    assert "Header" not in out, "a family of one is not a family"


def test_families_py_reports_overloaded_python_stem_words_and_their_consumers(
    tmp_path, monkeypatch, capsys
):
    """The Python half of the UNHOMED signal: `plan.py` three times, `*_memo` twice."""
    scratch(tmp_path, monkeypatch, PY_FAMILIES)
    assert concepts.main(["--families-py"]) == 0, "the report never fails a build"
    out = capsys.readouterr().out

    assert "plan 3" in out, out
    assert "backend/app/composition/plan.py" in out
    assert "backend/app/curated/contracts/plan.py" in out
    assert "backend/app/curated/flow/plan.py" in out
    assert "memo 2" in out, "an overloaded suffix (`breaks_memo`, `render_memo`) is one family"
    assert "backend/app/curated/contracts/breaks_memo.py" in out
    assert "1 consumer" in out, "the imported member names its consumer count"
    assert "unique.py" not in out, "a family of one is not a family"
    assert "families with 2+ members over 6 modules" in out
