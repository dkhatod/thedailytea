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
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from app.composition.intent.contract import Contract, build_intent, check_contract
from app.composition.intent.ledger import Ledger, dom_check, emission_ledger, reconcile
from app.composition.intent.plan import surface_plan

SURFACE_FILES: tuple[str, ...] = ("index.html", "slice.css", "slice.js")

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
    reconcile_dom: bool = True,
) -> dict[str, Any]:
    """Write the artifacts and return what is measured, unchecked, and unproven."""
    contract = build_intent(material)
    ledger = emission_ledger(contract)
    target = out_dir / snapshot
    target.mkdir(parents=True, exist_ok=True)

    plans = {shape: surface_plan(contract, shape=shape) for shape in shapes}
    findings = [finding.code for finding in check_contract(contract, material)]
    plan_text = {}
    for shape, plan in plans.items():
        text = json.dumps(plan, indent=2) + "\n"
        plan_text[shape] = text
        (target / f"plan-{shape}.json").write_text(text)
        findings.extend(f"{shape}/{finding.code}" for finding in reconcile(ledger, plan=plan))

    (target / "contract.json").write_text(json.dumps(contract.as_dict(), indent=2) + "\n")
    (target / "ledger.json").write_text(json.dumps(ledger.as_dict(), indent=2) + "\n")
    plans_path = f"{origin}/harness-local/slice/out/{snapshot}"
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
                ledger,
                drawn,
                plan_sha256=sha256(plan_text[shape].encode()),
                surface_sha256=surface_sha,
            )
            dom["files"][path.name] = {"status": status, "findings": len(dom_findings)}
            if status == "current":
                checked += 1
                findings.extend(f"{path.stem}/{finding.code}" for finding in dom_findings)
            dom["visibility"][path.name] = drawn.get("visibility", {})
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

    return {
        "snapshot": snapshot,
        "plans_path": plans_path,
        "ledger": _counts(contract, ledger, plans["a4"], material),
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
