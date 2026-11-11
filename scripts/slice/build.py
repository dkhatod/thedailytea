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
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.composition.intent import identity, slice_report  # noqa: E402
from app.composition.intent.folding import candidate_key  # noqa: E402
from app.composition.intent.report import (  # noqa: E402
    blocking,
    image_shapes_from_evidence,
    page_costs_from_dom,
    shape_evidence_from_dom,
)
from app.composition.intent.terms import asset_identity  # noqa: E402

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


def _plan_geometry(drawn: Mapping[str, Any]) -> dict[str, Any] | None:
    """The geometry that drew this DOM, or None when the plan on disk is not the one it names.

    A page height is evidence for the box it was drawn in. The DOM names the plan it came from
    (`plan_path`, `plan_sha256`); if that file no longer hashes to the recorded digest, the
    geometry is unknown and its pages are not offered as evidence for a fold.
    """
    named = str(drawn.get("plan_path") or "")
    path = ROOT / named.lstrip("/")
    if not named or not path.is_file():
        return None
    if hashlib.sha256(path.read_bytes()).hexdigest() != drawn.get("plan_sha256"):
        return None
    return json.loads(path.read_text()).get("geometry")


def measured_from_dom(snapshot: str) -> dict[str, dict]:
    """What the previous pass's DOM snapshots measured, per shape: the re-measure half.

    Four numbers come from one walk: each source block's height, what each display repeat
    costs the page it prints on, what the page's own words (kicker, head, deck, byline, jump)
    cost, and what each whole page drew. The first two feed the plan on the `--measured`
    channel block heights already use; the third is a *reserve*, which stays authored and is
    checked by the render; the fourth is keyed by `folding.candidate_key`, because a height
    belongs to the blocks a page held and the box it was drawn in, never to a folio.
    """
    heights: dict[str, dict[int, float]] = {}
    devices: dict[str, dict[str, float]] = {}
    furniture: dict[str, dict[str, float]] = {}
    pages: dict[str, dict[str, float]] = {}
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
        geometry = _plan_geometry(drawn)
        if geometry:
            for page in drawn.get("pages") or ():
                if page.get("height") is None:
                    continue
                held = [row["block"] for row in page.get("blocks") or ()]
                key = candidate_key(held, geometry)
                pages.setdefault(shape, {})[key] = float(page["height"])
    return {"heights": heights, "devices": devices, "furniture": furniture, "pages": pages}


#: The normalisation's own answers, not its source: a patched helper or constant changes these even
#: when no file changed, and hashing only `asset_identity` (a wrapper over `identity_of`) missed
#: every edit to the rule it wraps. Covers host case, path case, a resize token, a resize
#: parameter, an identity-bearing query, an encoded separator, the provider wrapper and a bare name.
IDENTITY_VECTOR = (
    "https://CDN.Example/Art.png?w=800&id=1",
    "https://cdn.example/art.png?id=1",
    "https://cdn.example/a/w_1456/b-1100x100.png",
    "https://cdn.example/p%2fq.png",
    "https://substackcdn.com/image/fetch/w_1456/https%3A%2F%2Fcdn.example%2Fx.png",
    "cover.jpg",
)


def _identity_derivation() -> str:
    """What this pass's picture identities were derived from: the whole rule, not a wrapper.

    `image-shapes.json` is keyed by `asset_identity`. If the rule behind that key changes - the
    case-only, query or encoded-delimiter decisions of ADR-0075 amendment 03 - an old cache
    silently answers for keys that now mean something else. Measured once: a cache written before
    that change lost a banner's shape, the advertisement printed, and `image-heavy` went 14 -> 17.

    So the derivation is the identity module's own source, the schema, and what the normalisation
    answers for a fixed vector of URLs: a change to a helper, a constant or the file invalidates
    the store. A mismatch discards the cache instead of merging it; a stale record is not evidence.
    """
    digest = hashlib.sha256(inspect.getsource(identity).encode())
    digest.update(str(IDENTITY_SCHEMA).encode())
    for url in IDENTITY_VECTOR:
        found = identity.identity_of(url)
        digest.update(f"{found.asset}\0{found.why}".encode())
    return digest.hexdigest()[:16]


@dataclass(frozen=True)
class Shapes:
    """The shape evidence this pass will use, and what it is worth.

    `searched` names the sources that were read; `missing` is every picture in the material with no
    measured shape. A missing shape is not a small loss: a picture excluded during the pass that
    drew it is absent from that pass's DOM, so its shape cannot be recovered from it. The record
    says so, and says a render pass is needed, instead of claiming a re-derivation it did not do.
    """

    evidence: dict[str, list[int]]
    refused: str | None
    searched: tuple[str, ...]
    missing: tuple[str, ...]

    @property
    def verified(self) -> bool:
        """Is every picture in the material measured? Only then is the store evidence."""
        return not self.missing


def picture_shapes(material: Mapping[str, Any], snapshot: str) -> Shapes:
    """The cached shapes, what this pass's DOMs add, and every picture neither can measure."""
    store = OUT / snapshot / "image-shapes.json"
    evidence, refused = _load_evidence(store)
    searched = tuple(
        name
        for name in ("dom-1440.json", "dom-390.json")
        if (OUT / snapshot / name).exists()
    )
    for name in searched:
        evidence.update(shape_evidence_from_dom(json.loads((OUT / snapshot / name).read_text())))
    wanted = {
        asset_identity(str(block["url"]))
        for envelope in material.get("items") or ()
        for block in envelope.get("body") or ()
        if block.get("kind") == "image" and block.get("url")
    }
    return Shapes(evidence, refused, searched, tuple(sorted(wanted - set(evidence))))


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
        found = picture_shapes(material, snapshot)
        if found.refused:
            print(
                f"{snapshot}: image-shapes cache refused ({found.refused}); searched "
                f"{', '.join(found.searched) or 'no DOM snapshot'} for the pictures they drew"
            )
        if found.missing:
            print(
                f"{snapshot}: shape evidence incomplete: {len(found.missing)} picture(s) have no "
                f"measured shape ({', '.join(found.missing)}); a render pass that prints every "
                "picture is required before their shapes are known"
            )
        if found.evidence:
            store.parent.mkdir(parents=True, exist_ok=True)
            store.write_text(
                json.dumps(
                    {
                        "derivation": _identity_derivation(),
                        "verified": found.verified,
                        "missing": list(found.missing),
                        "searched": list(found.searched),
                        "shapes": found.evidence,
                    },
                    indent=2,
                    sort_keys=True,
                )
                + "\n"
            )
        shapes = image_shapes_from_evidence(material, found.evidence)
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
            rendered_pages=measured["pages"] if use_measured else None,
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
