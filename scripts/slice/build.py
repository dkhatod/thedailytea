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
    image-shapes.json  the intrinsic size of every picture in the material, and the reason for
                     each one that could not be measured (`--shapes-check` gates it)

and prints the counts. Exit code is non-zero if any finding is not empty.

Two flags serve the **shape pass** (`scripts/slice/measure-shapes.mjs`), and one commands the
freeze. They exist so the store, its keys and the derivation it is refusable under have one author
— this module — and the browser script only measures:

    --shapes-plan <snapshot>    the work order: every picture URL the material carries, with its
                                identity, the derivation and the column width, as JSON
    --shapes-record <snapshot>  read `{"measured": {url: [w, h]}, "failed": {url: why}}` from
                                stdin and write `image-shapes.json`; prints the store's verdict
    --shapes-check <snapshot>…  the freeze gate: exit 1 while any picture has no measured shape

`--shapes-plan` and `--shapes-record` accept `--material <path>` in place of a snapshot name.
"""

from __future__ import annotations

import hashlib
import inspect
import json
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.composition.intent import identity, slice_report  # noqa: E402
from app.composition.intent.folding import (  # noqa: E402
    PageIdentity,
    candidate_key,
    stated_pages,
)
from app.composition.intent.geometry import box  # noqa: E402
from app.composition.intent.pagination import Fitted, PageFit  # noqa: E402
from app.composition.intent.report import (  # noqa: E402
    blocking,
    image_shapes_from_evidence,
    page_costs_from_dom,
    shape_evidence_from_dom,
)
from app.composition.intent.terms import Finding, Reason, asset_identity  # noqa: E402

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


def _named_plan(drawn: Mapping[str, Any]) -> dict[str, Any] | None:
    """The plan this DOM was drawn from, or None when the file no longer hashes to its digest.

    A page height is evidence for the page it measured, in the box it was drawn in. The DOM names
    the plan it came from (`plan_path`, `plan_sha256`); if that file no longer hashes to the
    recorded digest, neither the geometry nor the material is this DOM's, and its pages are not
    offered as evidence for a fold.
    """
    named = str(drawn.get("plan_path") or "")
    path = ROOT / named.lstrip("/")
    if not named or not path.is_file():
        return None
    if hashlib.sha256(path.read_bytes()).hexdigest() != drawn.get("plan_sha256"):
        return None
    return json.loads(path.read_text())


def _lead_body(plan: Mapping[str, Any], material: Mapping[str, Any]) -> Sequence[Mapping[str, Any]]:
    """The blocks the plan's pages are cut from: the lead item's body, in source order.

    The plan names its lead (`lead.item`), so this reads the material the way the consumer did
    instead of guessing which item leads. Block numbers are indices into this list.
    """
    lead = str((plan.get("lead") or {}).get("item") or "")
    for envelope in material.get("items") or ():
        if str(envelope.get("id")) == lead:
            return list(envelope.get("body") or ())
    raise SystemExit(f"the plan names lead item {lead!r}, which this material does not carry")


def _plan_rows(page: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    """The body rows the plan page draws, in the order it placed them."""
    return [
        row
        for region in page.get("regions") or ()
        for row in (region.get("blocks") or {}).get("body") or ()
    ]


def _plan_repeats(page: Mapping[str, Any]) -> tuple[tuple[str, float], ...]:
    """The display repeats this plan page carries, by name.

    The plan states a repeat where it prints: a pull quote is the lead region's `pull_quote` text,
    and a number-with-clause is a `stat` region of its own. `Fitted.repeats` carries a cost as
    well; the identity binds the name only, so the cost is not invented here.
    """
    names: list[str] = []
    for region in page.get("regions") or ():
        if str(region.get("role")) == "stat":
            names.append("figure")
        elif region.get("pull_quote"):
            names.append("pull_quote")
    return tuple((name, 0.0) for name in names)


def plan_fit(plan: Mapping[str, Any]) -> PageFit:
    """The plan's pages as the paginator's own record, so the fold can state them again.

    This rebuilds the `PageFit` the plan was cut from out of what the plan draws: the blocks each
    page holds, the display repeats it carries, and the two halves of every continued paragraph —
    which are the `paragraph.continued` records the fold reads. A page whose paragraph continued
    onto the next page names the cut line, so the page's identity binds the fragment.

    One derivation and not two: `folding.stated_pages` states these pages, exactly as
    `contract.py` does before it folds. A second way of deriving an identity is how a key stops
    matching its own producer.
    """
    pages: list[Fitted] = []
    halves: dict[int, dict[int, tuple[int, int]]] = {}
    for page in plan.get("pages") or ():
        rows = _plan_rows(page)
        number = int(page["number"])
        reason = page.get("reason") or {}
        pages.append(
            Fitted(
                number=number,
                blocks=tuple(int(row["block"]) for row in rows),
                used_px=float(page.get("used_px") or 0.0),
                overflow_px=float(page.get("overflow_px") or 0.0),
                reason=Reason(
                    str(reason.get("kind") or "page"),
                    str(reason.get("code") or "page.unknown"),
                    dict(reason.get("params") or {}),
                ),
                repeats=_plan_repeats(page),
            )
        )
        for row in rows:
            part = row.get("part") or {}
            if not part:
                continue
            block = int(row["block"])
            halves.setdefault(block, {})[int(part["index"])] = (
                number,
                int(part.get("split_after_lines") or 0),
            )
    findings = tuple(
        Finding(
            "paragraph.continued",
            {
                "block": block,
                "from_page": sides[1][0],
                "to_page": sides[2][0],
                "split_after_lines": sides[1][1],
            },
        )
        for block, sides in halves.items()
        if {1, 2} <= set(sides)
    )
    return PageFit(tuple(pages), findings)


def plan_identities(
    plan: Mapping[str, Any], material: Mapping[str, Any], shape: str
) -> dict[int, PageIdentity]:
    """One identity per plan page: what that page prints, as the fold stated it before folding.

    Keyed by page number and derived from the plan the DOM names, so a rendered height can be
    filed under the page it measured. The box is the plan's geometry for this shape: a plan drawn
    under another box does not state these pages, so {} says that instead of borrowing today's
    box. Nothing is substituted when a fact is absent: a page the plan shows no block for is
    stated with the blocks it does show, and every bound field comes from the plan.
    """
    page_box = box(shape)
    if (plan.get("geometry") or {}) != page_box.as_dict():
        return {}
    return stated_pages(
        plan_fit(plan),
        body=_lead_body(plan, material),
        starts=frozenset(int(row["start"]) for row in plan.get("segments") or () if "start" in row),
        box=page_box,
    )


def _page_holding(stated: Mapping[int, PageIdentity], blocks: Sequence[int]) -> PageIdentity | None:
    """The plan page that holds these blocks: the page this height measured.

    Matched on the material, never on the folio: the plan numbers its pages after the fold, and a
    height belongs to the blocks a page held. Two plan pages holding the same blocks are not one
    identity — the height could be either — so neither is claimed for it.
    """
    wanted = sorted({int(block) for block in blocks})
    found = [
        identity
        for identity in stated.values()
        if sorted({block for block, _digest in identity.blocks}) == wanted
    ]
    return found[0] if len(found) == 1 else None


def measured_from_dom(snapshot: str, material: Mapping[str, Any]) -> dict[str, dict]:
    """What the previous pass's DOM snapshots measured, per shape: the re-measure half.

    Four numbers come from one walk: each source block's height, what each display repeat
    costs the page it prints on, what the page's own words (kicker, head, deck, byline, jump)
    cost, and what each whole page drew. The first two feed the plan on the `--measured`
    channel block heights already use; the third is a *reserve*, which stays authored and is
    checked by the render; the fourth is keyed by `folding.candidate_key` over the identity of the
    plan page that holds the page's blocks, because a height belongs to what a page prints and the
    box it was drawn in, never to a folio.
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
        plan = _named_plan(drawn)
        if plan is None:
            continue
        # The producer's end of the seam. The identity of a page is stated from the plan, and the
        # height comes from the page the browser drew for it: a fold may then look up the
        # candidate `earn_pages` computes, because both ends hash one `PageIdentity`.
        stated = plan_identities(plan, material, shape)
        for page in drawn.get("pages") or ():
            if page.get("height") is None:
                continue
            held = [row["block"] for row in page.get("blocks") or ()]
            identity = _page_holding(stated, held)
            if identity is None:
                continue
            pages.setdefault(shape, {})[candidate_key(identity)] = float(page["height"])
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

    `image-shapes.json` is keyed by source URL and its shapes are collapsed onto
    `asset_identity` for the plan. If the rule behind that key changes - the case-only, query or
    encoded-delimiter decisions of ADR-0075 amendment 03 - a stored shape silently answers a
    question that now means something else. Measured once: a cache written before that change lost
    a banner's shape, the advertisement printed, and `image-heavy` went 14 -> 17.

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
    """What the store and this pass's DOMs say about the material's pictures.

    `urls` is the per-source-URL truth, which is also the store's own key: a picture was measured
    or it was not, and it never inherits another picture's size. `evidence` is the same fact
    collapsed onto `asset_identity`, because that is the key the plan asks by; `conflicts` names
    the identities that two different pictures share with two different sizes, where a collapse
    would have to invent one.

    `refused` is why the stored shapes were not read, and `searched` names the DOM snapshots this
    pass added. A missing shape is not a small loss: a picture the plan excluded is absent from
    the DOM of the pass that excluded it, so the page cannot report its size.
    """

    urls: dict[str, list[int]]
    evidence: dict[str, list[int]]
    conflicts: tuple[str, ...]
    refused: str | None
    searched: tuple[str, ...]


