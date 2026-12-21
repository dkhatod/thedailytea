# lane/base-reds-2 — two pre-existing tip reds: the flow contract and prune-2's budgets

**Base:** `origin/land/final5` = `8c4d8e04f` (brief named `8c4d8e04f or later`; the fetch matched it).
**Branch:** `lane/base-reds-2` in `/tmp/wt-br2` (fresh worktree; an older `lane/base-reds-2` from
16 Dec 00:43 was preserved as `lane/base-reds-2.prev` — do not confuse them).
**Reckoning:** ~35 min, 4 commits (2 fixes, worklog, re-derive).

## Where I started

The brief pointed at the `surface-prune` report (`06df31b5`) and named two reds at the clean base
`b88af8a04`. I re-measured at the actual tip `8c4d8e04f` (72 landings later): both were still red.

## Red 1 — imports: `The curated flow pours with the typesetter only`

**What it was.** `uv run lint-imports` at `8c4d8e04f`: **12 kept, 1 broken** —
`app.curated.flow is not allowed to import app.curated.styles: app.curated.flow.page_air ->
app.curated.styles (l.72)`. The import is a lazy `from app.curated.styles import load_style` inside
`law_share()` in `backend/app/curated/flow/page_air.py`, added by `lane/empty-owner` (`a5d7db4ba`,
merged as `a5d7db4ba` / `feat(air)`: "empty gets one owner"). It was the *only* flow module
reaching the style loader; every other flow function already takes `style: Style`.

**Owner and ruling.** `pyproject.toml` contract "The curated flow pours with the typesetter only"
forbids `app.curated.flow -> app.curated.styles`, and ADR-0088 §8's table gives `curated.flow`
`contracts`, `typeset` only; the contract comment itself says flow "reads the style as a validated
contract, never as data or code". So this is a real code violation, not a stale contract: I did not
amend the contract or add an allowance. The fix is the smallest honest one — `law_share(style: Style)`
now requires the caller's `Style` (the validated contract), and flow no longer imports the loader.
`backend/tests/page_air.py` owns the stock-style default for fixture arms the same way its
`frame_of` already does; `test_curated_page_air_owner.py` passes `STYLE` where it used to call
`law_share()` bare. Nothing about the law's number moved (the style row still owns it; a style that
moves `page.slack_max_share` moves `law_share`).

**Red-before / green-after.** `lint-imports` 12 kept / 1 broken -> **13 kept / 0 broken**
(672 files, 3056 dependencies). Owning tests (`test_curated_page_air.py`,
`test_curated_page_air_measured.py`, `test_curated_page_air_owner.py`): **14 passed** (2 v slow
measured-night nodes, 125 s). Fix commit `62fc08369`.

## Red 2 — `scripts/tests/test_check_sizes_write_tree.py`

**What it was.** On the clean base, the test reds:
`changed == {'backend/tests/test_layout_look_width.py': (337, 332), 'backend/tests/test_picture_facts_10.py': (159, 131)}`.
`lane/prune-2` deleted one test from each file and landed (`b88af8a04`) without re-deriving their
recorded rows. Re-running after the budget fix exposed a second stale expected value in the same
test: `PINNED_WRITTEN_50 905bd073 != 81d23bb7` — the written >=50 name set has grown to 1742 names
since `scripts-roles` re-pinned it, and `PINNED_WRITTEN_50` is the pin that follows the tree.

**Owner and fix.**
- Budgets: `uv run python scripts/check_sizes.py --write backend/tests/test_layout_look_width.py
  backend/tests/test_picture_facts_10.py` -> `size: budgets recorded for 2 file(s) (filtered to 2
  path(s); other budgets untouched)`; rows 337->332, 159->131. **Scoped on purpose:** whole-tree
  `--write` also strips the 247 stale <50 rows (a 568-line unrelated diff), the same rejection
  `evidence/worklogs/lanes/followups-1.md` recorded.
- Pin: re-derived from the test's own written-set hash (the owner tool's output): `PINNED_WRITTEN_50`
  905bd073 -> 81d23bb7; `PINNED_ROWS_50` unchanged (`f5a7ab00`, recorded names did not move).

**Red-before / green-after.** `test_check_sizes_write_tree.py`: 1 failed -> **1 passed**; the six
check_sizes test files **39 passed** (4.9 s). Fix commit `dbecb75a3`.

## Base reds I saw (clean worktree at `8c4d8e04f`) — not mine

