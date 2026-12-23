"""Verified-date metadata edits do not stale wall certificates; behavior edits still do."""

from __future__ import annotations

import sys
from pathlib import Path

from harness.core import proc  # pyrefly: ignore[missing-import]

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import tip_audit  # noqa: E402  # pyrefly: ignore[missing-import]
import tip_digest  # noqa: E402  # pyrefly: ignore[missing-import]
import tip_stamps  # noqa: E402  # pyrefly: ignore[missing-import]

DOC = "---\ngoverns: code.py\nverified: 2026-12-01\n---\n\n# Page\n\nbody\n"


def _git(root: Path, *args: str) -> None:
    done = proc.run(("git", *args), cwd=root, timeout=60)
    assert done.code == 0, done.stderr


def _commit(root: Path, message: str) -> None:
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", message)


def _tree(tmp_path: Path, monkeypatch, *, command: str = "true", verdict: str = "") -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    (root / "pyproject.toml").write_text(
        '[tool.tdt.visibility]\npath_roots = ["", "."]\nscan_roots = ["."]\n', encoding="utf-8"
    )
    (root / "doc.md").write_text(DOC, encoding="utf-8")
    (root / "code.py").write_text("VALUE = 1\n", encoding="utf-8")
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "a@b.c")
    _git(root, "config", "user.name", "t")
    _commit(root, "initial")
    wall = tip_audit.Wall(
        "sabotage",
        "guards that bit",
        ("doc.md", "code.py"),
        command,
        command,
        verdict,
    )
    monkeypatch.setattr(tip_audit, "WALLS", (wall,))
    monkeypatch.setattr(tip_stamps, "STAMPS", root / "tip_stamps.json")
    return root


def _sign(root: Path) -> None:
    assert tip_stamps.record(root, states={"sabotage": "green"}) == 0
    _commit(root, "certificate")


def _state(root: Path) -> str:
    rows = tip_audit.walls(root)
    assert len(rows) == 1
    return rows[0][3]


def _stamp(root: Path) -> dict[str, str]:
    import json

    return json.loads((root / "tip_stamps.json").read_text(encoding="utf-8"))["wall"]["sabotage"]


def test_verified_date_only_edit_keeps_the_wall_current(tmp_path, monkeypatch) -> None:
    root = _tree(tmp_path, monkeypatch)
    _sign(root)
    (root / "doc.md").write_text(DOC.replace("2026-12-01", "2026-12-23"), encoding="utf-8")
    _commit(root, "bump verified date")
    assert _state(root) == "ok", "a verified-date edit does not change what the wall measures"


def test_behavior_relevant_doc_edit_still_stales_the_wall(tmp_path, monkeypatch) -> None:
    root = _tree(tmp_path, monkeypatch)
    _sign(root)
    (root / "doc.md").write_text(DOC + "a changed claim\n", encoding="utf-8")
    _commit(root, "change the page")
    assert _state(root) == "STALE"


def test_code_edit_still_stales_the_wall(tmp_path, monkeypatch) -> None:
    root = _tree(tmp_path, monkeypatch)
    _sign(root)
    (root / "code.py").write_text("VALUE = 2\n", encoding="utf-8")
    _commit(root, "change the code")
    assert _state(root) == "STALE"


def test_governs_metadata_edit_still_stales_the_wall(tmp_path, monkeypatch) -> None:
    root = _tree(tmp_path, monkeypatch)
    _sign(root)
    (root / "doc.md").write_text(DOC.replace("code.py", "doc.md"), encoding="utf-8")
    _commit(root, "change governs")
    assert _state(root) == "STALE"


def test_verified_outside_front_matter_is_content(tmp_path, monkeypatch) -> None:
    root = _tree(tmp_path, monkeypatch)
    _sign(root)
    (root / "doc.md").write_text(DOC + "verified: 2026-12-23\n", encoding="utf-8")
    _commit(root, "mention a date in body")
    assert _state(root) == "STALE"


def test_invalid_verified_date_is_content(tmp_path, monkeypatch) -> None:
    root = _tree(tmp_path, monkeypatch)
    _sign(root)
    (root / "doc.md").write_text(DOC.replace("2026-12-01", "not-a-date"), encoding="utf-8")
    _commit(root, "break the date")
    assert _state(root) == "STALE"


