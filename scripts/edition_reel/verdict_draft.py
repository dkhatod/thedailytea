"""One owner verdict -> one unchanged taste-ledger input draft.

The ledger's own ``capture.py`` stays the authority: it computes hashes, binds quotes to
lines, rejects unknown codes and rewrites outputs. This module only makes a valid draft,
appends the owner's line once per day, and calls that script.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SCHEMA = "tdt.taste-ledger.input.v1"
REPO = Path(__file__).resolve().parents[2]
LEDGER_REL = "harness-local/agent-workflow/evidence/taste-ledger"
DEFAULT_CODES = REPO / LEDGER_REL / "CODES.json"
VERDICTS = {"print", "not", "unsure"}
SAFE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")


def _name(kind: str, value: str) -> str:
    if not SAFE.fullmatch(value):
        raise ValueError(f"unsafe {kind}: {value!r}")
    return value


def _codes(codes_path: Path | None) -> dict[str, Any]:
    path = codes_path or DEFAULT_CODES
    if not path.is_file():
        raise ValueError(f"no taste ledger codes at {path}")
    return json.loads(path.read_text())


def make_draft(
    *,
    day: str,
    reel_id: str,
    review_date: str,
    verdict: str,
    note: str,
    artifact_path: str,
    scope: dict[str, Any],
    code: str | None = None,
    uncertainty_code: str | None = None,
    crop_rect: list[int] | None = None,
    codes_path: Path | None = None,
) -> dict[str, Any]:
    """Build a draft the ledger's capture script accepts, with no inferred verdict."""
    _name("day", day)
    _name("reel id", reel_id)
    if verdict not in VERDICTS:
        raise ValueError(f"verdict must be print, not or unsure: {verdict!r}")
    note = note.strip()
    if not note or "\n" in note:
        raise ValueError("the note must be one line")
    ledger_codes = _codes(codes_path)
    note_doc = f"{LEDGER_REL}/owner-notes/{review_date}.md"
    codes: list[dict[str, Any]] = []
    if code is not None:
        if code not in ledger_codes.get("taste", {}):
            raise ValueError(f"unknown taste code: {code}")
        entry: dict[str, Any] = {
            "code": code,
            "params": {},
            "evidence": {"doc": note_doc, "quote": f"REL {day}: {note}"},
        }
        if crop_rect is not None:
            if len(crop_rect) != 4 or any(not isinstance(v, int) or v < 0 for v in crop_rect):
                raise ValueError(f"bad crop rect: {crop_rect!r}")
            entry["params"] = {"crop_rect": crop_rect}
        codes.append(entry)
    uncertainty = None
    if verdict == "unsure":
        if uncertainty_code not in ledger_codes.get("uncertainty", {}):
            raise ValueError(f"unsure needs a closed uncertainty code: {uncertainty_code!r}")
        uncertainty = {"kind": "uncertainty", "code": uncertainty_code, "params": {}}
    elif uncertainty_code is not None:
        raise ValueError(f"{verdict} must not carry uncertainty")
    quote = f"REL {day}: {note}"
    return {
        "schema": SCHEMA,
        "review_id": f"edition-reel-{reel_id}",
        "review_date": review_date,
        "owner_reaction_id": f"reel-{reel_id}-{day}",
        "artifact": {"path": artifact_path, "kind": "contact_sheet"},
        "scope": {"study": "edition-reel", "reel": reel_id, "day": day, **scope},
        "verdict": verdict,
        "uncertainty": uncertainty,
        "codes": codes,
        "note": {"doc": note_doc, "quote": quote},
        "study_check": {"reason": "studycheck.no_saved_rows"},
        "provenance_kind": "owner_verdict",
    }


def append_note(
    ledger_dir: Path,
    *,
    day: str,
    note: str,
    note_date: str | None = None,
    section: str = "edition reel",
) -> str:
    """Append one quoted line, replacing this day's earlier line on a repeat verdict."""
    _name("day", day)
    note = note.strip()
    if not note or "\n" in note:
        raise ValueError("the note must be one line")
    quote = f"REL {day}: {note}"
    date = note_date or datetime.now(UTC).date().isoformat()
    path = ledger_dir / "owner-notes" / f"{date}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = (
        path.read_text().splitlines() if path.is_file() else [f"# Owner notes, VERBATIM ({date})"]
    )
    lines = [line for line in lines if not line.startswith(f'"REL {day}:')]
    heading = f"## {section}"
    if heading not in lines:
        lines.extend(["", heading])
    lines.append(f'"{quote}"')
    path.write_text("\n".join(lines).rstrip() + "\n")
    return quote


def write_draft(ledger_dir: Path, draft: dict[str, Any]) -> Path:
    """One file per reel day: a repeated verdict replaces the same draft."""
    if draft.get("schema") != SCHEMA:
        raise ValueError("not a taste-ledger input draft")
    path = ledger_dir / "inputs" / f"reel-{draft['scope']['reel']}-{draft['scope']['day']}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    document = {"schema": SCHEMA, "records": [draft]}
    path.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n")
    return path


def run_capture(ledger_dir: Path, *, check: bool = False) -> subprocess.CompletedProcess[str]:
    """Call the unchanged ledger script; never rewrite its outputs here."""
    script = ledger_dir / "capture.py"
    if not script.is_file():
        raise ValueError(f"no capture script at {script}")
    command = [sys.executable, str(script)] + (["--check"] if check else [])
    return subprocess.run(command, cwd=ledger_dir, capture_output=True, text=True, check=False)
