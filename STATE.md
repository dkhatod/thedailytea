# STATE — lane/tables-verify

**Where this lane ends:** `6166cc02d` (lane/tables-shape-b) + this lane's commits. Not a code lane:
the **landing pack** is the deliverable.

**PACK:** `/Users/dkat/Documents/cs/tea-pgstack/harness-local/agent-workflow/evidence/tables-shape-b/`
- `LANDING.md` — PATCH · COMMITS · NUMBERS · PARTS · PROOF · TRAPS · LEFTOVER
- `tables-shape-b.patch` — 25 patches, parent `1084f1eaa`, 293 504 B

**WORKLOG:** `evidence/worklogs/lanes/tables-verify.md` (the author's `tables-shape-b.md`
**does not exist** — that is finding #1).

## The four gates (base `1084f1eaa`, re-run by this lane)

    static_delta --base 1084f1eaa   → PASS — 0 introduced on ruff/format/pyrefly/sizes
                                      (pyrefly also 14 fixed vs the base)
    check_sizes --changed 1084f1eaa → 18 changed, 0 over budget, 4 over ceiling
    ruff check + ruff format --check (15 files) → All checks passed! / 15 already formatted
    pyrefly check (6 moved/new files)           → 0 errors

## Tests

    35 table tests (parse+draw+pipeline) → 35 passed in 0.90s
     8 width tests                       → 8 passed in 5.09s
    11 consumer files, 207 collected     → 202 passed, 5 skipped in 319.15s

## Render (reproduced cheaply, no compose)

    measure_tables.py: base 68 blocks (0 table) → tip 1 block ["table"]
    883 px at BOTH a4(646) and phone(330) · 17 ruled parts {1,2} px · 16 rows
    NOTE: stacked:false at 330 px — the phone measure does NOT reflow (pack TRAP T1)

## The author's stopped `verify-fast` — recovered (pack TRAP T10)

Its log survived at `/tmp/pi-bg/j319-1797273911748.log`:

    stage suite: exit 2
    counts={"failed":1,...,"passed":1723,"not_run":5229}  at 167 752 ms (cut, not finished)
    failure: backend/tests/test_curated_style_fixture.py:368  {code: assertion}
    stage frontend: exit 0 (svelte-check 0 errors, 3 warnings)
    verify-stages: 1 of 4 gated stage(s) red: suite (exit 2)

NOT this branch's: the same test fails identically on base 1084f1eaa
(1 failed, 33 deselected; same 4 offenders incl. `{item.deck}` in a cover lead).

## Three things the author got wrong (pack §"What this lane found wrong")

1. 25 commits, not 24.
2. `flow/pieces.py` was **694 at base — under the 700 ceiling — and this branch took it to 701**;
   `check_sizes` calls it "named debt, not growth" and that is false (pack TRAP T5).
3. Its promised work log `evidence/worklogs/lanes/tables-shape-b.md` does not exist.

## Missing on this base

`make evidence REL=` → **No rule to make target 'evidence'**. Used the absolute path (changelog #6/#7).
`timeout`/`gtimeout` absent → `/tmp/tmo` (`perl -e 'alarm N; exec @ARGV'`).

## Last thing that worked

    /tmp/tmo 300 git coworktree add /tmp/wt-tverify -b lane/tables-verify lane/tables-shape-b
    /tmp/tmo 1200 .venv/bin/python -m pytest <11 files> -q --timeout=180
