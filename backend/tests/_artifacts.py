"""The measured page evidence a test may read: a snapshot, while a manifest binds it.

A DOM snapshot is what the browser drew for one plan under one renderer. `harness-local/slice/out/`
is rebuilt in place while tests read it, so a test that trusts the file takes heights from one plan
and material from another: it goes red for a reason that is not the code, and that red teaches
people to ignore reds. The manifest already records the binding — `status`, `plan_sha256`,
`dom_plan_sha256`, `surface_sha256`, `dom_surface_sha256` (`scripts/slice/manifest.py`) — so the
snapshot is evidence only while the record is `current` and every digest still agrees with the file.

A snapshot that is not bound is not "no evidence yet": it is a skip that names what disagreed, so
the report says *why* nothing was checked. Passing silently is the one answer that is not allowed.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest

from app.composition.intent import gate, report

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "harness-local" / "slice" / "out"
SURFACE = ROOT / "scripts" / "slice" / "surface"


def drawn_document(
    snapshot: str,
    shape: str = "a4",
    *,
    out: Path | None = None,
    surface: Path | None = None,
) -> dict[str, Any]:
    """The drawn page for `snapshot` `shape`, or a skip naming why it is not evidence.

    Two kinds of disagreement are refused, because they happen differently. The record against
    itself is the manifest saying the plan and the snapshot were once different. The record
    against the files is the tree changing after the manifest was written — a rebuild caught
    halfway, which is the case that used to turn the test red.
    """
    out = OUT if out is None else out
    surface = SURFACE if surface is None else surface
    manifest_path = out / "manifest.json"
    if not manifest_path.exists():
        _skip_absent(manifest_path, "artifact manifest")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    record = next(
        (
            row
            for row in manifest.get("records") or ()
            if row.get("snapshot") == snapshot and row.get("shape") == shape
        ),
        None,
    )
    if record is None:
        pytest.skip(f"the manifest records no {snapshot} {shape} snapshot, so nothing measures it")
    if record.get("status") != gate.CURRENT:
        pytest.skip(
            f"{snapshot} {shape}: status={record.get('status')}, so the record is not evidence"
        )
    plan_path = _named(record, "plan")
    dom_path = _named(record, "dom")
    for path, what in ((plan_path, "plan"), (dom_path, "drawn page")):
        if not path.exists():
            _skip_absent(path, f"{snapshot} {shape} {what}")
    drawn = json.loads(dom_path.read_text(encoding="utf-8"))
    checks = (
        (
            "plan_sha256",
            record.get("plan_sha256"),
            "dom_plan_sha256",
            record.get("dom_plan_sha256"),
        ),
        (
            "surface_sha256",
            record.get("surface_sha256"),
            "dom_surface_sha256",
            record.get("dom_surface_sha256"),
        ),
        ("plan_sha256", _sha(plan_path.read_bytes()), "dom_plan_sha256", drawn.get("plan_sha256")),
        (
            "surface_sha256",
            report.surface_revision(surface),
            "dom_surface_sha256",
            drawn.get("surface_sha256"),
        ),
        ("dom.sha256", _sha(dom_path.read_bytes()), "record.dom.sha256", _digest(record, "dom")),
    )
    for left_name, left, right_name, right in checks:
        if not left or left != right:
            disagreement = f"{left_name} {_short(left)} != {right_name} {_short(right)}"
            pytest.skip(f"{snapshot} {shape}: {disagreement}")
    return drawn


def block_heights(drawn: Mapping[str, Any]) -> dict[int, float]:
    """What each source block costs its page, summed over the pieces it printed in.

    The author of this rule is `scripts/slice/build.py::measured_from_dom`, and the sum is its
    point: a paragraph the paginator continued prints in two pieces on two pages, and its cost is
    both of them. Reading the last row alone halves the block, and the next plan splits it again —
    the witness writing the plan.
    """
    rows: dict[int, float] = {}
    for page in drawn.get("pages") or ():
        for row in page.get("blocks") or ():
            if row.get("height") is None:
                continue
            block = row["block"]
            rows[block] = rows.get(block, 0.0) + float(row.get("cost", row.get("height")))
    return rows


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _digest(record: Mapping[str, Any], field: str) -> object:
    return (record.get(field) or {}).get("sha256")


def _named(record: Mapping[str, Any], field: str) -> Path:
    """A path from the record, read against the repo: the manifest writes them repo-relative."""
    path = Path(str((record.get(field) or {}).get("path") or ""))
    return path if path.is_absolute() else ROOT / path


def _short(value: object) -> str:
    return str(value or "missing")[:16]


def _skip_absent(path: Path, what: str) -> None:
    pytest.skip(f"no {what} at {_shown(path)}: nothing here measures this snapshot")


def _shown(path: Path) -> str:
    """A path a reader can check: repo-relative when it is inside the repo."""
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)
