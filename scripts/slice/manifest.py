#!/usr/bin/env python3
"""The gate manifest: bind every number to the artifact it came from.

    PYTHONPATH=backend uv run --project backend python scripts/slice/manifest.py

The gate used to mix revisions: a fit table from one build next to prose from another. This
script writes one manifest that ties together, per snapshot and format:

* the plan file and its sha256,
* the surface revision (the same hash the DOM probe records),
* the DOM snapshot and the plan/surface hashes it was taken under,
* the capture and measure files, when a gate captured any,
* the fit table and the balance table, generated from those artifacts only.

A DOM snapshot whose plan or surface hash does not match is reported as **stale** and is not
used for a number. Captures without a matching plan hash are stale in the same way.

Outputs:

* `harness-local/slice/out/manifest.json` — the machine record;
* `docs/studies/slice-pagination-numbers.md` — the numbers, generated, with provenance.

Nothing here takes a screenshot: the DOM measurement is the evidence.
"""

from __future__ import annotations

import hashlib
import json
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

sys.path.insert(0, str(ROOT / "scripts"))

from slice.build import measure_coverage  # noqa: E402
from slice.usage import asked_for_help, say_help  # noqa: E402

from app.composition.intent.claims import (  # noqa: E402
    accounting_balance,
    accounting_balance_of,
    continuation_cause,
)
from app.composition.intent.gate import (  # noqa: E402
    CURRENT,
    NOT_CAPTURED,
    REFUSED,
    capture_status,
    page_balance,
    refused,
    relative_src,
    render_gate,
    summary_line,
)
from app.composition.intent.report import furniture_findings, surface_revision  # noqa: E402
from app.composition.intent.terms import asset_identity  # noqa: E402

OUT = ROOT / "harness-local" / "slice" / "out"
SHOTS = ROOT / "harness-local" / "slice" / "shots"
SURFACE = ROOT / "scripts" / "slice" / "surface"
DOC = ROOT / "docs" / "studies" / "slice-pagination-numbers.md"

