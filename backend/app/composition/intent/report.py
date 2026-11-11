"""Build one snapshot and report what was proved, what was not, and what is unchecked.

One responsibility: turn material into artifacts plus an honest report. The CLI
(`scripts/slice/build.py`) parses arguments and prints; this module decides.

The report separates three kinds of result, because conflating them is how a claim
outgrows its evidence:

* **plan reconciliation** — what the renderer was asked to draw;
* **DOM reconciliation** — what the browser drew, and only when the snapshot is bound
  to this plan hash and this surface hash (`ledger.dom_check`);
* **visibility** — measured by the probe and reported separately; presence in the DOM
  is not proof that a reader can see it, and neither proves reading order.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Final

from app.composition.intent import voice
from app.composition.intent.boxes import (
    page_box_findings,
    refuse_overfull,
)
from app.composition.intent.claims import continuation_cause
from app.composition.intent.contract import Contract, build_intent, check_contract, reconciled

# The reconcilers live in their own modules — a finding family each — and are imported back by
# name, so `report.furniture_findings` is the same function the report uses (TASK-DK0258).
from app.composition.intent.cue_findings import cue_findings as cue_findings
from app.composition.intent.ledger import (
    Ledger,
    dom_check,
    emission_ledger,
)
from app.composition.intent.page_findings import continuation_findings as continuation_findings
from app.composition.intent.page_findings import diagnose_overflow as diagnose_overflow
from app.composition.intent.page_findings import furniture_findings as furniture_findings
from app.composition.intent.page_findings import picture_box_findings as picture_box_findings
from app.composition.intent.plan import surface_plan
from app.composition.intent.report_dom import (
    image_shapes_from_evidence as image_shapes_from_evidence,
)
from app.composition.intent.report_dom import page_costs_from_dom as page_costs_from_dom
from app.composition.intent.report_dom import shape_evidence_from_dom as shape_evidence_from_dom

SURFACE_FILES: tuple[str, ...] = ("index.html", "stance.css", "slice.css", "slice.js")

#: The authored reserve and the measured chrome may differ by this much and still be the same
#: number: a rounding of the page's own boxes. More than this means the reserve is wrong, and a
#: reserve that is wrong in the short direction prints a page taller than its box.
RECORDED_CODES: Final[frozenset[str]] = frozenset(
    {
        "pagination.picture-deferred",
        "pagination.picture-shrunk",
        "pagination.picture-below-floor",
        # A picture that could not print where it belongs and let rows follow it, named with the
        # picture and the page those rows printed on (DK0284). A stated move, not a defect.
        "pagination.picture-passed",
        "device.withheld-for-space",
        "page.furniture-reserve-long",
        "pagination.front-short",
        "pagination.short-page",
        "page.short-for-material",
        "page.empty",
        "page.folded",
        "page.unbalanced",
        "page.thin.accidental",
        "page.thin.by-design",
        "page.orphan-opener",
        "segment.held",
        "close.spent",
        "picture.identity-uncertain",
    }
)


def blocking(findings: Sequence[str]) -> list[str]:
    """The findings that mean the artifact is wrong. `dom-1440/ledger.count` blocks."""
    return [code for code in findings if code.rsplit("/", 1)[-1] not in RECORDED_CODES]


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>The Daily Tea — S1 slice · {snapshot}</title>
<link rel="icon" href="data:,">
<meta http-equiv="refresh" content="0; url={surface}">
</head>
<body>
<p>Drawing <code>{plans}</code> with <a href="{surface}">the S1 slice surface</a>.</p>
<p>Serve the repo root so absolute paths resolve:
<code>python3 -m http.server 9411 --bind 127.0.0.1</code>.</p>
</body>
</html>
"""


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def surface_revision(surface_dir: Path) -> str:
    """One hash for the renderer, in a fixed file order. The probe computes the same."""
    parts = [(name, (surface_dir / name).read_bytes()) for name in SURFACE_FILES]
    digest = hashlib.sha256()
    for name, data in parts:
        digest.update(name.encode())
        digest.update(b"\0")
        digest.update(data)
    return digest.hexdigest()


def _shape_of(name: str) -> str:
    """Which format a DOM snapshot was drawn at: 390 is the phone plan. One home for the rule."""
    return "phone" if "390" in name else "a4"


