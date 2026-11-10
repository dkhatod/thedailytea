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

from app.composition.intent.contract import Contract, build_intent, check_contract
from app.composition.intent.ledger import Ledger, dom_check, emission_ledger, reconcile
from app.composition.intent.plan import surface_plan
from app.composition.intent.terms import Finding, asset_identity

SURFACE_FILES: tuple[str, ...] = ("index.html", "slice.css", "slice.js")


def shape_evidence_from_dom(drawn: Mapping[str, Any]) -> dict[str, list[int]]:
    """Picture sizes by asset identity, as the browser measured them.

    Keyed by identity, not by position or block: evidence must survive a page being redrawn
    without that picture. A pass that excludes a picture stops drawing it, and a per-pass
    measurement would then lose the very evidence that justified the exclusion.
    """
    evidence: dict[str, list[int]] = {}
    for page in drawn.get("pages") or ():
        for picture in page.get("pictures") or ():
            width, height = picture.get("w"), picture.get("h")
            src = picture.get("src") or ""
            if width and height and src:
                evidence.setdefault(asset_identity(src), [int(width), int(height)])
    return evidence


def image_shapes_from_evidence(
    material: Mapping[str, Any], evidence: Mapping[str, Sequence[int]]
) -> dict[str, dict[int, tuple[int, int]]]:
    """Map the evidence onto this material's items and blocks."""
    shapes: dict[str, dict[int, tuple[int, int]]] = {}
    for envelope in material.get("items") or ():
        item_id = str(envelope.get("id") or "")
        for index, block in enumerate(envelope.get("body") or ()):
            if block.get("kind") != "image" or not block.get("url"):
                continue
            size = evidence.get(asset_identity(str(block["url"])))
            if size and len(size) == 2:
                shapes.setdefault(item_id, {})[index] = (int(size[0]), int(size[1]))
    return shapes


def image_shapes_from_dom(
    material: Mapping[str, Any], drawn: Mapping[str, Any]
) -> dict[str, dict[int, tuple[int, int]]]:
    """Natural picture sizes from a DOM snapshot, keyed by source block.

    Keyed by asset identity, not position: a page that reorders pictures must not move a size
    onto the wrong block. Only pictures the browser actually loaded (w, h > 0) count — an
    unmeasured picture is no evidence, and the divider rule must deduce nothing from it.
    """
    sizes: dict[str, tuple[int, int]] = {}
    for page in drawn.get("pages") or ():
        for picture in page.get("pictures") or ():
            width, height = picture.get("w"), picture.get("h")
            src = picture.get("src") or ""
            if width and height and src:
                sizes.setdefault(src, (int(width), int(height)))
    return image_shapes_from_evidence(material, shape_evidence_from_dom(drawn))


def page_costs_from_dom(drawn: Mapping[str, Any]) -> dict[str, Any]:
    """What the rendered pages say the page's own words cost, per role and per repeat.

    Two numbers come from one walk, because both are furniture the plan must reserve:

    * `repeats` — what a display repeat costs the page it prints on (its box, its margins and
      the row it opens), keyed by device name and maximised across pages;
    * `furniture` — the kicker, head, deck, byline and jump: the source's own words above and
      below the blocks. Maximised per role, because a reserve that is too big only leaves a
      page less full, while one that is too small prints a page taller than its box.
    """
    repeats: dict[str, float] = {}
    furniture: dict[str, float] = {}
    for page in drawn.get("pages") or ():
        for name, cost in (page.get("repeat_cost") or {}).items():
            if isinstance(cost, (int, float)) and cost > 0:
                repeats[str(name)] = max(repeats.get(str(name), 0.0), float(cost))
        role = "front" if page.get("role") == "front" else "reading"
        chrome = page.get("chrome_px")
        if isinstance(chrome, (int, float)) and chrome > 0:
            furniture[role] = max(furniture.get(role, 0.0), float(chrome))
    return {"repeats": repeats, "furniture": furniture}


#: The authored reserve and the measured chrome may differ by this much and still be the same
#: number: a rounding of the page's own boxes. More than this means the reserve is wrong, and a
#: reserve that is wrong in the short direction prints a page taller than its box.
FURNITURE_TOLERANCE_PX: Final[float] = 4.0


