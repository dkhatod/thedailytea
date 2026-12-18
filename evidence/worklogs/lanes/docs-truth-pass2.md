# docs-truth-pass2 — work log

**Wall clock:** 2026-12-16T15:13:12-05:00 → 2026-12-16T15:25:00-05:00   **Commands:** 3   **Guarded seconds:** unknown
**Tip at start:** 4916eeb55   **Tip at end:** 8f7c918e8   **Files touched:** 26

## LOG

```jsonl
{"t": "2026-12-16T15:13:12-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-16T15:13:30-05:00", "stamp": "observed", "cmd": "grep -qE '^(RULE = |def start_sha)' scripts/base_refusal.py", "exit": 0, "why": "confirm base_refusal owns the rule and start_sha before fixing the changelog owner"}
{"t": "2026-12-16T15:14:05-05:00", "stamp": "observed", "cmd": "make -n check-sizes-delta; make -n check-sizes-changed", "exit": 0, "why": "see the Makefile still passing origin/main as the default base"}
{"t": "2026-12-16T15:16:30-05:00", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_base_refusal.py ... (13 red tests)", "exit": 1, "why": "red-first: new refusal and wiring tests fail on the lane/docs-truth tip"}
```

## 1. Where I started, and why there

The brief pointed at `reviews/docs-truth.json` and the tip of `lane/docs-truth` (`4916eeb55`). I read all five
blockers first, then built the five proofs as commands; the wrong-owner grep and the Makefile dry runs were the
two quickest re-derivations.

## 2. The recon that paid, and the recon that did not

`grep -R origin/main` over `scripts/`, `Makefile` and `docs/harness` showed which statements were historical
examples and which were live defaults (lines 83, 287, 302 of the Makefile; `static_delta.py` docstring).
`git rev-parse --abbrev-ref @{upstream}` in the lane worktree exited 128, confirming the no-upstream case at
the real tree rather than only in a fixture.

## 3. Decisions, and what decided them

- Block 2: prefix the card recipe with `@` (one character, stdout becomes the block) **and** state the exact
  equality in changelog 45 (`make card` stdout == `HEAD.md` block; `make help` adds one pointer line), because
  `test_tool_inventory.py::test_first_minute` pins the pointer line.
- Block 3: keep the honest pointer over widening `.worktreeinclude`; the rule says trial state does not travel
  into lane worktrees. README now names the shared main checkout and says a lane asks the manager.
- Block 4: `verdict_base.UPSTREAM = "@{upstream}"` (the integration ref the rule names) and `merge_base()`
  delegates to `base_refusal.start_sha()`; no hard-coded branch name, no second owner. Makefile gates pass
  `BASE=<sha>` only when typed; `check_sizes.py` and `static_changed.py` call `start_sha()`.

## 4. Dead ends, with their price

`uv run python scripts/check_sizes.py --write` was tried as a way to record two shrinks; it dropped every
under-50-line entry from `size_budgets.json` (a 584-line diff), so it was reverted and only the two lowered
budgets were edited. Cost ~2 minutes and a `git diff --stat` check.

## 5. What I could not find

No file in the tracked changelog carries the stale `8,098 B` figure; it exists only in commit `244adb7c8`'s
immutable message. `wc -c docs/harness/HEAD.md` is `8052`.

## 6. Where I waited

`make verify-changed BASE=4916eeb55` waited ~14 s for the shared capacity gate and then ran 45 selected test
files (248.5 s); its only reds were three tip-audit staleness tests caused by the Makefile move, cleared by
`make walls-refresh` (the input moved).

## 7. What I would delete, and what I would keep

Delete the default `BASE ?= origin/main` pattern entirely; keep `base_refusal.no_start()` as the single refusal
sentence so no gate can drift back to a failing advice command.

## 8. What I would tell the next lane, in three lines

Run `git rev-parse --abbrev-ref @{upstream}` first: a lane cut from a local branch has no upstream and every
gate now refuses exit 2 until you type `BASE=<sha>`. Check sizes before editing budget-tight files — several sit
at 100 %. Re-run `make tip-audit ARGS=--require-tip` after any Makefile edit.

## 9. Honest numbers

- Saved: one 584-line accidental budgets diff, reverted (evidenced: `git diff --stat`).
- Lost: ~4 minutes to the stale-wall red in the first verify-changed run (evidenced: `/tmp/vc.out`).

> §10 backfilled by `ci-green-after-land76-1` (make log-lint red at 3b048f13b): the lane wrote none; values are `not_known` unless the worklog records the verb.

## 10. Tools I did not use, and why

- `make find` — not_known: the lane worklog records no use of it.
- `make explain` — not_known: the lane worklog records no use of it.
- `make cost` — not_known: the lane worklog records no use of it.
- `make verdict` — not_known: the lane worklog records no use of it.
- `make lanes` — not_known: the lane worklog records no use of it.