def _counts(
    contract: Contract, ledger: Ledger, plan: Mapping[str, Any], material: Mapping[str, Any]
) -> dict[str, Any]:
    rows = [
        block
        for page in plan["pages"]
        for region in page.get("regions", ())
        for block in region.get("blocks", {}).get("body", ())
    ]
    text_rows = [row for row in rows if row["kind"] not in ("image", "unsupported")]
    return {
        "pages": [(page.number, page.role) for page in contract.pages],
        "blocks_in_source": sum(1 for row in ledger.reading if row.kind != "image"),
        "blocks_printed": len(text_rows),
        "pictures_occurrences": [row.occurrence for row in ledger.pictures],
        "pictures_drawn": [row.get("occurrence") for row in rows if row["kind"] == "image"],
        "repeats": [repeat.device for repeat in ledger.repeats],
        "omissions": [row.item for row in ledger.omissions],
        "excluded_blocks": len(ledger.excluded),
        "accounting": {kind: dict(row) for kind, row in contract.accounting.items()},
        "boundaries": [
            {"kind": row.kind, "start": row.start, "end": row.end, "code": row.evidence.code}
            for row in contract.segmentation.segments
        ],
        "unresolved_boundaries": [gap.as_dict() for gap in contract.unresolved],
        "unsupported": [row.kind for row in ledger.unresolved],
        "figure": contract.devices["figure"].reason.as_dict(),
        # The devices, and their reasons. The continuation verdict is not a device: it is a
        # statement about the pages, so it is measured from their own reasons below.
        "devices": {
            name: f"{device.reason.code}" + ("" if device.used else " (withheld)")
            for name, device in contract.devices.items()
        },
        "continuation": continuation_cause(plan["pages"]),
        "material_items": len(material.get("items") or ()),
    }