def shape_targets(material: Mapping[str, Any]) -> tuple[str, ...]:
    """Every picture URL this material carries, in source order, once.

    Every one of them, including the pictures the plan excludes: a plan that excludes a picture
    never draws it, so the page's DOM cannot report its size, and a picture with no shape is a
    picture the sponsor rule cannot recognise.

    Keyed by the source URL, not by the collapsed identity. Completeness is a claim about what was
    *measured*, and identity is a lossy view of it: `?w=cat` and `?w=dog` land on one identity
    because a resize parameter is dropped by name, so an identity-keyed claim lets one picture
    answer for another. A picture whose own URL was never measured is unmeasured, whatever else
    happens to share its identity.
    """
    seen: dict[str, None] = {}
    for envelope in material.get("items") or ():
        for block in envelope.get("body") or ():
            if block.get("kind") == "image" and block.get("url"):
                seen.setdefault(str(block["url"]), None)
    return tuple(seen)


def _identity_evidence(
    shapes: Mapping[str, Sequence[int]],
) -> tuple[dict[str, list[int]], tuple[str, ...]]:
    """Collapse per-URL shapes onto the identities the plan asks by, refusing to guess.

    Two URLs can share one identity. Equal sizes are one picture under two addresses, and the
    collapse is *proved* by the measurement. Different sizes are two pictures wearing one key: the
    plan cannot say which one it means, so neither may borrow the other's dimensions and the
    identity is named instead — uncertainty preserves, and a borrowed size is worse than none.
    """
    by_identity: dict[str, list[int]] = {}
    conflicts: set[str] = set()
    for url, size in shapes.items():
        if len(size) != 2:
            continue
        key = asset_identity(url)
        found = [int(size[0]), int(size[1])]
        if key in by_identity and by_identity[key] != found:
            conflicts.add(key)
            continue
        by_identity.setdefault(key, found)
    evidence = {key: size for key, size in by_identity.items() if key not in conflicts}
    return evidence, tuple(sorted(conflicts))


