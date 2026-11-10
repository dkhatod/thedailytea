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

from app.composition.intent import (
    build_intent,
    check_contract,
    emission_ledger,
    reconcile,
    surface_plan,
)

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "scripts" / "slice" / "fixtures"
FREEZE = ROOT / "harness-local" / "freeze"
OUT = ROOT / "harness-local" / "slice" / "out"

SURFACE = "/scripts/slice/surface/index.html?plans={plans}"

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


def material_for(snapshot: str) -> tuple[dict[str, object], str]:
    frozen = FREEZE / snapshot / "material.json"
    if frozen.exists():
        return json.loads(frozen.read_text()), f"freeze/{snapshot}/material.json"
    fixture = FIXTURES / f"{snapshot}.json"
    if not fixture.exists():
        raise SystemExit(f"no snapshot {snapshot!r}: neither {frozen} nor {fixture} exists")
    return json.loads(fixture.read_text()), f"scripts/slice/fixtures/{snapshot}.json"


def build(snapshot: str) -> dict[str, object]:
    material, origin = material_for(snapshot)
    contract = build_intent(material)
    ledger = emission_ledger(contract)
    target = OUT / snapshot
    target.mkdir(parents=True, exist_ok=True)

    plans = {shape: surface_plan(contract, shape=shape) for shape in ("a4", "phone")}
    findings = [finding.code for finding in check_contract(contract, material)]
    for shape, plan in plans.items():
        findings.extend(f"{shape}/{finding.code}" for finding in reconcile(ledger, plan=plan))
    # Second reconciliation: what the browser actually drew, when a DOM snapshot exists
    # (scripts/slice/probe-dom.mjs writes it). A plan that lies about its own text is
    # caught here, not by reading the plan back to itself.
    drawn_reports: dict[str, int] = {}
    for dom_path in sorted(target.glob("dom-*.json")):
        drawn = json.loads(dom_path.read_text())
        drawn_findings = reconcile(ledger, drawn=drawn)
        drawn_reports[dom_path.name] = len(drawn_findings)
        findings.extend(f"{dom_path.stem}/{finding.code}" for finding in drawn_findings)

    (target / "contract.json").write_text(json.dumps(contract.as_dict(), indent=2) + "\n")
    (target / "ledger.json").write_text(json.dumps(ledger.as_dict(), indent=2) + "\n")
    for shape, plan in plans.items():
        (target / f"plan-{shape}.json").write_text(json.dumps(plan, indent=2) + "\n")
    plans_path = f"/harness-local/slice/out/{snapshot}"
    (target / "index.html").write_text(
        PAGE.format(
            snapshot=snapshot,
            plans=plans_path,
            surface=SURFACE.format(plans=plans_path),
        )
    )

    drawn_rows = [
        block
        for page in plans["a4"]["pages"]
        for region in page.get("regions", ())
        for block in region.get("blocks", {}).get("body", ())
    ]
    return {
        "snapshot": snapshot,
        "origin": origin,
        "lead": contract.lead.item,
        "pages": [(page.number, page.role) for page in contract.pages],
        "blocks_in_source": sum(1 for row in ledger.reading if row.kind != "image"),
        "blocks_printed": sum(1 for row in drawn_rows if row["kind"] != "image"),
        "pictures_occurrences": [row.occurrence for row in ledger.pictures],
        "pictures_drawn": [row.get("occurrence") for row in drawn_rows if row["kind"] == "image"],
        "repeats": [repeat.device for repeat in ledger.repeats],
        "omissions": [row.item for row in ledger.omissions],
        "devices": {
            name: f"{device.reason.code}" + ("" if device.used else " (withheld)")
            for name, device in {**contract.devices, **contract.structure}.items()
        },
        "drawn": drawn_reports,
        "findings": findings,
    }


def main(argv: list[str]) -> int:
    report = [build(snapshot) for snapshot in (argv or ["synthetic"])]
    print(json.dumps(report, indent=2))
    return 0 if all(not row["findings"] for row in report) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
