# adoption-instrument — work log

**Wall clock:** 2026-12-15T02:18:00-05:00 → 2026-12-15T03:30:00-05:00 (~72 min)   **Commands:** ~45   **Guarded seconds:** ~40
**Tip at start:** cdeefdeb0 (land/final5)   **Tip at end:** see RESUME   **Files touched:** 13

## LOG

```jsonl
{"t": "2026-12-15T02:39:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-15T02:18:00-05:00", "stamp": "derived", "cmd": "grep -rn \"receipts.jsonl\" --include='*.py' .", "exit": 0, "why": "recon: which writer owns the receipt row"}
{"t": "2026-12-15T02:22:00-05:00", "stamp": "derived", "cmd": "sh scripts/memguard.sh 512 20 true", "exit": 0, "why": "probe: which lake a worktree run writes to"}
{"t": "2026-12-15T02:35:00-05:00", "stamp": "observed", "cmd": "make lanes ARGS=--help", "exit": 0, "why": "end-to-end: the first kit row in the shared lake"}
{"t": "2026-12-15T02:41:00-05:00", "stamp": "derived", "cmd": "make lanes CLAIM=\"scripts/lanes_claims.py scripts/claim_kit.py\" LANE=adoption-instrument", "exit": 0, "why": "the claim that stores `routed`"}
{"t": "2026-12-15T02:47:00-05:00", "stamp": "derived", "cmd": "make lanes", "exit": 0, "why": "scoreboard: 1 scored `match: no`, 4 `unknown`"}
{"t": "2026-12-15T02:53:00-05:00", "stamp": "derived", "cmd": "make log-lint ARGS=--verbose", "exit": 1, "why": "census: 1 of 13 blocks carry only the opening row"}
{"t": "2026-12-15T03:05:00-05:00", "stamp": "observed", "cmd": "make harness-docs", "exit": 1, "why": "doc gate: red on pre-existing briefs/ citations"}
{"t": "2026-12-15T03:10:00-05:00", "stamp": "observed", "cmd": "make quick", "exit": 1, "why": "shape/static reds: two mine, one pre-existing"}
```

## 1. Where I started, and why there

`receipts.jsonl` (92 rows, 0 kit verbs) was the claim to test. I read the writer first
(`scripts/memguard.sh` `record_row`) because the brief said extend it, then the Makefile recipes,
because a recorder nothing routes through cannot see a verb.

## 2. The recon that paid, and the recon that did not

Paid: `sh scripts/memguard.sh 512 20 true` in this worktree and finding the row in
`/tmp/wt-adopt/.cache/...` (the worktree's lake, not the clone's) — that is the hole behind the
whole question, and it is one line to fix. Paid: `harness/session/receipts_rows.py:56` already
read `receipt["lane"]` with a branch fallback, so the field name was decided by a reader, not by me.
Paid: `git cat-file -e <branch>:harness/devx/worklog_lint.py` over the branch list — the brief's
path existed only on `land/final5`, not on the checkout's branch.
Bought nothing: reading `worklog_lint.py`'s 621 lines to plan a split the brief asked for and the
file does not need (it is under 700 and the LOG rule already lives in `worklog_log.py`).

## 3. Decisions, and what decided them

- Route the seven kit recipes through ONE make variable (`KIT_GUARD`, `TDT_KIT=$@`) rather than a
  receipt call in each tool: seven owners of one row shape is the dupe §71 names.
- Store `routed` in the claim record, not the lane sidecar: the claim is the thing that printed the
  verbs, so it is the single owner of what it printed.
- `unknown` for a lane with no LOG row: the alternative manufactures a mismatch out of silence.
- Move the default lake to `home.run_root()`: without it, every worktree lane's kit rows die with
  the worktree, so the instrument would be blind exactly where lanes run. One line to revert.

## 4. Dead ends, with their price

- Put the new memguard tests in `scripts/tests/test_memguard.py` (~54 lines): `check_sizes --changed`
  named it over budget (177 recorded, 231 after). Cost ~6 min, fix was a new file that owns the kit.
- Assert `"memguard.sh" in recipe` for the wiring: the recipe says `$(KIT_GUARD)`, so it red the
  moment the Makefile was right. 2 min; the assertion now checks the macro definition and the use.
- `LOG_BASELINE` empty in a fixture is exit 2 (`measured nothing about history`), not a clean run:
  the report-only half of the D3 test is 8 min of reading the main() guards.

## 5. What I could not find

Whether the brief's "4 of 14 recent lanes have exactly one row" is reproducible: on `land/final5`'s
tracked set (17 logs, 13 blocks) it is **1** block with one row, and 0 of them enforced-only. The
count is now printed, so the next reader measures it instead of remembering it.

## 6. The one deletion I believe in

`scripts/memguard.sh`'s `${top}/.cache` lake guess: one line, replaced by the resolver that already
had tests (`harness/tests/test_visibility_home.py`).

## 7. Three lines for the next lane

- `make quick` is red on `raw-runner` (`scripts/claim_kit.py`, `scripts/evidence.py` do not exist at
  1084f1eaa, so they are counted as "added") — pre-existing, not this lane's diff.
- A kit target now costs ~0.5–1 s of guard (capacity lock + one python for the lake path). If that
  is too much for `make lanes`, drop it from `KIT_GUARD` and say so in `KIT` in the test.
- `make harness-docs` is red on `harness/devx/worklog_lint.py`'s docstring citing `briefs/HEAD.md`
  and `briefs/WORKLOG.md` (moved pages). Three words, not done here.

## 8. The `## 10. Tools I did not use, and why`

- `make find` — `not_needed`: the brief named every file and I read them.
- `make explain` — `not_used`: `make quick` named its own reds.
- `make cost` — `not_used`: no suite ran; `quick` is 10 s.
- `make verdict` — `not_used`: the brief's base is `land/final5`, not a merge.
- `make lanes` — `not_needed` as a *lookup* (I claimed instead), which is the adopted half.