def _completeness(
    material: Mapping[str, Any], shapes: Mapping[str, Sequence[int]], reasons: Mapping[str, str]
) -> dict[str, Any]:
    """What a store cannot say about this material. One rule, read by the writer and the check."""
    targets = shape_targets(material)
    missing = [url for url in targets if url not in shapes]
    evidence, conflicts = _identity_evidence(shapes)
    return {
        "pictures": len(targets),
        "missing": missing,
        "unmeasured": {url: str(reasons.get(url) or NO_SOURCE) for url in missing},
        "evidence": evidence,
        "conflicts": conflicts,
    }


def _report_verdict(snapshot: str, verdict: Mapping[str, Any]) -> None:
    """Say, once, what is missing and what cannot be attributed — named and counted."""
    missing: list[str] = list(verdict["missing"])
    conflicts: tuple[str, ...] = tuple(verdict["conflicts"])
    pictures: int = int(verdict["pictures"])
    if missing:
        print(
            f"{snapshot}: shape evidence incomplete: {len(missing)} of {pictures} picture(s) have "
            "no measured shape. The store is not verified and the sponsor rule cannot recognise "
            f"them. Run `node scripts/slice/measure-shapes.mjs {snapshot}`."
        )
        for url in missing:
            print(f"  unmeasured  {url}  {verdict['unmeasured'][url]}")
    if conflicts:
        print(
            f"{snapshot}: {len(conflicts)} identity(ies) carry two different measured shapes; the "
            "plan cannot be told which picture it means, so neither is used:"
        )
        for key in conflicts:
            print(f"  conflict    {key}")
    print(
        f"{snapshot}: {pictures} picture(s) in the material, {pictures - len(missing)} measured, "
        f"{len(missing)} unmeasured, {len(conflicts)} ambiguous; "
        f"verified={not missing and not conflicts}"
    )