def furniture_findings(plan: Mapping[str, Any], drawn: Mapping[str, Any]) -> list[Finding]:
    """The page's furniture reserve against what the page actually prints.

    The reserve is authored (`geometry.furniture_front`/`furniture_reading`) and it is part of
    the page box, so it is *not* fed from a render: a witness may not write the plan, or the
    next render is judged against a plan derived from itself. The render checks it instead. A
    mismatch names the role, both numbers and the delta, and it is the reader's problem when
    the reserve is short: the page prints taller than its paper.
    """
    geometry = plan.get("geometry") or {}
    declared = {
        "front": geometry.get("furniture_front"),
        "reading": geometry.get("furniture_reading"),
    }
    measured = page_costs_from_dom(drawn)["furniture"]
    findings: list[Finding] = []
    for role, value in measured.items():
        want = declared.get(role)
        if want is None:
            continue
        delta = round(float(value) - float(want), 1)
        if abs(delta) <= FURNITURE_TOLERANCE_PX:
            continue
        if delta <= 0:
            # The reserve is longer than this snapshot's words. That is the design cost of one
            # authored number covering the tallest front, not a defect: the page prints less
            # than it could, never more than it may.
            findings.append(
                Finding(
                    "page.furniture-reserve-long",
                    {
                        "code": "page.furniture-reserve-long",
                        "role": role,
                        "declared_px": round(float(want), 1),
                        "measured_px": round(float(value), 1),
                        "delta_px": delta,
                    },
                )
            )
            continue
        findings.append(
            Finding(
                "page.furniture-mismatch",
                {
                    "code": "page.furniture-mismatch",
                    "role": role,
                    "declared_px": round(float(want), 1),
                    "measured_px": round(float(value), 1),
                    "delta_px": delta,
                    "why": "the reserve is short: this page prints taller than its box",
                },
            )
        )
    return findings


def diagnose_overflow(
    plan_page: Mapping[str, Any], drawn_page: Mapping[str, Any], page_box: Any
) -> tuple[str, dict[str, Any]]:
    """Why this page is taller than its box, from the evidence on the page.

    Three causes the evidence can support, and one it often cannot:

    * `block-taller-than-box` — a block on the page is taller than the content box;
    * `device-furniture` — a repeat or a stat renders on the page, which the capacity
      reserved by position rather than by content;
    * `margin-error` — the page fits by its planned use but renders over: the page margins
      or the folio are wrong;
    * `unknown` — none of the above is shown. Saying "unknown" is the honest answer; the
      plan must not blame a device that is not there.
    """
    boxes = [
        row
        for region in plan_page.get("regions", ())
        for row in region.get("blocks", {}).get("body", ())
    ]
    devices = [
        region.get("role")
        for region in plan_page.get("regions", ())
        if region.get("role") == "stat"
    ]
    if any(region.get("pull_quote") for region in plan_page.get("regions", ())):
        devices.append("pull_quote")

    height = drawn_page.get("height")
    over = (height - page_box.page_h) if height is not None else None
    capacity = page_box.capacity(int(plan_page.get("number") or 1))
    evidence: dict[str, Any] = {
        "page": plan_page.get("number"),
        "height_px": height,
        "page_h": round(page_box.page_h, 1),
        "capacity": round(capacity, 1),
        "planned_used_px": plan_page.get("used_px"),
        "devices": devices,
        "over_px": round(over, 1) if over is not None else None,
        "tallest_block_px": max(
            [row.get("height") or 0 for row in drawn_page.get("blocks", ())]
            + [row.get("height_px") or 0 for row in boxes]
            + [0]
        ),
    }

    if evidence["tallest_block_px"] > page_box.content_h:
        return "block-taller-than-box", evidence
    if devices:
        return "device-furniture", evidence
    planned = plan_page.get("used_px") or 0
    if (
        evidence["height_px"] is not None
        and planned
        and evidence["height_px"] > page_box.page_h
        and planned <= capacity + 0.5
        and evidence["tallest_block_px"] < page_box.content_h
    ):
        # The page was filled within its capacity but renders over: the box arithmetic
        # (margins, head, folio) is wrong, not the content.
        return "margin-error", evidence
    return "unknown", evidence


#: Findings that record a decision, not a way the artifact failed. Everything else blocks:
#: a code that is not listed here fails the build, so a new check cannot be added quietly
#: and then ignored. This is the difference between "the page chose to defer a picture" and
#: "the page is 380px taller than its box".
RECORDED_CODES: Final[frozenset[str]] = frozenset(
    {
        "pagination.picture-deferred",
        "pagination.picture-shrunk",
        "pagination.picture-below-floor",
        "device.withheld-for-space",
        "page.furniture-reserve-long",
        "pagination.front-short",
        "pagination.short-page",
        "pagination.short-column",
        "page.folded",
        "page.thin",
        "page.unbalanced",
        "page.orphan-opener",
        "segment.held",
        "close.spent",
    }
)


def blocking(findings: Sequence[str]) -> list[str]:
    """The findings that mean the artifact is wrong. `dom-1440/ledger.count` blocks."""
    return [code for code in findings if code.rsplit("/", 1)[-1] not in RECORDED_CODES]


