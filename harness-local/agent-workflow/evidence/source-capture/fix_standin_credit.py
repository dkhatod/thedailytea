"""Correct the cached stand-in's credit label locally; no network, no new bytes."""

from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHE = HERE.parents[2] / "image-cache/source-capture"
LEDGER = HERE / "image-cache-ledger.json"
NEW_CREDIT = "Image: BBC Good Food (stand-in for a future food-recipe source)"

ledger = json.loads(LEDGER.read_text())
changed = 0
for entry in ledger["files"]:
    if "images.immediate.co.uk" in entry["url"]:
        entry["credit"] = NEW_CREDIT
        changed += 1
        sidecar = CACHE / f"{entry['sha256']}.jpg.json"
        if sidecar.exists():
            side = json.loads(sidecar.read_text())
            side["credit"] = NEW_CREDIT
            sidecar.write_text(json.dumps(side, indent=2, ensure_ascii=False) + "\n")
LEDGER.write_text(json.dumps(ledger, indent=2, ensure_ascii=False) + "\n")
print(f"credits_updated={changed}")