def test_record_keeps_old_certificate_on_metadata_only_commit(tmp_path, monkeypatch) -> None:
    root = _tree(tmp_path, monkeypatch)
    _sign(root)
    before = _stamp(root)
    (root / "doc.md").write_text(DOC.replace("2026-12-01", "2026-12-23"), encoding="utf-8")
    _commit(root, "bump verified date")
    assert tip_stamps.record(root) == 0
    assert _stamp(root) == before


def test_refresh_runs_zero_walls_for_metadata_only_commit(tmp_path, monkeypatch) -> None:
    root = _tree(tmp_path, monkeypatch)
    script = root.parent / "wall.py"
    script.write_text(
        "open(" + repr(str(root.parent / "ran.log")) + ", 'a').write('ran\\n')\n"
        "print('sabotage: 1 verdict')\n",
        encoding="utf-8",
    )
    command = f"{sys.executable} {script}"
    wall = tip_audit.Wall(
        "sabotage",
        "guards that bit",
        ("doc.md", "code.py"),
        command,
        command,
        r"sabotage: \d+ verdict",
    )
    monkeypatch.setattr(tip_audit, "WALLS", (wall,))
    _sign(root)
    (root / "doc.md").write_text(DOC.replace("2026-12-01", "2026-12-23"), encoding="utf-8")
    _commit(root, "bump verified date")
    assert tip_stamps.refresh(root) == 0
    assert not (root.parent / "ran.log").exists(), "no wall command runs for metadata only"


def test_real_wall_closures_drop_documentation_paths() -> None:
    import tip_inputs  # pyrefly: ignore[missing-import]

    for wall in tip_audit.WALLS:
        paths = set(tip_audit.wall_paths(wall))
        docs = {one for one in paths if tip_inputs.tip_digest.is_document(one)}
        if wall.name == "sabotage":
            assert {
                "docs/composition-engine.md",
                "docs/extension-seams.md",
            } <= docs, docs
        else:
            assert not docs, f"{wall.name} still watches documentation: {sorted(docs)}"
    proofs = set(
        tip_audit.wall_paths(next(w for w in tip_audit.WALLS if w.name == "parameter-proofs"))
    )
    assert "scripts/size_budgets.json" in proofs