#: A rendered page may be this much taller than its box and still be the box: sub-pixel
#: rounding of the page's own chrome. Anything more is a page that does not fit the paper.
PAGE_BOX_TOLERANCE_PX: Final[float] = 2.0


def _cue_label(cue: str) -> str:
    """The page label a cue names: the last word of "Continued on A7" / "continued from A5".
    Parsed from the drawn text, not from the plan, because the check compares what the reader
    meets on this page with what the destination page prints on its own folio.
    """
    return cue.strip().rsplit(" ", 1)[-1] if cue.strip() else ""


def _folio_label(printed: Any) -> str | None:
    """The label a folio prints: "A7 / 12" and "S7 / 16" name their page as A7 and S7.
    The first word is the label; the part after the slash is the edition's length.
    """
    text = str(printed or "").strip()
    if not text:
        return None
    return text.split("/", 1)[0].strip().split(" ", 1)[0] or None


def cue_findings(plan: Mapping[str, Any], drawn: Mapping[str, Any]) -> list[Finding]:
    """A cue prints, it prints the planned words, and it names the page it points at.

    The plan stated `jump_out` on the page while the renderer read `region.jump_out`, which
    nothing wrote: 0 `.jump` elements in every snapshot, and a reader who met a page break with
    no word about where the story went. The plan cannot prove its own page, so the check runs
    on the drawn document: the cue the plan states must be the cue the page prints.

    The third fact is the one a string cannot show: a cue that names a page by a label that page
    does not print sends the reader to look for something that is not there. The phone folio
    printed "1 / 16" while the cue said "continued on S2". So the cue's label is resolved
    against the **destination page's drawn folio** — the incoming cue against the page it came
    from, the outgoing cue against the page it goes to — and a bare number where the folio
    prints a signature is the same defect.
    """
    findings: list[Finding] = []
    pages = drawn.get("pages") or ()
    for index, page in enumerate(plan.get("pages") or ()):
        if index >= len(pages):
            continue
        drawn_page = pages[index]
        number = page.get("number") or index + 1
        for where, planned, printed in (
            ("in", page.get("jump_in"), drawn_page.get("jump_in")),
            ("out", page.get("jump_out"), drawn_page.get("jump")),
        ):
            if not planned:
                continue
            if not printed:
                findings.append(
                    Finding(
                        "page.jump-missing" if where == "out" else "page.jump-in-missing",
                        {"page": number, "cue": str(planned), "where": where},
                    )
                )
                continue
            if str(printed) != str(planned):
                findings.append(
                    Finding(
                        "page.jump-mismatch",
                        {"page": number, "planned": str(planned), "drawn": str(printed)},
                    )
                )
            # The destination is the page the cue sends the reader to: forwards for the outgoing
            # cue, backwards for the incoming one. Its folio is the label the reader will meet.
            destination = index + 1 if where == "out" else index - 1
            if not 0 <= destination < len(pages):
                findings.append(
                    Finding(
                        "page.cue-destination-missing",
                        {"page": number, "where": where, "cue": str(planned)},
                    )
                )
                continue
            destination_folio = pages[destination].get("folio")
            label = _folio_label(destination_folio)
            if label is None:
                findings.append(
                    Finding(
                        "page.cue-destination-unmeasured",
                        {
                            "page": number,
                            "where": where,
                            "cue": str(planned),
                            "destination": destination + 1,
                            "why": "the destination page prints no folio, so the cue's label "
                            "cannot be resolved against it",
                        },
                    )
                )
                continue
            if _cue_label(str(printed)) != label:
                findings.append(
                    Finding(
                        "page.cue-destination-mismatch",
                        {
                            "page": number,
                            "where": where,
                            "cue": str(printed),
                            "label": _cue_label(str(printed)),
                            "destination": destination + 1,
                            "destination_folio": str(destination_folio),
                            "why": "the cue names a page by a label that page does not print",
                        },
                    )
                )
    return findings


def page_box_findings(plan: Mapping[str, Any], drawn: Mapping[str, Any]) -> list[Finding]:
    """Every rendered page taller than the page box the plan states.

    This is the check that would have caught 1502 against 1123 on the first day. The plan
    declares a page box; the browser reports the height it drew; the difference is the
    verdict, and it names the page and both numbers. The plan cannot prove its own height —
    only the render can.
    """
    box_px = float((plan.get("geometry") or {}).get("page_h") or 0.0)
    findings: list[Finding] = []
    for index, page in enumerate(drawn.get("pages") or ()):
        height = page.get("height")
        if height is None or not box_px:
            continue
        over = float(height) - box_px
        if over <= PAGE_BOX_TOLERANCE_PX:
            continue
        findings.append(
            Finding(
                "page.over-box",
                {
                    "page": page.get("number") or index + 1,
                    "role": page.get("role"),
                    "rendered_px": round(float(height), 1),
                    "box_px": round(box_px, 1),
                    "over_px": round(over, 1),
                    "scroll_px": page.get("scroll_height"),
                },
            )
        )
    return findings


