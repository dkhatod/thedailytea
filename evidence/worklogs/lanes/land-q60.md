# land-q60 — work log

**Wall clock:** 2026-12-16T21:18:39-05:00 → (open)   **Commands:** n/a   **Guarded seconds:** unknown
**Tip at start:** `8abaa7ce6`   **Tip at end:** (open)   **Files touched:** 0

## LOG

```jsonl
{"t": "2026-12-16T21:18:39-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-16T21:19:00-05:00", "stamp": "observed", "cmd": "git fetch origin && git rev-parse origin/land/final5 lane/blind-selection-edges-pass2 && git merge-base", "exit": 0, "why": "re-derived: floor 8abaa7ce6, lane 0c8474e41, merge-base c7178e1f5; lane had already merged an older final5"}
{"t": "2026-12-16T21:20:00-05:00", "stamp": "observed", "cmd": "git coworktree add -b lane/land-q60 /tmp/wt-lq60 origin/land/final5", "exit": 0, "why": "own worktree; main checkout dirty and left alone"}
{"t": "2026-12-16T21:22:00-05:00", "stamp": "derived", "cmd": "git rebase --onto origin/land/final5 c7178e1f5 (13 non-merge commits)", "exit": 0, "why": "derived-only conflicts resolved to base: STATE.md, census.json, projection doc, report page, tip_stamps.json; report-only commit dropped empty"}
{"t": "2026-12-16T21:29:00-05:00", "stamp": "observed", "cmd": "uv run python scripts/rederive.py (dirty tree)", "exit": 0, "why": "census 95 universe; EXPECTED 170 and reachable 302 unchanged"}
{"t": "2026-12-16T21:31:00-05:00", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_projection_census.py", "exit": 1, "why": "3 doc drifts exposed: §3 line counts, §6 consumer rows, §6 wall-input count; fixed in projection doc, then 10 passed"}
{"t": "2026-12-16T21:34:00-05:00", "stamp": "observed", "cmd": "uv run python scripts/concepts.py --write", "exit": 0, "why": "ledger 1165 shared from 2610 (HEAD-measured); check red until committed"}
{"t": "2026-12-16T21:36:00-05:00", "stamp": "observed", "cmd": "uv run python scripts/check_sizes.py --write scripts/sabotage_catalogue.py", "exit": 0, "why": "shrunk budget recorded 262 -> 259; whole-tree --write had rewritten 593 rows and was reverted"}
{"t": "2026-12-16T21:39:00-05:00", "stamp": "observed", "cmd": "uv run python scripts/rederive.py (clean tree at 34bae5cbd)", "exit": 0, "why": "stamps re-read all four walls: sabotage 47/47 BITE exit 0, parameter-proofs 17/17, scenarios 49, parity 76 passed"}
{"t": "2026-12-16T21:45:00-05:00", "stamp": "observed", "cmd": "uv run python scripts/verify_changed.py --base 8abaa7ce6", "exit": 0, "why": "owner tests 415 passed, 1 skipped, 29 files selected, 256 s"}
{"t": "2026-12-16T21:50:00-05:00", "stamp": "observed", "cmd": "make verify-static-changed BASE=8abaa7ce6 && uv run python scripts/static_delta.py --base 8abaa7ce6 && make check-sizes-changed BASE=8abaa7ce6", "exit": 0, "why": "ruff/format/pyrefly 0; sizes 0 over; static_delta PASS"}
{"t": "2026-12-16T21:52:00-05:00", "stamp": "observed", "cmd": "uv run lint-imports", "exit": 1, "why": "12 kept, 1 broken: app.curated.flow -> app.curated.styles (pre-existing floor red, reported not fixed)"}
{"t": "2026-12-16T21:53:00-05:00", "stamp": "observed", "cmd": "make land-suite (clean tree at 6711f0d76)", "exit": 1, "why": "1 failed, 1860 passed, 4 skipped in 400.55 s: PINNED_WRITTEN_50 red — merge-only drift for scripts/tests/test_blind_inventory.py"}
{"t": "2026-12-16T22:01:00-05:00", "stamp": "observed", "cmd": "fix PINNED_WRITTEN_50 b113256a... in scripts/tests/test_check_sizes_write_tree.py; make land-suite (d6e0db7e1)", "exit": 0, "why": "1861 passed, 4 skipped, 0 failed, 377.3 s, auto workers, digest 49ef7d3a5072"}
{"t": "2026-12-16T22:08:00-05:00", "stamp": "observed", "cmd": "make land-check BASE=8abaa7ce6", "exit": 1, "why": "5 of 6 green; owner-tests red: test_view clean-page baseline expected 66 checks while the merged tree carries 70"}
{"t": "2026-12-16T22:11:00-05:00", "stamp": "observed", "cmd": "fix RECORDED_BASELINES tip-audit checks 66 -> 70 + projection §2/§7 + view test docstring; make walls-refresh", "exit": 0, "why": "census.json moved (sabotage input): re-read sabotage at 182e7cece — 47/47 BITE, exit 0"}
{"t": "2026-12-16T22:15:00-05:00", "stamp": "observed", "cmd": "make land-suite (clean tree at 01a35d874)", "exit": 0, "why": "1861 passed, 4 skipped, 0 failed, 328.5 s, auto workers, digest 56b166292a46"}
```

## 1. Where I started, and why there

`git fetch origin` then `git rev-parse origin/land/final5 lane/blind-selection-edges-pass2` →
`8abaa7ce6` and `0c8474e41`; merge-base `c7178e1f5` because the lane had already merged an older
`final5` (its own 13 non-merge commits sit either side of that merge). Worktree `/tmp/wt-lq60` via
`git coworktree add -b lane/land-q60 /tmp/wt-lq60 origin/land/final5`; rebased onto
`origin/land/final5` from `c7178e1f5`, leaving the reviewed lane branch untouched (backup ref
`backup/blind-pass2`).