def _kept_shapes(stored: Stored, targets: Sequence[str]) -> dict[str, list[int]]:
    """The stored shapes that speak for these source URLs, as two positive integers.

    One rule for three readers — the build, the shape pass's writer and the freeze gate — because a
    store holding a `0x0` or a one-number pair must be judged the same way wherever it is read.
    """
    wanted = set(targets)
    return {
        url: [int(size[0]), int(size[1])]
        for url, size in stored.shapes.items()
        if url in wanted and len(size) == 2 and int(size[0]) > 0 and int(size[1]) > 0
    }


def picture_shapes(material: Mapping[str, Any], snapshot: str) -> Shapes:
    """The cached shapes plus what this pass's DOMs add, per source URL.

    A DOM shape arrives keyed by identity (`report.shape_evidence_from_dom`), so it can be given
    to a source URL only when that identity belongs to exactly one URL in this material. When two
    URLs share it, the snapshot cannot say which picture it drew, and a borrowed size would let a
    picture answer for another.
    """
    store = OUT / snapshot / "image-shapes.json"
    stored = _read_store(store)
    targets = shape_targets(material)
    urls = _kept_shapes(stored, targets)
    searched = tuple(
        name for name in ("dom-1440.json", "dom-390.json") if (OUT / snapshot / name).exists()
    )
    drawn: dict[str, list[int]] = {}
    for name in searched:
        drawn.update(shape_evidence_from_dom(json.loads((OUT / snapshot / name).read_text())))
    carriers: dict[str, int] = {}
    for url in targets:
        carriers[asset_identity(url)] = carriers.get(asset_identity(url), 0) + 1
    for url in targets:
        key = asset_identity(url)
        size = drawn.get(key)
        if url not in urls and size and len(size) == 2 and carriers.get(key) == 1:
            urls[url] = [int(size[0]), int(size[1])]
    evidence, conflicts = _identity_evidence(urls)
    return Shapes(urls, evidence, conflicts, stored.refused, searched)


#: The reason recorded for a picture no source measured at all. Named, because a picture that
#: drops out of the store without one is the silent omission this pass exists to prevent.
NO_SOURCE = "no source measured it"


@dataclass(frozen=True)
class Stored:
    """What `image-shapes.json` holds: the shapes, why the rest have none, and any refusal."""

    shapes: dict[str, list[int]]
    reasons: dict[str, str]
    refused: str | None


def _read_store(store: Path) -> Stored:
    """Read the store, refusing one written under another derivation.

    A refused store contributes neither shapes nor reasons: it speaks for keys that now mean
    something else, and a measured size is evidence while a refusal to load is not.
    """
    if not store.exists():
        return Stored({}, {}, None)
    try:
        payload = json.loads(store.read_text())
    except json.JSONDecodeError:
        return Stored({}, {}, "unreadable")
    if not isinstance(payload, dict) or "shapes" not in payload:
        return Stored({}, {}, "unversioned")
    if payload.get("derivation") != _identity_derivation():
        return Stored({}, {}, "another derivation")
    shapes = payload.get("shapes")
    reasons = payload.get("unmeasured")
    return Stored(
        shapes if isinstance(shapes, dict) else {},
        {str(key): str(why) for key, why in (reasons if isinstance(reasons, dict) else {}).items()},
        None,
    )


