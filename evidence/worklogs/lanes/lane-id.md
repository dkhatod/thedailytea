# lane-id — work log

**Wall clock:** 2026-12-15T22:40:00Z → (open)   **Commands:** see LOG   **Guarded seconds:** see LOG
**Tip at start:** 14b391fd3 (land/final5)   **Tip at end:** this branch   **Files touched:** see report

## LOG

```jsonl
{"t": "2026-12-15T22:40:00Z", "stamp": "observed", "why": "lane start"}
```

## 1. Where I started, and why there

The row writer first (`scripts/memguard.sh` `record_row`) and the lake it feeds, because the
brief's claim is that a lane's work is unattributable: 673 rows in
`/Users/dkat/Documents/cs/tea-pgstack/.cache/tdt-visibility/runs/receipts.jsonl`, 57 with
`branch:"HEAD"`, 22 on a `lane/*` branch with `lane:null`, and **0** with `wait_s`.

## 2. The recon that paid, and the recon that did not

Paid: reading the row on `land/final5` before designing — `TDT_LANE` and the `lane/<name>` branch
fallback already existed (commit 6e0125c79), so two thirds of the brief's build item 1 was already
on this base. Paid: `wc -l harness/tests/test_capacity.py` (669 of the 700 ceiling) — it prices
where a new test can live. Paid: `git grep -n 'trial-report' land/final5 -- .` — the target exists
only on `land/final5`, not on the other checkout's HEAD.

## 3. Decisions

(to be filled at the evidence exit)

## 4. Dead ends, with their price

(to be filled at the evidence exit)

## 5. Three lines for the next lane

(to be filled at the evidence exit)