## 2. The recon that paid, and the recon that did not

- `git diff --name-only` for each of the 13 commits before rebasing named exactly which commits were
  derived-only (`414bf2990` census, `7533740ac` report, `cd1474285` pins, `fefdb61cf` walls,
  `0c8474e41` walls) and which carried code, so each conflict was resolved by class rather than
  guessed.
- `git show origin/land/final5:...` vs `HEAD:...` for `size_budgets.json` and
  `test_check_sizes_write_tree.py` proved the whole-tree `--write` side effects (593 rows) were not
  mutation and that only `scripts/sabotage_catalogue.py` had shrunk (262 → 259).
- Did not pay: a broad grep for `PINNED_WRITTEN_50`/concepts; the owning test's own `next:` lines
  answered faster.

## 3. Decisions, and what decided them

- Conflicted derived files were resolved to the base (`--ours`) during rebase and re-derived once at
  the rebased tip: `evidence/projection/census.json`, `docs/projection-layer-design.md` §3/§6,
  `docs/concepts.md`, `harness/report/report.{md,html}`, `scripts/tip_stamps.json`. `blame` /
  re-derive, never merge lane's old tree numbers.
- `scripts/sabotage_catalogue.py` shrank past its recorded budget (262 → 259) when the lane moved
  `GUARD_GLOBS` into `sabotage_catalogue_gates.py`; recorded with the filtered `--write` for that
  one file, as earlier landings did for shrunk budgets.
- Re-pinned `PINNED_WRITTEN_50` to the merged written-≥50 set (`b113256a…`): the branch adds
  `scripts/tests/test_blind_inventory.py` to `final5`'s set. Comment updated without adding a line
  so the file stays under 50 lines.

## 4. Dead ends, with their price

- Running `check_sizes.py --write` with no paths rewrote 593 rows (dropped 247 sub-50 rows, added
  342 unrecorded ≥50 rows). Reverted; one filtered write cost 1.6 s vs the 0.2 s check.
- The first `make land-suite` missed `PINNED_WRITTEN_50` in the test: the test fails at
  `changed == {}` (line 44) before reaching the written-name hash (line 48); the red surfaced only
  when `sabotage_catalogue.py`'s row was recorded. One suite run (400.55 s) paid for it.
- `concepts.py --write` measures `HEAD`, not the working tree; checking before committing always
  looks stale. Committing the ledger first is the cheap fix (0 extra runs).
- A stale wall adds a `sha` finding to `tip-audit`'s denominator (71 findings while stale vs 70
  clean); the count is 70 once all four walls read `ok`.

## 5. What I could not find

Nothing missing. `make evidence` exists at this base; `base-reds-2` has not landed, so the
`lint-imports` flow → styles break is still pre-existing and reported.

## 6. Where I waited

`make land-suite` ran three times (400.55 s red, 377.3 s green, 328.5 s green) because two
merge-only reds were fixed forward after the first green receipt; `make walls-refresh` was run
twice (all four walls at `34bae5cbd`, then `sabotage` alone at `182e7cece` because
`evidence/projection/census.json` is in sabotage's declared inputs).

## 7. What I would delete, and what I would keep

Keep the `PINNED_WRITTEN_50` and `RECORDED_BASELINES` pins: both caught real merge-only drift the
owning tests would otherwise have missed. I would delete the unguarded whole-tree `--write` default
from `check_sizes.py` (or make it require `--all`), because it silently rewrites 593 unrelated rows
when a lane only meant to record one shrink.

## 8. What I would tell the next lane, in three lines

- Resolve every conflicted derived file to the base during rebase and re-derive once at the tip;
  do not try to merge lane's old census/doc pins.
- After rebasing a lane onto `final5`, check `PINNED_WRITTEN_50` and `RECORDED_BASELINES`
  (`tip-audit checks`) by hand before the first `make land-suite`: both are merge-only reds that
  only fire on a clean tree with a fresh receipt.
- Write `STATE.md` and this worklog **before** the final `make land-suite`: both are tracked files
  and the receipt digest covers them, so writing them after the receipt costs a full re-run.

## Estimates (evidenced | unevidenced)

- Rebase conflicts are derived-only (evidenced: 5 conflict files, all derived; no code conflict).
- Parallel `make land-suite` at this tip ~330–400 s at auto workers (evidenced: 400.55 / 377.3 /
  328.5 s).
- `make walls-refresh` after the rebase re-reads all four walls (~180 s) and a moved `census.json`
  stales sabotage alone (~132 s) (evidenced: 181.9 s and 131.6 s).

## 10. Tools I did not use, and why
- `make find` — `not_needed`: the brief named the lane, the base and the owning tests.
- `make explain` — `not_used`: the reds named their own repair commands (`make walls-refresh`,
  `make land-suite`).
- `make cost` — `not_run`: heavy commands were priced from their own receipts (land-suite 328–400 s,
  walls 132–182 s).
- `make verdict` — `not_needed`: `make land-check` and the owning tests answered "is this red mine";
  the one pre-existing red was attributed with `git diff` against the base.
- `make lanes` — `not_needed`: own worktree `/tmp/wt-lq60` on a fresh branch; the main checkout was
  never touched.

## 11. What I got wrong, and what caught it
I ran the first `make land-suite` before checking `PINNED_WRITTEN_50` (merge-only drift), then
committed a green receipt before fixing `RECORDED_BASELINES`'s `tip-audit checks` (66 → 70), so the
receipt went stale twice and cost two extra suite runs. The owning tests (`test_check_sizes_write_tree`,
`test_view`, `test_projection_census`) named both drifts, and the worklog+STATE commit before the
final suite avoids the same cost next time.