SNAPSHOTS = ("synthetic", "long-read", "sparse", "image-heavy", "mixed-day")
WIDTHS = {1440: ("a4", 1122.52), 390: ("phone", 844.0)}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_record(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    data = path.read_bytes()
    return {"path": str(path.relative_to(ROOT)), "bytes": len(data), "sha256": sha256(data)}


def fit_rows(snapshot: str, shape: str, width: int, page_h: float) -> dict[str, Any]:
    plan_path = OUT / snapshot / f"plan-{shape}.json"
    dom_path = OUT / snapshot / f"dom-{width}.json"
    plan = json.loads(plan_path.read_text()) if plan_path.exists() else None
    drawn = json.loads(dom_path.read_text()) if dom_path.exists() else None
    plan_hash = sha256(plan_path.read_bytes()) if plan_path.exists() else None
    surface_hash = surface_revision(SURFACE)
    dom_plan = (drawn or {}).get("plan_sha256")
    dom_surface = (drawn or {}).get("surface_sha256")
    status = "current"
    if drawn is None:
        status = "no-snapshot"
    elif not dom_plan or not dom_surface:
        status = "unbound"
    elif dom_plan != plan_hash:
        status = "stale-plan"
    elif dom_surface != surface_hash:
        status = "stale-surface"

    heights = [
        page.get("height")
        for page in (drawn or {}).get("pages") or ()
        if page.get("height") is not None
    ]
    # The page against its box: what the browser drew, not what the plan intended.
    over = [
        {
            "page": index + 1,
            "rendered_px": round(height, 1),
            "box_px": round(page_h, 1),
            "over_px": round(height - page_h, 1),
        }
        for index, height in enumerate(heights)
        if height > page_h + 2
    ]
    if status == "current" and over:
        # A page taller than its box is not a number to report: it is a failed record.
        status = "over-box"
    # The authored furniture reserve against what the page prints. Not fed back into the plan:
    # the render checks the number, and a human changes it.
    furniture = (
        furniture_findings(plan, drawn) if plan and drawn and status != "no-snapshot" else []
    )
    # Only a reserve that is *short* fails: the page then prints taller than its box. A reserve
    # that is longer than one snapshot's words is the cost of one authored number.
    chrome = [row for row in furniture if row.code == "page.furniture-mismatch"]
    if status == "current" and chrome:
        status = "chrome-mismatch"
    # Front pictures are counted from the **plan**, which by construction contains no excluded
    # block: a "two front photographs" claim must not be satisfiable by an advertisement that
    # the segmentation removed. The DOM is used only to confirm each planned picture rendered
    # with a non-zero box.
    front_paragraph = None
    front_pictures: list[dict[str, Any]] = []
    if plan:
        first = next((page for page in plan.get("pages") or () if page.get("number") == 1), {})
        region = (first.get("regions") or [{}])[0]
        blocks = region.get("blocks") or {}
        drawn_first = (drawn or {}).get("pages") or []
        drawn_blocks = (drawn_first[0].get("blocks") if drawn_first else []) or []
        for row in blocks.get("body") or ():
            if row.get("kind") != "image":
                continue
            front_pictures.append(
                {
                    "block": row.get("block"),
                    "role": "plate" if row.get("plate") else "body",
                    "src": row.get("url"),
                    "height_px_planned": row.get("height_px"),
                }
            )
        # Confirm each planned picture rendered: a body picture by its block row, the plate by
        # the page's picture list (the plate is drawn as a figure, not as a block row).
        drawn_pictures = (drawn_first[0].get("pictures") if drawn_first else []) or []
        drawn_identities = {
            asset_identity(str(pic.get("src") or "")): pic for pic in drawn_pictures
        }
        for picture in front_pictures:
            rows = [
                row
                for row in drawn_blocks
                if row.get("kind") == "image" and row.get("block") == picture["block"]
            ]
            picture["visible"] = bool(rows) and all(row.get("visible") for row in rows)
            # The height the browser drew, against the box the plan declared.
            picture["height_px"] = rows[0].get("height") if rows else None
            seen = drawn_identities.get(asset_identity(str(picture["src"])))
            picture["natural"] = [seen.get("w"), seen.get("h")] if seen else None
        paragraph = next(
            (row for row in blocks.get("body") or () if row.get("kind") == "paragraph"), None
        )
        if paragraph:
            front_paragraph = {
                "block": paragraph.get("block"),
                "chars": len(paragraph.get("text") or ""),
                "text": (paragraph.get("text") or "")[:80],
            }
    return {
        "snapshot": snapshot,
        "shape": shape,
        "width": width,
        "status": status,
        "plan": file_record(plan_path),
        "dom": file_record(dom_path),
        "plan_sha256": plan_hash,
        "dom_plan_sha256": dom_plan,
        "surface_sha256": surface_hash,
        "dom_surface_sha256": dom_surface,
        "pages": len(heights),
        "pages_that_fit": len(heights) - len(over) if status == "current" else None,
        "max_height": max(heights) if heights and status == "current" else None,
        # The pages that do not fit are kept for an over-box record: that list *is* the
        # failure, and a summary that counted it while the record withheld it said
        # "0 over-box" beside two refused records. Every other non-current record publishes
        # no number at all.
        "over": over if status in ("current", "over-box") else [],
        "front_pictures": front_pictures if status == "current" else [],
        "front_paragraph": front_paragraph if status == "current" else None,
        "chrome": [finding.params for finding in furniture],
        "balance": page_balance(plan, drawn or {}) if plan and status == "current" else [],
        # The page's own sums against the source ledger. `closes` is None when nothing compared
        # them: a comparison that did not happen is absent, never a pass.
        "accounting": accounting_record(snapshot, shape, plan),
        # Why the edition continues: the reasons the pages state, counted. The structure device's
        # own code is derived from the page count alone and is not repeated here.
        "continuation": continuation_cause((plan or {}).get("pages") or ()),
    }


def capture_records(
    snapshot: str,
    width: int,
    *,
    plan_sha256: str | None,
    surface_sha256: str,
    pages: int,
    box_px: float | None,
) -> list[dict[str, Any]]:
    """Every page the capture saw: shown, refused, or never asked for.

    A page is evidence only when its sidecar matches the plan and surface the gate sees now,
    the image beside it, and the page its file name names. A page nobody captured is
    `not-captured` — a capture is a request for judgement, so an uncaptured page is not a
    failure and must not fail the gate.
    """
    pattern = f"s1*-{snapshot}-{width}"
    rows: dict[int, dict[str, Any]] = {}
    for image in sorted(SHOTS.glob(f"{pattern}-p*.png")):
        try:
            number = int(image.stem.rsplit("-p", 1)[1])
        except (IndexError, ValueError):  # pragma: no cover - a stray file is not a capture
            continue
        sidecar_path = image.with_suffix(".png.json")
        sidecar = json.loads(sidecar_path.read_text()) if sidecar_path.exists() else None
        data = image.read_bytes()
        status, details = capture_status(
            sidecar,
            page=number,
            image={
                "path": str(image.relative_to(ROOT)),
                "sha256": sha256(data),
                "bytes": len(data),
            },
            plan_sha256=plan_sha256 or "",
            surface_sha256=surface_sha256,
            pages=pages,
            box_px=box_px,
        )
        rows[number] = {
            "page": number,
            "status": status,
            "details": details,
            "image": str(image.relative_to(ROOT)),
            # Where the gate page, one directory away, must ask for it. Storing the
            # repo-relative path here is how every image on the gate resolved to nowhere.
            "src": relative_src(str(image.relative_to(ROOT)), gate_dir=OUT, root=ROOT),
            "image_bytes": len(data),
            "sidecar": str(sidecar_path.relative_to(ROOT)) if sidecar else None,
            "role": (sidecar or {}).get("role"),
            "rendered_px": (sidecar or {}).get("rendered_px"),
            "box_height_px": (sidecar or {}).get("box_height_px"),
            "taken_at": (sidecar or {}).get("taken_at"),
        }
    for number in range(1, pages + 1):
        rows.setdefault(number, {"page": number, "status": NOT_CAPTURED, "details": {}})
    return [rows[number] for number in sorted(rows)]


def measure_coverage_for(snapshot: str, width: int) -> dict[str, int] | None:
    """`build.measure_coverage` over this shape's DOM, or `None` when there is no DOM.

    One author for what a DOM drew and what the binder costed: the build's own reading, imported
    rather than copied, because a second count of the same thing is how the two drift.
    """
    path = OUT / snapshot / f"dom-{width}.json"
    if not path.exists():
        return None
    return measure_coverage(json.loads(path.read_text()))


def by_body(plan: Mapping[str, Any]) -> dict[str, Any]:
    """The plan with **one pseudo-page per body**, so the accounting cannot mix two items' indices.

    A block index is meaningful only inside one body (`TASK-DK0291`): a page that carries a second
    placement prints `block 0` and `block 1` **of two different stories**, and the accounting, which
    keys an occurrence on the page's item, read those as a duplicate that does not exist and a lost
    block that was never lost — `image-heavy phone` reported exactly that (DK0345).

    The page's own item is `page["item"]`, and a second story's region states `region["item"]`. Two
    stories on one page is therefore two bodies: this hands the accounting one page per body, each
    with its own item and its own rows. The real pages, their numbers and everything else are the
    caller's; only the copy the accounting reads is split.

    **Now redundant, and kept on purpose.** `claims._occurrences` reads the region's item before
    the page's, so the accounting knows each body by itself and this split has nothing left to do.
    It stays for one commit so its removal can be *proved* harmless rather than assumed: a
    workaround deleted in the same change that makes it unnecessary is a workaround nobody can show
    was unnecessary. Delete it with a clean round behind you (`DK0345`).
    """
    split: list[dict[str, Any]] = []
    for page in plan.get("pages") or ():
        regions = page.get("regions") or ()
        bodies = [one for one in regions if (one.get("blocks") or {}).get("body")]
        if len(bodies) < 2:
            split.append(page)
            continue
        for region in regions:
            item = region.get("item") or page.get("item")
            split.append({**page, "item": item, "regions": [region]})
    return {**plan, "pages": split}


def accounting_record(snapshot: str, shape: str, plan: Mapping[str, Any] | None) -> dict[str, Any]:
    """The plan's sums against **its own shape's** source ledger, both sides written down.

    Three states, and two of them block the gate: `True` was compared and equal, `False` was
    compared and unequal, `None` **was not compared**. `None` names what was missing, because
    "not compared" and "no disagreement" are the same silence to a reader otherwise. The ledger is
    `ledger-{shape}.json`: the phone's plan and the a4's ledger can disagree, and reading one file
    for both shapes is a claim about a file nobody opened.
    """
    if plan is None:
        return {"closes": None, "why": "no plan for this shape", "sums": None,
                "ledger": None, "gaps": []}
    # The edition's items, one ledger each: a two-item plan against the lead's ledger alone read
    # the second story as a duplicate of the first, because block numbers are per item. The
    # per-shape file is the fallback for a snapshot written before there were item ledgers.
    per_item = sorted((OUT / snapshot).glob(f"ledger-{shape}-*.json"))
    if per_item:
        return accounting_balance_of(
            by_body(plan), [json.loads(path.read_text()) for path in per_item]
        )
    ledger_path = OUT / snapshot / f"ledger-{shape}.json"
    if not ledger_path.exists():
        return {"closes": None, "why": f"no {ledger_path.name} beside the plan", "sums": None,
                "ledger": None, "gaps": []}
    return accounting_balance(by_body(plan), json.loads(ledger_path.read_text()))


def findings_for(
    snapshot: str, shape: str
) -> tuple[list[dict[str, Any]] | None, str | None]:
    """Every finding the shape's own contract carries, or `None` and the reason there is none.

    This read `contract-a4.json` for both shapes and kept seven codes, so a phone record carried
    no findings at all and an a4 record carried a fraction of its own. A record that says "no
    findings" about a contract it never opened claims more than it measured — and so does one that
    reads a contract whose `findings` field is missing or null, which the old `or ()` turned into
    an empty list, i.e. into "the page had none".
    """
    contract = OUT / snapshot / f"contract-{shape}.json"
    if not contract.exists():
        return None, f"no {contract.name}"
    rows = json.loads(contract.read_text()).get("findings")
    if not isinstance(rows, list):
        return None, f"{contract.name} carries no findings list"
    return list(rows), None


def build() -> dict[str, Any]:
    records = []
    for snapshot in SNAPSHOTS:
        for width, (shape, page_h) in WIDTHS.items():
            record = fit_rows(snapshot, shape, width, page_h)
            record["captures"] = capture_records(
                snapshot,
                width,
                plan_sha256=record["plan_sha256"],
                surface_sha256=record["surface_sha256"],
                pages=record["pages"],
                box_px=page_h,
            )
            record["captured"] = sum(
                1 for row in record["captures"] if row["status"] == CURRENT
            )
            findings, findings_why = findings_for(snapshot, shape)
            record["findings"] = findings
            # How much of this shape the measured round actually costed, counted from the DOM's own
            # rows. A partition of a page printed under a measured label is a mixture nobody can
            # see: the bound-total pair is filed here so the number has its denominator beside it
            # (TASK-DK0318).
            coverage = measure_coverage_for(snapshot, width)
            record["measurement"] = coverage
            partial = (
                f"{coverage['bound']} of {coverage['drawn']} blocks costed; the rest keep the"
                f" paginator's estimate"
                if coverage and 0 < coverage["bound"] < coverage["drawn"]
                else None
            )
            # The file the findings came from, so "no findings" and "not read" differ.
            record["findings_from"] = file_record(OUT / snapshot / f"contract-{shape}.json")
            # Everything this record could not measure, in one list, with what was missing.
            record["not_compared"] = [
                {"what": what, "why": why}
                for what, why in (
                    (
                        "accounting",
                        record["accounting"]["why"]
                        if record["accounting"]["closes"] is None
                        else None,
                    ),
                    ("findings", findings_why),
                    ("measurement", partial),
                )
                if why
            ]
            records.append(record)
    return {
        "schema": 1,
        "surface_sha256": surface_revision(SURFACE),
        "snapshots": list(SNAPSHOTS),
        "records": records,
        "stale": [row for row in records if row["status"] != "current"],
        # A record whose own sums do not close against the source ledger. It is listed apart from
        # `stale` because it is a different failure: the artifacts are bound and still wrong.
        "unbalanced": [row for row in records if row["accounting"]["closes"] is False],
        # A record whose evidence was never read. Absent is not empty and not equal: every one of
        # these blocks the gate exactly as a disagreement does (Q89 §1).
        "not_compared": [row for row in records if row["not_compared"]],
    }


def render_doc(manifest: dict[str, Any]) -> str:
    lines = [
        "# S1 pagination numbers (generated)",
        "",
        "Written by `scripts/slice/manifest.py` from the recorded artifacts. Do not edit by hand.",
        f"Surface revision: `{manifest['surface_sha256'][:16]}`.",
        "",
        "A DOM snapshot whose plan hash or surface hash does not match is **stale** and is not",
        "used for a number. Stale records are listed at the end.",
        "",
        "## Fit",
        "",
        "| snapshot | shape | width | status | pages | fit | max height | box | over (page: px) |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for row in manifest["records"]:
        over = ", ".join(f"{item['page']}: +{item['over_px']}" for item in row["over"]) or "—"
        box = next((h for w, (_s, h) in WIDTHS.items() if w == row["width"]), None)
        lines.append(
            f"| {row['snapshot']} | {row['shape']} | {row['width']} | {row['status']} | "
            f"{row['pages']} | {row['pages_that_fit']} | {row['max_height']} | {box} | {over} |"
        )

    lines += [
        "",
        "## Balance: column vs content box",
        "",
        "| snapshot | shape | page | column px | content px | remainder px | used by |",
        "|---|---|---|---|---|---|---|",
    ]
    unbalanced = 0
    for row in manifest["records"]:
        for page in row["balance"]:
            if page["remainder_px"] > 1 and not page["remainder_use"]:
                unbalanced += 1
            used_by = page["remainder_use"] or "**unused**"
            lines.append(
                f"| {row['snapshot']} | {row['shape']} | {page['page']} | {page['column_px']} | "
                f"{page['content_px']} | {page['remainder_px']} | {used_by} |"
            )

    lines += [
        "",
        f"Pages with an unused remainder: **{unbalanced}**.",
        "",
        "## Phone front photograph",
        "",
        (
            "| snapshot | desktop front pictures | phone front pictures | phone visible | "
            "first paragraph the reader gets |"
        ),
        "|---|---|---|---|---|",
    ]
    for snapshot in SNAPSHOTS:
        desktop = next(
            (
                row
                for row in manifest["records"]
                if row["snapshot"] == snapshot and row["shape"] == "a4"
            ),
            {},
        )
        phone = next(
            (
                row
                for row in manifest["records"]
                if row["snapshot"] == snapshot and row["shape"] == "phone"
            ),
            {},
        )
        visible = [
            row
            for row in phone.get("front_pictures", [])
            if row.get("visible") and row.get("height_px")
        ]
        first = phone.get("front_paragraph") or desktop.get("front_paragraph") or {}
        lines.append(
            f"| {snapshot} | {len(desktop.get('front_pictures', []))} | "
            f"{len(phone.get('front_pictures', []))} | {len(visible)} | "
            f"block {first.get('block')}: {first.get('chars')} chars |"
        )

    lines += [
        "",
        "## Captures: shown, refused, not asked for",
        "",
        "A capture is evidence only when its sidecar names the plan and surface below it. A",
        "page nobody captured is `not-captured`: a capture is a request for judgement, not a",
        "loop step.",
        "",
        "| snapshot | shape | width | captured | refused | not captured |",
        "|---|---|---|---|---|---|",
    ]
    for row in manifest["records"]:
        captures = row.get("captures") or ()
        shown = sum(1 for c in captures if c["status"] == "current")
        refused_here = sum(1 for c in captures if c["status"] in REFUSED)
        pending = sum(1 for c in captures if c["status"] == "not-captured")
        lines.append(
            f"| {row['snapshot']} | {row['shape']} | {row['width']} | "
            f"{shown} | {refused_here} | {pending} |"
        )

    lines += [
        "",
        "## Accounting: the record against the source ledger",
        "",
        "The plan's own sums, held to the ledger's counts. A record that does not close is not",
        "filed as a number: it names the count, or the block, that disagrees.",
        "",
        "| snapshot | shape | source | printed | excluded | ledger source | ledger printed |"
        " ledger excluded | closes |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for row in manifest["records"]:
        book = row["accounting"]
        sums = book["sums"] or {}
        measured = book["ledger"] or {}
        closes = (
            "**not compared**"
            if book["closes"] is None
            else ("yes" if book["closes"] else "**no**")
        )
        lines.append(
            f"| {row['snapshot']} | {row['shape']} | {sums.get('source')} | "
            f"{sums.get('printed')} | {sums.get('excluded')} | {measured.get('source')} | "
            f"{measured.get('printed')} | {measured.get('excluded')} | {closes} |"
        )
    for row in manifest["unbalanced"]:
        for gap in row["accounting"]["gaps"]:
            blocks = f", blocks {gap['blocks']}" if gap["blocks"] else ""
            lines.append(
                f"- {row['snapshot']} {row['shape']}: `{gap['what']}` records "
                f"{gap['record']}, the ledger says {gap['measured']}{blocks}"
            )

    for row in manifest["not_compared"]:
        for missing in row["not_compared"]:
            lines.append(
                f"- {row['snapshot']} {row['shape']}: `{missing['what']}` was **not compared** "
                f"({missing['why']})"
            )

    lines += ["", "## Stale or missing", ""]
    if not manifest["stale"]:
        lines.append("None: every record is bound to the current plan and surface.")
    for row in manifest["stale"]:
        lines.append(
            f"- {row['snapshot']} {row['shape']}: **{row['status']}** (not used for any number)"
        )
    return "\n".join(lines) + "\n"


USAGE = "[-h|--help] [--snapshot NAME] [--shape a4|phone]"


def main() -> int:
    # Help before any read or write: see `slice.usage` (TASK-DK0352).
    if asked_for_help(sys.argv[1:]):
        return say_help("manifest.py", USAGE)
    # A gate page and a manifest are verdicts, and a verdict from the last run is worse than
    # none: a reader believes it. Both are invalidated **before** any artifact is read, so a build
    # that raises on malformed JSON leaves no page standing to be believed (Q89 §2).
    (OUT / "gate.html").unlink(missing_ok=True)
    (OUT / "manifest.json").unlink(missing_ok=True)
    manifest = build()
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    DOC.write_text(render_doc(manifest))
    # The gate page is written from the records, or not at all. A hand-authored page beside a
    # measurement is how a caption came to say 1123px next to a capture that measured 1502px.
    bad = refused([row for record in manifest["records"] for row in record["captures"]])
    refused_records = [row for row in manifest["stale"] if row["status"] != "not-captured"]
    unmeasured = manifest["not_compared"]
    if bad or refused_records or manifest["unbalanced"] or unmeasured:
        # No gate page at all: a page that shows a record it cannot vouch for is worse than no
        # page, because a reader believes a caption.
        (OUT / "gate.html").unlink(missing_ok=True)
        for row in bad:
            print(
                f"  capture refused: page {row['page']} is {row['status']} "
                f"({row['details'].get('why', 'no reason recorded')})",
                file=sys.stderr,
            )
        for row in refused_records:
            print(
                f"  record refused: {row['snapshot']} {row['shape']} is {row['status']}",
                file=sys.stderr,
            )
    else:
        (OUT / "gate.html").write_text(render_gate(manifest))
    over = [row for row in manifest["records"] if row["status"] == "over-box"]
    # Only a reserve that is *short* fails: the page then prints taller than its box. A reserve
    # that is longer than one snapshot's words is the cost of one authored number, and the
    # message below says "safe" while the exit code used to refuse it anyway.
    chrome = [
        row
        for row in manifest["records"]
        if any(finding.get("code") == "page.furniture-mismatch" for finding in row["chrome"])
    ]
    bad = refused([row for record in manifest["records"] for row in record["captures"]])
    print(f"{summary_line(manifest['records'])}; wrote {DOC.relative_to(ROOT)}")
    for row in chrome:
        for finding in row["chrome"]:
            short = finding.get("code") == "page.furniture-mismatch"
            head = "furniture short" if short else "furniture reserve long (safe)"
            print(
                f"  {head}: {row['snapshot']} {row['shape']} {finding['role']} "
                f"declares {finding['declared_px']}px, prints {finding['measured_px']}px "
                f"({finding['delta_px']:+}px)",
                file=sys.stderr,
            )
    for row in over:
        worst = max(row["over"], key=lambda item: item["over_px"])
        print(
            f"  over-box: {row['snapshot']} {row['shape']} page {worst['page']} "
            f"{worst['rendered_px']}px against a {worst['box_px']}px box "
            f"(+{worst['over_px']}px)",
            file=sys.stderr,
        )
    # Fail closed: a page that does not fit its box, or a record that is not bound to the
    # current plan and surface, is not a number to publish.
    if bad:
        print(f"gate: {len(bad)} capture(s) refused; no gate page written", file=sys.stderr)
    for row in unmeasured:
        for missing in row["not_compared"]:
            print(
                f"  not compared: {row['snapshot']} {row['shape']} "
                f"{missing['what']}: {missing['why']}; no gate page",
                file=sys.stderr,
            )
    unbalanced = manifest["unbalanced"]
    for row in unbalanced:
        for gap in row["accounting"]["gaps"]:
            blocks = f" block(s) {gap['blocks']}" if gap["blocks"] else ""
            kind = f" kind {gap['kind']}" if gap["kind"] else ""
            print(
                f"  accounting: {row['snapshot']} {row['shape']} {gap['what']}{kind} "
                f"records {gap['record']}, the ledger says {gap['measured']}{blocks}",
                file=sys.stderr,
            )
        print(
            f"  {row['snapshot']} {row['shape']} does not close against its source ledger: "
            "no gate page",
            file=sys.stderr,
        )
    # Fail closed. A page that does not fit, a reserve the render disagrees with, a record not
    # bound to the current plan, a capture that cannot say what it shows, a record whose own sums
    # do not close against the source ledger, or a record whose evidence was never read: no gate
    # page, and a non-zero exit that names the mismatch. The record is still written with the gap
    # in it (a refusal that leaves an older file in place is a stale record), and every unmeasured
    # claim is in it as `not_compared` rather than as a silent zero.
    return 1 if (manifest["stale"] or over or chrome or bad or unbalanced or unmeasured) else 0


if __name__ == "__main__":
    raise SystemExit(main())
