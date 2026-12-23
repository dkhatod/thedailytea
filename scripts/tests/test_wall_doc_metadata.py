"""Verified-date metadata edits do not stale wall certificates; behavior edits still do."""

from __future__ import annotations

import sys
from pathlib import Path

from harness.core import proc  # pyrefly: ignore[missing-import]

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import tip_audit  # noqa: E402  # pyrefly: ignore[missing-import]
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
