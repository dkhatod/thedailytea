# quick-honest — work log

**Wall clock:** 2026-12-15T00:22:02-05:00 → (open)   **Commands:** 7   **Guarded seconds:** 200
**Tip at start:** cdeefdeb0   **Tip at end:** cdeefdeb0   **Files touched:** 0
**Claim:** `scripts/quick.py`, `scripts/quick_affected.py`, `scripts/tests/test_quick.py`

## LOG

```jsonl
{"t": "2026-12-15T00:22:02-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-15T00:29:00-05:00", "cmd": "/tmp/cap.sh 200 make quick", "rc": 1, "bytes": 18274, "stamp": "observed", "why": "the baseline line this lane must change: `affected 15.0 s of 15 s over-promise RED`, `affected: capped (40 of 346 node(s))`"}
```

## 1. Where I started, and why there

At the caller: the line a lane reads is `render()`'s stage row in `scripts/quick.py`, and it carries
*seconds*, *promise*, *over-promise* and *state* — never how much of the selection ran. The fact the
brief says is missing (`40 of 346`) **does exist** in `quick_affected.select`, but as a
`stage.detail` entry indented four spaces below the row, on a line whose verb is `capped` rather than
`partial`. Measured at `cdeefdeb0` with my own dirty tree:

```
  affected  15.0 s  of   15 s over-promise  RED
    affected: capped (40 of 346 node(s); `make test-visible` runs the rest)
    ran 40 selected test(s) —
    RED: affected — killed at its 13 s timeout with 40 selected test(s) — …
quick: exit 1 — red, 4 red(s), 23.7 s of 60 s
```

Three facts on that page and none on the row: the count cap, the alphabetical order, and the fact
that the stage proved **nothing** because its child was killed and `harness/core/proc.py:80-81`
returns `Ran(TIMEOUT, empty, empty)` — every stream discarded.

**The baseline carries three reds that are not this lane's**: `raw-runner` (scripts/claim_kit.py,
scripts/evidence.py), pyrefly on a backend contract's return type, and `size: 12 file(s) over the
hard ceiling`. They are reproduced below against the base commit before any claim of green.

## 2. The recon that paid, and the recon that did not

## 3. Decisions, and what decided them

## 4. Dead ends, with their price

## 5. What I could not find

## 6. Where I waited

## 7. What I would delete, and what I would keep

## 8. What I would tell the next lane, in three lines