`make quick BASE=8c4d8e04f` (12.5 s, exit 1): `shape` RED `page-currency` — 4 pages STALE
(`docs/art-direction.md`, `docs/data-model.md`, `docs/extension-seams.md`,
`docs/postgres-architecture.md`, all verified 2026-12-13/14 against 16 Dec moves); `shape` RED
`ledger` — `AssertionError: assert 1 == 0` (page-currency/ledger are `base-reds-fix`, unmerged);
`sizes` RED — `size: name a base to measure the branch` even though quick passed
`--changed 8c4d8e04f`: `check_sizes.py:264`'s refusal guard checks `not args.base` but not
`args.changed`, so a clean tree + `--changed BASE` is refused (a quick/check_sizes interaction defect
on the clean base, not this lane's red; worth a small fix in a later lane).

`make verify-changed BASE=8c4d8e04f` (clean tree): exit 0 — no python differs so the static stage is
the whole answer; the doc-freshness notice lists the same 4 STALE pages.

Targeted probes: `lint-imports` broken (fixed here); `test_check_sizes_write_tree.py` failed (fixed
here); `scripts/tests/test_law_check.py` **still red** on LAW-QUEUE §82 pin `9c0ab736f` not present
(owned by `lane/law-log-reds`, `4b7201ff`, left alone as the brief said).

## Recon that paid and recon that did not

- Paid: `git log -S 'app.curated.styles' -- backend/app/curated/flow/` named the exact commit
  (`af675924f` in `lane/empty-owner`) in one call; `evidence/worklogs/lanes/followups-1.md` showed
  the scoped `--write` convention and the whole-tree rejection, saving a 568-line accidental diff.
- Did not pay: reading the whole ADR (only §8's table and the contract comment were load-bearing);
  trying whole-tree `check_sizes --write` first (reverted — 333-/250-line diff of unrelated rows).

## What I could not find / where I waited

- No production caller of `law_share()` exists (only tests and `docs/concepts.md`'s generated row),
  so changing its signature is test-only in reach; `docs/concepts.md`'s description still matches.
- Waited 10 s on `capacity` before the tests stage (other lanes held 4/4 CPU); the measured-night
  tests themselves take ~2 min and are the only slow nodes (timeout guard printed once at 60 s, dead
  within the 300 s deadline).

## The one deletion I believe in

None in this lane: both fixes are minimal edits (one lazy import removed, one signature tightened,
two budget rows + one pin re-derived). Nothing deleted.

## Three lines for the next lane

1. `lint-imports` is not run by `verify-changed`; run it directly when touching `backend/app/curated/`.
2. `test_check_sizes_write_tree.py` has TWO expectations: the recorded >=50 rows and
   `PINNED_WRITTEN_50` (the written set follows the tree). Fix budgets with scoped `--write <paths>`,
   then re-derive the written pin from the test's failure message.
3. `make quick BASE=<sha>` on a clean tree reds its `sizes` stage because `check_sizes.py`'s refusal
   guard ignores `--changed`; that is pre-existing, not your lane.

## Estimates

- "two pre-existing reds" (brief): **evidenced** — both reproduced; the second needed two changes
  (rows + written pin), which the brief's "expected values" hinted at.
- "~15 min" for this work: **unevidenced** but the fix commits took ~25 min including the 125 s
  measured-night run and the 150 s `verify-changed` run.

## 10. Tools I did not use, and why

- `make find` — not_used: the two reds named their files directly (`pyproject.toml`,
  `test_check_sizes_write_tree.py`); `git grep`/`git log -S` were narrower.
- `make explain` — not_used: the contract's own comment + ADR-0088 §8 stated the rule; no gate
  vocabulary lookup needed.
- `make cost` — not_used: `verify-changed` printed the cap and the measured night's 125 s fit the
  known 300 s per-test deadline.
- `make verdict` — not_used: the task was two named reds, not a red/not-mine adjudication.
- `make lanes` — not_used: no other lane claimed these files (`size_budgets.json` last moved by a
  landed queue).

## LOG

```jsonl
{"t": "2026-12-16T14:06:43-0500", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-16T14:06:43-0500", "stamp": "derived", "why": "base probe at clean 8c4d8e04f: lint-imports 12 kept 1 broken (flow.page_air -> curated.styles l.72); pytest scripts/tests/test_check_sizes_write_tree.py 1 failed (337 vs 332, 159 vs 131); test_law_check.py 1 failed (§82 pin 9c0ab736f); make quick BASE=8c4d8e04f 3 reds (page-currency, ledger, sizes guard)"}
{"t": "2026-12-16T14:06:43-0500", "stamp": "derived", "why": "fix 1 committed 62fc08369: law_share(style: Style), no curated.styles import from flow; lint-imports 13 kept 0 broken; owning tests 14 passed"}
{"t": "2026-12-16T14:06:43-0500", "stamp": "derived", "why": "fix 2 committed dbecb75a3: scoped check_sizes --write two paths (332, 131), PINNED_WRITTEN_50 -> 81d23bb7; test_check_sizes_write_tree.py 1 passed, check_sizes suite 39 passed"}
{"t": "2026-12-16T14:06:43-0500", "stamp": "derived", "why": "make verify-changed BASE=8c4d8e04f green (4 files selected, 15 passed, 150.9 s); check_sizes --changed 0 over budget/ceiling; verify-static-delta BASE=8c4d8e04f PASS 0/0/0"}
```