#: A drawn box may differ from its declared box by this much and still be the same box:
#: sub-pixel rounding of a scaled image, never a second decision about its height.
PICTURE_BOX_TOLERANCE_PX: Final[float] = 2.0


def picture_box_findings(plan: Mapping[str, Any], drawn: Mapping[str, Any]) -> list[Finding]:
    """A picture's drawn box against the box the plan declared.

    This is the check that would have caught the plate on the first day: the plan said 90px
    and the browser drew 416px, and nothing compared them. The plan declares a box; the
    browser reports the box it drew; a difference of more than two pixels is a finding that
    names the page and both numbers.
    """
    declared: dict[tuple[int, int], Mapping[str, Any]] = {
        (int(page.get("number") or 0), int(row["block"])): row
        for page in plan.get("pages") or ()
        for region in page.get("regions") or ()
        for row in region.get("blocks", {}).get("body") or ()
        if row.get("kind") == "image"
    }
    findings: list[Finding] = []
    for index, page in enumerate(drawn.get("pages") or ()):
        for row in page.get("blocks") or ():
            if row.get("kind") != "image":
                continue
            box = declared.get((index + 1, int(row.get("block") or -1)))
            if box is None:
                continue
            height = row.get("height")
            width = row.get("width")
            height_off = abs(float(height) - float(box["height_px"])) if (
                height is not None and box.get("height_px") is not None
            ) else 0.0
            width_off = abs(float(width) - float(box["width_px"])) if (
                width is not None and box.get("width_px") is not None
            ) else 0.0
            if height_off <= PICTURE_BOX_TOLERANCE_PX and width_off <= PICTURE_BOX_TOLERANCE_PX:
                continue
            findings.append(
                Finding(
                    "pagination.picture-box-mismatch",
                    {
                        "page": index + 1,
                        "block": row.get("block"),
                        "declared_px": box.get("height_px"),
                        "rendered_px": height,
                        "declared_w_px": box.get("width_px"),
                        "rendered_w_px": width,
                    },
                )
            )
    return findings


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
        "unresolved_boundaries": [gap.as_dict() for gap in contract.segmentation.gaps],
        "unsupported": [row.kind for row in ledger.unresolved],
        "figure": contract.devices["figure"].reason.as_dict(),
        "devices": {
            name: f"{device.reason.code}" + ("" if device.used else " (withheld)")
            for name, device in {**contract.devices, **contract.structure}.items()
        },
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
    reconcile_dom: bool = True,
    write: bool = True,
) -> dict[str, Any]:
    """Write the artifacts and return what is measured, unchecked, and unproven.

    `heights` is per shape (`{"a4": {block: px}, "phone": {...}}`): the measured pass.
    Without it, the paginator's deterministic estimate stands and the report says so.
    """
    measured = heights or {}
    contracts = {
        shape: build_intent(
            material,
            shape=shape,
            heights=measured.get(shape) or None,
            image_shapes=image_shapes,
            device_heights=(device_heights or {}).get(shape) or None,
        )
        for shape in shapes
    }
    contract = contracts["a4"]
    ledger = emission_ledger(contract)
    target = out_dir / snapshot
    if write:
        target.mkdir(parents=True, exist_ok=True)

    plans = {shape: surface_plan(contracts[shape], shape=shape) for shape in shapes}
    # One ledger per shape: a display repeat prints only where the page made room for it, so
    # the format decides whether a repeat is used at all. One ledger for two plans was a
    # second author for a decision the plan already made.
    ledgers = {shape: emission_ledger(contracts[shape]) for shape in shapes}
    findings = [finding.code for finding in check_contract(contract, material)]
    plan_text = {}
    for shape, plan in plans.items():
        text = json.dumps(plan, indent=2) + "\n"
        plan_text[shape] = text
        if write:
            (target / f"plan-{shape}.json").write_text(text)
        findings.extend(
            f"{shape}/{finding.code}" for finding in reconcile(ledgers[shape], plan=plan)
        )

    if write:
        (target / "contract.json").write_text(json.dumps(contract.as_dict(), indent=2) + "\n")
        for shape, built in contracts.items():
            (target / f"contract-{shape}.json").write_text(
                json.dumps(built.as_dict(), indent=2) + "\n"
            )
        (target / "ledger.json").write_text(json.dumps(ledger.as_dict(), indent=2) + "\n")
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
            shape = "phone" if "390" in path.name else "a4"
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
                    f"{path.stem}/{finding.code}"
                    for finding in cue_findings(plans[shape], drawn)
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