def _load_evidence(store: Path) -> tuple[dict[str, list[int]], str | None]:
    """The shapes alone, for callers that do not read the reasons."""
    found = _read_store(store)
    return found.shapes, found.refused


def shape_work(material: Mapping[str, Any], snapshot: str) -> dict[str, Any]:
    """The work order for the shape pass: what to measure, and under what rules.

    Handed to `scripts/slice/measure-shapes.mjs`, so the script re-types neither the key (a source
    URL, with its identity for the human reading the output) nor the derivation (this module's
    own) nor the column width (the page box's). Returns plain JSON-able data, because it crosses a
    process boundary.
    """
    return {
        "snapshot": snapshot,
        "store": str(OUT / snapshot / "image-shapes.json"),
        "derivation": _identity_derivation(),
        "width": box("a4").content_w,
        "pictures": [
            {"url": url, "identity": asset_identity(url)} for url in shape_targets(material)
        ],
    }


def record_shapes(
    snapshot: str,
    material: Mapping[str, Any],
    *,
    measured: Mapping[str, Sequence[int]],
    failed: Mapping[str, str],
    searched: Sequence[str],
    announce: bool = True,
) -> dict[str, Any]:
    """Write `image-shapes.json`: every picture it measured, and why the rest have no shape.

    `measured` and `failed` are keyed by **source URL**, the unit completeness is claimed in: a
    picture is measured or it is not, and it never answers with another picture's dimensions.

    One writer for the store, called by the shape pass and by every build that merges a DOM into
    it. That matters for the pictures the browser could not load: the reason is recorded, not
    dropped, and a later writer with no reason of its own carries the stored one forward instead of
    erasing the only explanation a reader would get. A failed *fetch* does not erase a shape this
    store already measured — the shape is a fact about the asset, the failure a fact about one
    request — so the next write starts from the store, never from the measurements alone.
    `verified` is then one rule: every source picture measured, and no identity carrying two
    different sizes.

    Shapes are `[naturalWidth, naturalHeight]`, the intrinsic size the browser reports: the
    portrait/landscape fact must not depend on how a page laid the picture out. A consumer turns
    that into a height at its own column width (`content_w * h / w`).
    """
    targets = shape_targets(material)
    store = OUT / snapshot / "image-shapes.json"
    summary: dict[str, Any] = {
        "snapshot": snapshot,
        "store": str(store),
        "derivation": _identity_derivation(),
        "searched": list(searched),
    }
    if not targets:
        if announce:
            print(f"{snapshot}: no pictures in the material; nothing to measure")
        return {
            **summary,
            "verified": True,
            "pictures": 0,
            "measured_count": 0,
            "unmeasured_count": 0,
            "missing": [],
            "conflicts": [],
        }

    previous = _read_store(store)
    wanted = set(targets)
    shapes = _kept_shapes(previous, targets)
    refused_load: dict[str, str] = {}
    for url, size in measured.items():
        if len(size) != 2 or int(size[0]) <= 0 or int(size[1]) <= 0:
            # An image that fires `load` with a zero size is a broken asset, not a 0x0 picture.
            refused_load[url] = "loaded with no intrinsic size"
            continue
        if url in wanted:
            shapes[url] = [int(size[0]), int(size[1])]
    verdict = _completeness(material, shapes, {**previous.reasons, **failed, **refused_load})
    verified = not verdict["missing"] and not verdict["conflicts"]
    written = {
        "derivation": _identity_derivation(),
        "verified": verified,
        "missing": verdict["missing"],
        "unmeasured": verdict["unmeasured"],
        "conflicts": list(verdict["conflicts"]),
        "searched": list(searched),
        "shapes": shapes,
    }
    store.parent.mkdir(parents=True, exist_ok=True)
    store.write_text(json.dumps(written, indent=2, sort_keys=True) + "\n")
    if announce:
        _report_verdict(snapshot, verdict)
    return {
        **summary,
        "verified": verified,
        "pictures": verdict["pictures"],
        "measured_count": len(shapes),
        "unmeasured_count": len(verdict["missing"]),
        "missing": list(verdict["missing"]),
        "conflicts": list(verdict["conflicts"]),
    }


