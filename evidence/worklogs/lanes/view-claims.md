# view-claims — work log

**Wall clock:** 2026-12-16T11:08:35-05:00 → (open)   **Commands:** 1   **Guarded seconds:** unknown
**Tip at start:** 97479997c   **Tip at end:** 97479997c   **Files touched:** 0

## LOG

```jsonl
{"t": "2026-12-16T11:08:35-05:00", "stamp": "observed", "cmd": "make lane-start LANE=view-claims", "exit": 0, "why": "lane start"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python -m pytest scripts/tests/test_view_claims.py -q", "exit": 1, "why": "red first: claims view absent (6 failed)"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python scripts/view.py claims --full > /tmp/vc.out; uv run python harness/bin/claims.py > /tmp/cc.out; cmp /tmp/vc.out /tmp/cc.out; wc -c /tmp/vc.out", "exit": 0, "why": "byte-identity: 504 B"}
{"t": null, "stamp": "none", "cmd": "uv run python evidence/projection/census.py", "exit": 0, "why": "census re-derive: view.py 405 L, ir +claims/lanes_ledger, tip-audit consumers 47/24/3/10/10 (base drift at 97479997c also re-derived)"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python -m pytest scripts/tests/test_projection_census.py -q", "exit": 0, "why": "10 passed"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/pyrefly check . --project-excludes harness-local/\\*\\* --project-excludes frontend/scripts/\\*\\*", "exit": 0, "why": "0 / 0 / 0"}
```

## 1. Where I started, and why there

`origin/land/final5` at `97479997c`, which already carries `scripts/view.py` with `census`,
`walls`, `failures`. Design §4 lists 13 named views (the brief says 12): `walls`, `config`,
`census`, `failures`, `reviews`, `claims`, `adoption`, `taxonomy`, `index`, `upkeep`, `facts`,
`verdict`, `report`. Done before this lane: `census` (folds 5), `walls` (2), `failures` (2).
Chosen next: **`claims`** -- folds `harness/bin/claims.py` + `scripts/lanes.py` (2 orphans), reads
`claims.jsonl`, the tracked store the brief names as corruptible; `--file` lets a real temp-root
copy be corrupted with no mock.


## 2. The recon that paid, and the recon that did not

## 3. Decisions, and what decided them

## 4. Dead ends, with their price

## 5. What I could not find

## 6. Where I waited

## 7. What I would delete, and what I would keep

## 8. What I would tell the next lane, in three lines