def test_a_doc_named_by_a_module_is_not_a_derived_input(tmp_path, monkeypatch) -> None:
    import tip_inputs  # pyrefly: ignore[missing-import]

    monkeypatch.setattr(tip_digest, "anchors_by_target", lambda: {})
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "page.md").write_text("# page\n", encoding="utf-8")
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "budgets.json").write_text("{}\n", encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text(
        '[tool.tdt.visibility]\npath_roots = ["", "data/"]\nscan_roots = ["."]\n', encoding="utf-8"
    )
    (tmp_path / "Makefile").write_text("wall:\n\tuv run python a.py\n", encoding="utf-8")
    (tmp_path / "a.py").write_text("import b\n\nprint(b.rows())\n", encoding="utf-8")
    (tmp_path / "b.py").write_text(
        "from pathlib import Path\n\nROOT = Path(__file__).parent\n"
        'DOC = ROOT / "docs" / "page.md"\n'
        'BUDGETS = ROOT / "data" / "budgets.json"\n\n\n'
        "def rows():\n    return DOC.read_text() + BUDGETS.read_text()\n",
        encoding="utf-8",
    )
    derived = set(tip_inputs.inputs_for("make wall", tmp_path))
    assert "data/budgets.json" in derived, derived
    assert "docs/page.md" not in derived, derived


def test_sabotage_anchor_doc_change_stales_but_prose_does_not(tmp_path, monkeypatch) -> None:
    root = _tree(tmp_path, monkeypatch)
    (root / "doc.md").unlink()
    (root / "docs").mkdir()
    target = root / "docs" / "composition-engine.md"
    target.write_text("# Page\n\n## The one law\n\nbody\n", encoding="utf-8")
    wall = tip_audit.Wall(
        "sabotage",
        "guards that bit",
        ("docs/composition-engine.md", "code.py"),
        "true",
        "true",
        "",
    )
    monkeypatch.setattr(tip_audit, "WALLS", (wall,))
    monkeypatch.setattr(
        tip_digest,
        "anchors_by_target",
        lambda: {"docs/composition-engine.md": ("## The one law\n",)},
    )
    _commit(root, "anchor document")
    _sign(root)
    target.write_text("# Page\n\n## The one law\n\nnew prose\n", encoding="utf-8")
    _commit(root, "prose only")
    assert _state(root) == "ok"
    target.write_text("# Page\n\n## The law\n\nnew prose\n", encoding="utf-8")
    _commit(root, "anchor broke")
    assert _state(root) == "STALE"


def test_a_doc_nested_under_a_directory_input_stays_non_behavioral(tmp_path, monkeypatch) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    (root / "pyproject.toml").write_text(
        '[tool.tdt.visibility]\npath_roots = ["", "."]\nscan_roots = ["."]\n', encoding="utf-8"
    )
    (root / "pkg").mkdir()
    (root / "pkg" / "code.py").write_text("VALUE = 1\n", encoding="utf-8")
    (root / "pkg" / "README.md").write_text("# pkg\n\nprose\n", encoding="utf-8")
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "a@b.c")
    _git(root, "config", "user.name", "t")
    _commit(root, "initial")
    wall = tip_audit.Wall(
        "sabotage",
        "cases per instrument",
        ("pkg/",),
        "true",
        "true",
        "",
    )
    monkeypatch.setattr(tip_audit, "WALLS", (wall,))
    monkeypatch.setattr(tip_stamps, "STAMPS", root / "tip_stamps.json")
    _sign(root)
    (root / "pkg" / "README.md").write_text("# pkg\n\nnew prose\n", encoding="utf-8")
    _commit(root, "prose in nested doc")
    assert _state(root) == "ok"
    (root / "pkg" / "code.py").write_text("VALUE = 2\n", encoding="utf-8")
    _commit(root, "code changed")
    assert _state(root) == "STALE"


def test_an_untracked_narrower_file_cannot_hide_a_tracked_directory(tmp_path: Path) -> None:
    """A wall's input set must not depend on ignored local dirs like frontend/node_modules."""
    import tip_inputs  # pyrefly: ignore[missing-import]

    root = tmp_path / "repo"
    (root / "frontend" / "src").mkdir(parents=True)
    (root / "frontend" / "src" / "app.ts").write_text("export const x = 1;\n", encoding="utf-8")
    (root / "pyproject.toml").write_text(
        '[tool.tdt.visibility]\npath_roots = ["", "."]\nscan_roots = ["."]\n',
        encoding="utf-8",
    )
    (root / "Makefile").write_text("wall:\n\tuv run python impact.py\n", encoding="utf-8")
    (root / "impact.py").write_text(
        "from pathlib import Path\n\n"
        "ROOT = Path(__file__).resolve().parent\n"
        'FRONTEND = ROOT / "frontend"\n'
        'VITEST = ROOT / "frontend" / "node_modules" / ".bin" / "vitest"\n\n'
        "def read() -> tuple[bool, bool]:\n"
        "    return FRONTEND.is_dir(), VITEST.is_file()\n",
        encoding="utf-8",
    )
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "a@b.c")
    _git(root, "config", "user.name", "t")
    _commit(root, "initial")
    absent = tip_inputs.wall_inputs("make wall", ("impact.py",), root)
    assert "frontend/" in absent, absent
    digest = tip_audit.inputs_digest(absent, root)
    vitest = root / "frontend" / "node_modules" / ".bin" / "vitest"
    vitest.parent.mkdir(parents=True)
    vitest.write_text("#!/bin/sh\n", encoding="utf-8")
    tip_inputs._tracked.cache_clear()
    tip_inputs.inputs_for.cache_clear()
    present = tip_inputs.wall_inputs("make wall", ("impact.py",), root)
    assert present == absent, present
    assert "frontend/" in present, present
    assert "frontend/node_modules/.bin/vitest" not in present, present
    assert tip_audit.inputs_digest(present, root) == digest