def slice_report(
    material: Mapping[str, Any],
    *,
    snapshot: str,
    origin: str,
    out_dir: Path,
    surface_dir: Path,
    shapes: tuple[str, ...] = ("a4", "phone"),
    heights: Mapping[str, Mapping[int, float]] | None = None,
    image_shapes: Mapping[str, Mapping[int, tuple[int, int]]]
    | Mapping[int, tuple[int, int]]
    | None = None,
    device_heights: Mapping[str, Mapping[str, float]] | None = None,
    rendered_pages: Mapping[str, Mapping[str, float]] | None = None,
    reconcile_dom: bool = True,
    write: bool = True,
) -> dict[str, Any]:
    """Write the artifacts and return what is measured, unchecked, and unproven.

    `heights` is per shape (`{"a4": {block: px}, "phone": {...}}`): the measured pass.
    Without it, the paginator's deterministic estimate stands and the report says so.
    `rendered_pages` is the same pass's whole-page re-measure, keyed by `folding.candidate_key`
    from the DOM: a fold is decided on the page the browser drew, not on two planned sums.
    """
    measured = heights or {}
    schedules = voice.plan_shapes(material, shapes)
    contracts = {
        shape: build_intent(
            material,
            shape=shape,
            sequence=schedules[shape],
            heights=measured.get(shape) or None,
            image_shapes=image_shapes,
            device_heights=(device_heights or {}).get(shape) or None,
            # Both measurement channels come from one pass: a plan built from estimates is not
            # informed by a render.
            rendered_pages=(rendered_pages or {}).get(shape) if measured.get(shape) else None,
        )
        for shape in shapes
    }
    contract = contracts["a4"]
    ledger = emission_ledger(contract)
    target = out_dir / snapshot
    if write:
        target.mkdir(parents=True, exist_ok=True)

    plans = {shape: surface_plan(contracts[shape], shape=shape) for shape in shapes}
    # The writer refuses before it writes: a plan some page of which says it is taller than its
    # room stops the build here, naming the page, its role and the number (TASK-DK0321 review).
    for plan in plans.values():
        refuse_overfull(plan)
    # One ledger per shape: a display repeat prints only where the page made room for it, so
    # the format decides whether a repeat is used at all. One ledger for two plans was a
    # second author for a decision the plan already made.
    ledgers = {shape: emission_ledger(contracts[shape]) for shape in shapes}
    # An edition may print several items (`TASK-DK0291`), and a block number is per item: one
    # ledger for the lead cannot account for a story printed after it. One file per item, each
    # saying which item it is, so the accounting compares like with like (`TASK-DK0301`).
    item_ledgers = {
        (shape, item): emission_ledger(contracts[shape], item)
        for shape in shapes
        for item in sorted({page.item for page in contracts[shape].pages if page.item})
    }
    findings = [finding.code for finding in check_contract(contract, material)]
    # A picture that printed because nothing could prove it a repeat is a recorded decision, not a
    # way the page failed: `picture.identity-uncertain` is in `RECORDED_CODES`, so the gate stays
    # green with the record present — and the count says how often uncertainty let one stay.
    findings.extend(
        f"{shape}/{row.code}"
        for shape, built in contracts.items()
        for row in built.identity_uncertain
    )
    plan_text = {}
    for shape, plan in plans.items():
        text = json.dumps(plan, indent=2) + "\n"
        plan_text[shape] = text
        if write:
            (target / f"plan-{shape}.json").write_text(text)
        findings.extend(
            f"{shape}/{finding.code}" for finding in reconciled(contracts[shape], plan=plan)
        )

    if write:
        (target / "contract.json").write_text(json.dumps(contract.as_dict(), indent=2) + "\n")
        for shape, built in contracts.items():
            (target / f"contract-{shape}.json").write_text(
                json.dumps(built.as_dict(), indent=2) + "\n"
            )
        (target / "ledger.json").write_text(json.dumps(ledger.as_dict(), indent=2) + "\n")
        # One ledger per shape, on disk, because a record that compares the phone's plan with the
        # a4's ledger is claiming a fact about a file it never read. The facts here *are* the same
        # for both shapes on this material, and a reader may verify that against these files
        # instead of taking the four records that happen to close as the proof.
        for name, built_ledger in ledgers.items():
            (target / f"ledger-{name}.json").write_text(
                json.dumps(built_ledger.as_dict(), indent=2) + "\n"
            )
        for (name, item), built_ledger in item_ledgers.items():
            (target / f"ledger-{name}-{item}.json").write_text(
                json.dumps(built_ledger.as_dict(), indent=2) + "\n"
            )
    plans_path = f"{origin}/harness-local/slice/out/{snapshot}"
    if write:
        (target / "index.html").write_text(
            PAGE.format(
                snapshot=snapshot,
                plans=f"/harness-local/slice/out/{snapshot}",
                surface=f"/scripts/slice/surface/index.html?plans=/harness-local/slice/out/{snapshot}",
            )
        )

    surface_sha = surface_revision(surface_dir)
    dom: dict[str, Any] = {"status": "not checked", "note": "", "files": {}, "visibility": {}}
    snapshots = sorted(target.glob("dom-*.json"))
    if not reconcile_dom:
        dom["note"] = (
            "DOM reconciliation was not requested; the plan was checked, the page was not."
        )
    elif not snapshots:
        dom["status"] = "not present"
        dom["note"] = (
            "No DOM snapshot: run scripts/slice/probe-dom.mjs against this plan. "
            "The plan was checked; the drawn page was not."
        )
    else:
        checked = 0
        for path in snapshots:
            drawn = json.loads(path.read_text())
            shape = _shape_of(path.name)
            status, dom_findings = dom_check(
                ledgers[shape],
                drawn,
                plan_sha256=sha256(plan_text[shape].encode()),
                surface_sha256=surface_sha,
            )
            dom["files"][path.name] = {"status": status, "findings": len(dom_findings)}
            if status == "current":
                checked += 1
                findings.extend(f"{path.stem}/{finding.code}" for finding in dom_findings)
                # The drawn box of every picture against the box the plan declared. Measured
                # in the browser: the plan cannot prove its own height.
                findings.extend(
                    f"{path.stem}/{finding.code}"
                    for finding in picture_box_findings(plans[shape], drawn)
                )
                # A page that ends mid-story prints where the story continues. The plan states
                # the cue; only the drawn page can show that it was printed.
                findings.extend(
                    f"{path.stem}/{finding.code}" for finding in cue_findings(plans[shape], drawn)
                )
                # A paragraph on two pages: recorded, and readable on both. "Two lines each side"
                # is read from the drawn page, because it is a fact about the render.
                findings.extend(
                    f"{path.stem}/{finding.code}"
                    for finding in continuation_findings(plans[shape], drawn)
                )
            dom["visibility"][path.name] = drawn.get("visibility", {})
            # Measured page height against the defined page box. A page that does not fit is
            # recorded here, with the cause this slice can name: page furniture (a repeat or a
            # stat landing on the page) was not reserved when the page was filled.
            page_box = contracts[shape].box
            if page_box is not None:
                measured_pages = []
                for index, entry in enumerate(drawn.get("pages") or ()):
                    height = entry.get("height") if entry.get("height") is not None else None
                    role = entry.get("role")
                    page_boxes = [
                        page for page in contracts[shape].pages if page.number == index + 1
                    ]
                    used = page_boxes[0].used_px if page_boxes else None
                    repeats = [name for name, _px in page_boxes[0].repeats] if page_boxes else []
                    measured_pages.append(
                        {
                            "number": index + 1,
                            "role": role,
                            "height_px": height,
                            "scroll_px": entry.get("scroll_height"),
                            "box_px": round(page_box.page_h, 1),
                            "used_px": used,
                            "repeats": repeats,
                        }
                    )
                dom.setdefault("measured_pages", {})[path.name] = measured_pages
                # The page against its box. Only a bound snapshot is evidence, so this runs
                # where the ledger runs.
                over = page_box_findings(plans[shape], drawn)
                findings.extend(f"{path.stem}/{finding.code}" for finding in over)
                if over:
                    dom.setdefault("overflows", []).extend(
                        {
                            "page": finding.params["page"],
                            "role": finding.params["role"],
                            "height_px": finding.params["rendered_px"],
                            "page_h": finding.params["box_px"],
                            "over_px": finding.params["over_px"],
                            "used_px": next(
                                (
                                    row["used_px"]
                                    for row in measured_pages
                                    if row["number"] == finding.params["page"]
                                ),
                                None,
                            ),
                            "repeats": next(
                                (
                                    row["repeats"]
                                    for row in measured_pages
                                    if row["number"] == finding.params["page"]
                                ),
                                [],
                            ),
                        }
                        for finding in over
                    )
        stale = [name for name, row in dom["files"].items() if row["status"] != "current"]
        if checked:
            dom["status"] = "current" if not stale else "partly checked"
            dom["note"] = f"{checked}/{len(snapshots)} snapshots bound to this plan and surface."
        else:
            dom["status"] = "not checked"
            dom["note"] = (
                "Every DOM snapshot is stale or unbound: nothing about the drawn page is proved "
                "here. Re-run scripts/slice/probe-dom.mjs."
            )
        if stale:
            dom["note"] += f" Stale or unbound: {', '.join(stale)}."

    pagination_report = {
        shape: {
            "measured": bool(measured.get(shape)),
            "content_h": round(contracts[shape].box.content_h, 1) if contracts[shape].box else None,
            "pages": [
                {
                    "number": page.number,
                    "blocks": [row.start for row in page.ranges][:1]
                    + ([] if not page.ranges else [page.ranges[0].end - 1]),
                    "used_px": round(page.used_px, 1),
                    "overflow_px": round(page.overflow_px, 1),
                    "fits": page.fits,
                    "break": page.reason.code,
                    "params": dict(page.reason.params),
                    "shrunk": [list(row) for row in page.shrunk],
                }
                for page in contracts[shape].pages
                if page.role != "close"
            ],
            "findings": [finding.code for finding in contracts[shape].findings],
        }
        for shape in shapes
    }

    return {
        "snapshot": snapshot,
        "plans_path": plans_path,
        "ledger": _counts(contract, ledger, plans["a4"], material),
        # Named, not refused: a short block is source text and prints. The count is here so a
        # presentation decision can be taken later on evidence (owner's Q18, amended by Q21).
        "short_blocks": [row.as_dict() for row in contract.short_blocks],
        # The other half of the picture record: an occurrence whose identity could not prove it a
        # repeat prints, and the count says how often. A `picture.repeat` or a `separator.divider`
        # is an exclusion and travels in the accounting, not here.
        "identity_uncertain": {
            shape: {
                "count": len(built.identity_uncertain),
                "rows": [row.as_dict() for row in built.identity_uncertain],
            }
            for shape, built in contracts.items()
        },
        "pagination": pagination_report,
        "dom": dom,
        "findings": findings,
        "proves": [
            "plan reconciliation: emitted rows match the ledger for every source block kind",
            "traceability: declared ranges map to the frozen source (check_contract)",
        ],
        "not_proved": [
            "visibility, clipping and perceived reading order (measured separately, not proved)",
            "image load on an offline client",
        ],
    }