def shape_check(snapshots: Sequence[str]) -> int:
    """The freeze gate: exit non-zero while a picture in any snapshot has no measured shape.

    Read-only, and it reads the *store*, not the build's print: a picture that could not be
    measured is named with the reason it carries, counted, and blocking. It exits 1 on any
    incompleteness or ambiguity, so "the freeze is blocked" is a command's exit code rather than
    a sentence in a log nobody greps.
    """
    rows: list[dict[str, Any]] = []
    for snapshot in snapshots:
        material, _origin = material_for(snapshot)
        store = OUT / snapshot / "image-shapes.json"
        stored = _read_store(store)
        targets = shape_targets(material)
        reasons = dict(stored.reasons)
        if not store.exists():
            reasons = dict.fromkeys(targets, "no shape store: run measure-shapes.mjs")
        elif stored.refused:
            reasons = dict.fromkeys(targets, f"store refused ({stored.refused})")
        shapes = _kept_shapes(stored, targets)
        verdict = _completeness(material, shapes, reasons)
        _report_verdict(snapshot, verdict)
        rows.append(
            {
                "snapshot": snapshot,
                "verified": not verdict["missing"] and not verdict["conflicts"],
                "pictures": verdict["pictures"],
                "measured_count": len(shapes),
                "unmeasured": verdict["unmeasured"],
                "conflicts": list(verdict["conflicts"]),
            }
        )
    print(json.dumps(rows, indent=2))
    return 0 if all(row["verified"] for row in rows) else 1


def _shape_request(argv: Sequence[str]) -> tuple[dict[str, Any], str]:
    """The material and the snapshot name a `--shapes-*` request names.

    A snapshot name is read the way the build reads it (freeze, else fixture); `--material <path>`
    measures a material file that is not bound to a snapshot, and takes its name from the path.
    """
    args = list(argv)
    if "--material" in args:
        at = args.index("--material")
        path = Path(args[at + 1])
        del args[at : at + 2]
        snapshot = path.parent.name if path.name == "material.json" else path.stem
        return json.loads(path.read_text()), snapshot
    names = [row for row in args if not row.startswith("--")]
    snapshot = names[0] if names else "synthetic"
    material, _origin = material_for(snapshot)
    return material, snapshot


def main(argv: list[str]) -> int:
    if "--shapes-plan" in argv:
        material, snapshot = _shape_request(argv)
        print(json.dumps(shape_work(material, snapshot), indent=2))
        return 0
    if "--shapes-record" in argv:
        material, snapshot = _shape_request(argv)
        payload = json.load(sys.stdin)
        # Machine channel: the shape pass prints the measurement, this prints the store's verdict.
        # One report per command, so a caller can parse either without guessing where it starts.
        summary = record_shapes(
            snapshot,
            material,
            measured=payload.get("measured") or {},
            failed=payload.get("failed") or {},
            searched=("measure-shapes",),
            announce=False,
        )
        print(json.dumps(summary, indent=2))
        return 0
    if "--shapes-check" in argv:
        # The freeze gate. Not `--check`: that one judges a plan against its DOM, and a picture
        # nobody measured is not a plan defect, it is a missing witness.
        return shape_check(
            [row for row in argv if not row.startswith("--")]
            or ["long-read", "image-heavy", "sparse", "synthetic"]
        )

    use_measured = "--measured" in argv
    check_only = "--check" in argv
    snapshots = [row for row in argv if not row.startswith("--")] or ["synthetic"]
    reports = []
    for snapshot in snapshots:
        material, origin = material_for(snapshot)
        # Picture-shape evidence is a cached artifact, not a per-pass guess: a pass that excludes
        # a picture stops drawing it, and measuring only what is drawn would lose the evidence
        # that justified the exclusion and readmit it on the next pass.
        found = picture_shapes(material, snapshot)
        if found.refused:
            print(
                f"{snapshot}: image-shapes cache refused ({found.refused}); searched "
                f"{', '.join(found.searched) or 'no DOM snapshot'} for the pictures they drew"
            )
        # The same writer the shape pass uses: what this pass's DOMs add is merged into the store
        # under one rule, and a reason recorded for a picture no page drew survives the merge.
        record_shapes(
            snapshot,
            material,
            measured=found.urls,
            failed={},
            searched=found.searched,
        )
        shapes = image_shapes_from_evidence(material, found.evidence)
        measured = measured_from_dom(snapshot, material)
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
