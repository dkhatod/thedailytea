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

import hashlib
import inspect
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.composition.intent import slice_report  # noqa: E402
from app.composition.intent.report import (  # noqa: E402
    blocking,
    image_shapes_from_evidence,
    page_costs_from_dom,
    shape_evidence_from_dom,
)

#: Bump only when the *meaning* of an identity key changes; the source hash covers the rest.
IDENTITY_SCHEMA = 1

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


def measured_from_dom(snapshot: str) -> dict[str, dict]:
    """What the previous pass's DOM snapshots measured, per shape: the re-measure half.

    Three numbers come from one walk: each source block's height, what each display repeat
    costs the page it prints on, and what the page's own words (kicker, head, deck, byline,
    jump) cost. Only the first two feed the plan, on the same `--measured` channel block
    heights already use. The third is a *reserve*, and a reserve is part of the page box: it
    stays authored, and `manifest.py` fails when the render disagrees with it. A witness may
    not write the plan, or the next render is judged against itself.
    """
    heights: dict[str, dict[int, float]] = {}
    devices: dict[str, dict[str, float]] = {}
    furniture: dict[str, dict[str, float]] = {}
    for shape, width in (("a4", 1440), ("phone", 390)):
        path = OUT / snapshot / f"dom-{width}.json"
        if not path.exists():
            continue
        drawn = json.loads(path.read_text())
        # A block's cost is what every piece of it prints at. A paragraph the paginator continued
        # prints in two pieces on two pages, and its whole cost is the sum of them (the first
        # piece carries no closing gap, the last one does). Taking the last row instead would
        # halve the block on the next pass and split it again — the witness writing the plan.
        rows: dict[int, float] = {}
        for page in drawn.get("pages") or ():
            for row in page.get("blocks") or ():
                if row.get("height") is None:
                    continue
                block = row["block"]
                rows[block] = rows.get(block, 0.0) + float(row.get("cost", row.get("height")))
        if rows:
            heights[shape] = rows
        costs = page_costs_from_dom(drawn)
        if costs["repeats"]:
            devices[shape] = costs["repeats"]
        if costs["furniture"]:
            furniture[shape] = costs["furniture"]
    return {"heights": heights, "devices": devices, "furniture": furniture}


def _identity_derivation() -> str:
    """What this pass's picture identities were derived from.

    `image-shapes.json` is keyed by `asset_identity`. If the rule behind that key changes - the
    case-only, query or encoded-delimiter decisions of ADR-0075 amendment 03 - an old cache
    silently answers for keys that now mean something else. Measured once: a cache written before
    that change lost a banner's shape, the advertisement printed, and `image-heavy` went 14 -> 17.

    So the store records the source it was derived from, and a mismatch discards the cache
    instead of merging it. The evidence is re-derivable from the DOM; a stale record is not.
    """
    from app.composition.intent.identity import asset_identity

    source = inspect.getsource(asset_identity) + "\n" + str(IDENTITY_SCHEMA)
    return hashlib.sha256(source.encode()).hexdigest()[:16]


def _load_evidence(store: Path) -> tuple[dict[str, list[int]], str | None]:
    """Read the cached shapes, refusing a store written under another derivation."""
    if not store.exists():
        return {}, None
    try:
        payload = json.loads(store.read_text())
    except json.JSONDecodeError:
        return {}, "unreadable"
    if not isinstance(payload, dict) or "shapes" not in payload:
        return {}, "unversioned"
    if payload.get("derivation") != _identity_derivation():
        return {}, "another derivation"
    shapes = payload.get("shapes")
    return (shapes if isinstance(shapes, dict) else {}), None


def main(argv: list[str]) -> int:
    use_measured = "--measured" in argv
    check_only = "--check" in argv
    snapshots = [row for row in argv if not row.startswith("--")] or ["synthetic"]
    reports = []
    for snapshot in snapshots:
        material, origin = material_for(snapshot)
        # Picture-shape evidence is a cached artifact, not a per-pass guess: a pass that excludes
        # a picture stops drawing it, and measuring only what is drawn would lose the evidence
        # that justified the exclusion and readmit it on the next pass.
        store = OUT / snapshot / "image-shapes.json"
        evidence, refused = _load_evidence(store)
        if refused:
            print(f"{snapshot}: image-shapes cache refused ({refused}); re-derived from the DOM")
        for width in (1440, 390):
            dom_path = OUT / snapshot / f"dom-{width}.json"
            if dom_path.exists():
                evidence.update(shape_evidence_from_dom(json.loads(dom_path.read_text())))
        if evidence:
            OUT.joinpath(snapshot).mkdir(parents=True, exist_ok=True)
            store.write_text(
                json.dumps(
                    {"derivation": _identity_derivation(), "shapes": evidence},
                    indent=2,
                    sort_keys=True,
                )
                + "\n"
            )
        shapes = image_shapes_from_evidence(material, evidence)
        measured = measured_from_dom(snapshot)
        report = slice_report(
            material,
            snapshot=snapshot,
            origin="",
            out_dir=OUT,
            surface_dir=SURFACE,
            heights=measured["heights"] if use_measured else None,
            image_shapes=shapes,
            device_heights=measured["devices"] if use_measured else None,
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
