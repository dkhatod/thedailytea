# refresh-decisions-1-pass2 — work log

**Wall clock:** 2026-12-17T12:45:00-05:00 → (open)   **Commands:** 0   **Guarded seconds:** unknown
**Tip at start:** 34d5c55b4   **Tip at end:** open   **Files touched:** open

## LOG

```jsonl
{"t": "2026-12-17T12:45:00-05:00", "stamp": "observed", "why": "lane start; merged lane/refresh-decisions-1 @ 0b368a6c6 onto origin/land/final5 34d5c55b4 (8 derived conflicts: tip kept, CLASSES union) at 6eff7e829"}
```

## 1. Where I started, and why there

merged lane/refresh-decisions-1 (stacked on refresh-10x-1) onto the current land/final5 tip
34d5c55b4; the 8 conflicts were derived (STATE, projection doc, census.json, census.py,
census_classes.py, rederive.py, tip_stamps.json, view.py) and resolved to the tip with the
CLASSES union (land_train + grab_probe rows); re-derive follows the fixes.

## 2. The recon that paid, and the recon that did not

(open)

## 9. Honest numbers

(open)
