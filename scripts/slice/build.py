#!/usr/bin/env python3
"""S1: build one snapshot into an opening page, a continuation, and an accounting.

    PYTHONPATH=backend uv run --project backend python scripts/slice/build.py \
        synthetic long-read sparse image-heavy

Each snapshot is read from `harness-local/freeze/<snapshot>/material.json` when that
file exists, else from `scripts/slice/fixtures/<snapshot>.json`. The fixture carries
invented text, so another checkout reproduces the slice without any private article
content:

    ... python scripts/slice/build.py synthetic

Writes, per snapshot, into `harness-local/slice/out/<snapshot>/`:

    contract.json    the intent contract as data
    ledger.json      every source block the pages must account for, per occurrence
    plan-a4.json     what the surface draws at 1440
    plan-phone.json  the same ranges at 390
    index.html       the surface, which names the renderer that drew it

and prints the counts. Exit code is non-zero if any finding is not empty.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.composition.intent import slice_report  # noqa: E402
from app.composition.intent.report import (  # noqa: E402
    blocking,
    image_shapes_from_evidence,
    shape_evidence_from_dom,
)

FIXTURES = ROOT / "scripts" / "slice" / "fixtures"
FREEZE = ROOT / "harness-local" / "freeze"
OUT = ROOT / "harness-local" / "slice" / "out"
SURFACE = ROOT / "scripts" / "slice" / "surface"


def material_for(snapshot: str) -> tuple[dict, str]:
    frozen = FREEZE / snapshot / "material.json"
    if frozen.exists():
        return json.loads(frozen.read_text()), f"freeze/{snapshot}/material.json"
    fixture = FIXTURES / f"{snapshot}.json"
    if not fixture.exists():
        raise SystemExit(f"no snapshot {snapshot!r}: neither {frozen} nor {fixture} exists")
    return json.loads(fixture.read_text()), f"scripts/slice/fixtures/{snapshot}.json"


def measured_heights(snapshot: str) -> dict[str, dict[int, float]]:
    """Block heights from the previous pass's DOM snapshots: the re-measure half of the loop."""
    heights: dict[str, dict[int, float]] = {}
    for shape, width in (("a4", 1440), ("phone", 390)):
        path = OUT / snapshot / f"dom-{width}.json"
        if not path.exists():
            continue
        drawn = json.loads(path.read_text())
        rows = {
            row["block"]: row["height"]
            for page in drawn.get("pages") or ()
            for row in page.get("blocks") or ()
            if row.get("height") is not None
        }
        if rows:
            heights[shape] = rows
    return heights


def main(argv: list[str]) -> int:
    measured = "--measured" in argv
    check_only = "--check" in argv
    snapshots = [row for row in argv if not row.startswith("--")] or ["synthetic"]
    reports = []
    for snapshot in snapshots:
        material, origin = material_for(snapshot)
        # Picture-shape evidence is a cached artifact, not a per-pass guess: a pass that excludes
        # a picture stops drawing it, and measuring only what is drawn would lose the evidence
        # that justified the exclusion and readmit it on the next pass.
        evidence: dict[str, list[int]] = {}
        store = OUT / snapshot / "image-shapes.json"
        if store.exists():
            evidence.update(json.loads(store.read_text()))
        for width in (1440, 390):
            dom_path = OUT / snapshot / f"dom-{width}.json"
            if dom_path.exists():
                evidence.update(shape_evidence_from_dom(json.loads(dom_path.read_text())))
        if evidence:
            OUT.joinpath(snapshot).mkdir(parents=True, exist_ok=True)
            store.write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n")
        shapes = image_shapes_from_evidence(material, evidence)
        report = slice_report(
            material,
            snapshot=snapshot,
            origin="",
            out_dir=OUT,
            surface_dir=SURFACE,
            heights=measured_heights(snapshot) if measured else None,
            image_shapes=shapes,
            write=not check_only,
        )
        report["origin"] = origin
        reports.append(report)
    print(json.dumps(reports, indent=2))
    # A recorded decision (a deferred picture, a thin page) is not a failure. A finding that
    # means the artifact is wrong — a page taller than its box, a block the ledger cannot
    # account for — is, and the exit code says so.
    return 0 if all(not blocking(row["findings"]) for row in reports) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
