"""The verdict boundary: one tap and one line must become one valid ledger row."""

from __future__ import annotations

import base64
import json
import shutil
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parents[1]
sys.path.insert(0, str(SCRIPTS))

from verdict_draft import append_note, make_draft, run_capture, write_draft  # noqa: E402

LEDGER = REPO / "harness-local" / "agent-workflow" / "evidence" / "taste-ledger"
pytestmark = pytest.mark.skipif(
    not (LEDGER / "capture.py").is_file(), reason="taste ledger is not local"
)

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFAAH/q842iQAAAABJRU5ErkJggg=="
)
NOTE = "The front page holds together cleanly."


def ledger_copy(tmp_path: Path) -> tuple[Path, Path]:
    root = tmp_path / "tree"
    target = root / LEDGER.relative_to(REPO)
    target.parent.mkdir(parents=True)
    shutil.copytree(LEDGER, target)
    # Other lanes' drafts point at their own artifacts; this probe owns one record.
    inputs = target / "inputs"
    for path in inputs.glob("*.json"):
        if path.name != "candidate_folders.json":
            path.unlink()
    (inputs / "candidate_folders.json").write_text('{"folders": []}\n')
    (target / "owner-notes" / "2026-11-29.md").write_text("# Owner notes\n")
    artifact = root / "harness-local" / "shots" / "reel-a4.png"
    artifact.parent.mkdir(parents=True)
    artifact.write_bytes(PNG)
    return root, target


def test_print_verdict_roundtrips_through_capture(tmp_path: Path) -> None:
    ledger = ledger_copy(tmp_path)[1]
    draft = make_draft(
        day="quiet-2026-11-10",
        reel_id="reel-test",
        review_date="2026-11-29",
        verdict="print",
        note=NOTE,
        artifact_path="harness-local/shots/reel-a4.png",
        scope={"study": "edition-reel", "department": "Print"},
    )
    assert draft["schema"] == "tdt.taste-ledger.input.v1"
    quote = append_note(
        ledger,
        day="quiet-2026-11-10",
        note=NOTE,
        note_date="2026-11-29",
        section="edition-reel reel-test",
    )
    assert quote in (ledger / "owner-notes" / "2026-11-29.md").read_text()
    draft["note"]["quote"] = quote
    written = write_draft(ledger, draft)
    assert written.is_file()

    result = run_capture(ledger)
    assert result.returncode == 0, result.stderr
    rows = [json.loads(line) for line in (ledger / "ledger.jsonl").read_text().splitlines()]
    assert len(rows) == 1
    assert rows[0]["verdict"] == "print"
    assert rows[0]["note_verbatim"] in quote
    assert run_capture(ledger, check=True).returncode == 0


def test_unknown_code_and_missing_note_are_rejected(tmp_path: Path) -> None:
    ledger = ledger_copy(tmp_path)[1]
    with pytest.raises(ValueError, match="code"):
        make_draft(
            day="quiet-2026-11-10",
            reel_id="reel-test",
            review_date="2026-11-29",
            verdict="print",
            note=NOTE,
            artifact_path="harness-local/shots/reel-a4.png",
            scope={"study": "edition-reel"},
            code="not.a.real.code",
        )
    draft = make_draft(
        day="quiet-2026-11-10",
        reel_id="reel-test",
        review_date="2026-11-29",
        verdict="print",
        note=NOTE,
        artifact_path="harness-local/shots/reel-a4.png",
        scope={"study": "edition-reel"},
    )
    draft["note"]["quote"] = "a line nobody wrote"
    write_draft(ledger, draft)
    assert run_capture(ledger).returncode != 0
