# curated-more-source-truth-1-pass4 — work log

## LOG

```jsonl
{"t": "2026-12-19T07:28:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/curated-more-source-truth-1-pass4 /tmp/wt-more1p4 lane/curated-more-source-truth-1-pass3", "exit": 0, "why": "worktree /tmp/wt-more1p4 at fd7e4d733; corpus present from pass3 lineage"}
{"t": null, "stamp": "none", "cmd": "cd /tmp/wt-more1p4 && uv run python scripts/report.py --check", "exit": 1, "why": "baseline drift: committed static delta row says 1205 fixed by this tree; live 0 fixed by this tree"}
{"t": null, "stamp": "none", "cmd": "cd /tmp/wt-more1p4 && uv run python scripts/static_delta.py --base origin/main", "exit": 0, "why": "clean fd7e4d733: 0 introduced / 0 pre-existing / 0 fixed for ruff, format, pyrefly and sizes; origin/main a66d9d7d5"}
{"t": null, "stamp": "none", "cmd": "git reflog wt-more1p3; git show --stat fef16efe1 d61ffc7d4 fd7e4d733; uv cache editable entries 06:41-06:48", "exit": 0, "why": "root-cause reconstruction: clean-tree rederives at 06:43:36 and 06:44:35 both kept report --check green against 1205; fd7e4d733 (06:47:59) changed only tip_stamps.json; review at ~06:59 got 0. No static_delta stdout kept; exact base-side anomaly not reconstructible"}
{"t": null, "stamp": "none", "cmd": "edit pass3 worklog correction; write pass4 worklog and STATE", "exit": 0, "why": "truthful pass3 history plus pass4 record; docs/prose only, no product/test logic"}
```

## Where I started, and why there

Brief `curated-more-source-truth-1-pass4` on `lane/curated-more-source-truth-1-pass3` @ `fd7e4d733`.
Read `docs/harness/HEAD.md`, the brief, `reviews/curated-more-source-truth-1-pass3.json` (one
blocker), and the pass3 worklog/STATE. The blocker is one stale generated report pin: at clean
`fd7e4d733` `uv run python scripts/report.py --check` exits 1 because committed
`harness/report/report.{md,html}` says `static delta | 0 introduced (...) · 1205 fixed by this
tree` (measured at `82fa0b16d`) while live `static_delta --base origin/main` measures 0 fixed.

## Root cause (honest reconstruction, and what is not reconstructible)

- `fef16efe1` (`chore(derive): refresh report page at 82fa0b16d`, 2026-12-19T06:43:36-05:00)
  was written by `scripts/rederive.py` on a clean tree at `82fa0b16d`. The report page's
  `static delta` row is live-measured by `scripts/report_facts.static_delta`, which runs
  `scripts/static_delta.py --base origin/main` and sums the `fixed` counts from its stdout. The
  row it wrote changed `0 fixed` (previous pin at `eedf9fef4`) to `1205 fixed`. The blame,
  therefore, is a live measurement that reported 1205 fixed signatures at the base
  (`origin/main` a66d9d7d5) against a tip whose own side measured clean; the writer quoted it
  faithfully and committed it as a commit-pinned value.
- The figure was not a property of the tree: the tip's source files at `82fa0b16d` and
  `fd7e4d733` are identical for every linted input (the four intervening commits touch only
  `harness/report/*`, `scripts/tip_stamps.json`, `evidence/context-map.json`, worklog/STATE),
  and at clean `fd7e4d733` `static_delta --base origin/main` measures 0/0/0 today (and the
  reviewer measured 0/0/0 twice at the same tip).
- It was not a one-shot race either: the second clean-tree rederive run at `06:44:35`
  (commit `d61ffc7d4`) changed only `scripts/tip_stamps.json`, which means its
  `report.py --check` was still green with `1205` committed, and the final rederive run at
  `06:47:59` (`fd7e4d733`) again changed only `scripts/tip_stamps.json`. Review measured 0
  about ten minutes later with no source change. So whatever made `static_delta`'s base side
  report 1205 fixed signatures persisted for at least ~1 minute in that worktree/process
  environment and then disappeared.
- What is **not** reconstructible: `static_delta`'s stdout from those three runs was never
  recorded (the lane's LOG row only says exit 0 and "every pin matches"), and I could not
  reproduce any 1205-signature base measurement on the origin/main tree. Probes tried on a fresh
  detached origin/main worktree (removed afterwards): normal base venv = 0/0/0; ruff with
  `--isolated` = 1218 findings (757 distinct path|code) and format --isolated = 1090 files;
  pyrefly with tip venv borrowed = 617 errors, with no editable pth = 5394 errors (1067 distinct
  signatures); ruff with tip config = 15 findings — none is 1205, so the exact failing tool and
  signature set are unknown. The same class of base-side phantom "fixed" counts is documented
  for pyrefly worktrees in `docs/harness/LAW-QUEUE.md` §61 and `scripts/static_delta_env.py`.
- The durable defect this exposed is in the report/rederive loop, not just the one number:
  `report.py --check` compares against a live measurement and `rederive` freezes that live value
  into a commit-pinned row; a live anomaly can therefore be committed and only detected later
  when the same command measures differently. Pass4 does not change that logic (docs/generated
  report only); it records the anomaly and refreshes the pin.

## What I changed

- `harness/report/report.md` and `harness/report/report.html`: refreshed by the writer
  (`uv run python scripts/rederive.py` on the clean final tip), static delta row `0 fixed by
  this tree`, provenance measured on the clean commit below. No hand-edit.
- Any derived stamps `rederive.py` refreshed (see commits after this one).
- `evidence/worklogs/lanes/curated-more-source-truth-1-pass3.md`: corrected the `rederive` claim
  with a dated Correction section and an amended LOG why.
- `evidence/worklogs/lanes/curated-more-source-truth-1-pass4.md` and `STATE.md`: this record.
- No product or test logic changed; no prose comments added.

## Checks (run on clean final derived tip af09ba90f)

- `uv run python scripts/report.py --check` → exit 0: `harness/report matches this tree (7 rows, 4 re-measured live; measured at af09ba90f on a clean tree)`.
- `uv run python scripts/static_delta.py --base origin/main` → exit 0: ruff, format, pyrefly and sizes each 0 introduced / 0 pre-existing / 0 fixed; `new: 0`, `pre-existing: 0`, `static_delta: PASS`.
- `uv run python scripts/rederive.py` on the clean tip → exit 0: report unchanged (`--check` green), `0 of 4 wall(s) to re-read at af09ba90f - nothing to re-read, nothing spent`, `every pin matches this tree`. The first clean run at `631d05637` rewrote `harness/report/report.{md,html}` (static delta 1205 `->` 0 fixed, provenance `631d05637`); the next clean run at `7c7d6a230` re-read `scenarios` green in 13.8 s and recorded it at `7c7d6a230`.
- `uv run python scripts/tip_audit.py` → 96/97 checks pass; 1 red is the lander-owned `suite_green` receipt (read at `f3dab3b70fdc`); 0 of 4 walls STALE; tree clean at `af09ba90f`.
- `uv run python scripts/check_sizes.py --changed --base fd7e4d733` → exit 0 (vacuous: docs/generated-report only); whole-tree `uv run python scripts/check_sizes.py --quiet` → `2241 files, 1556 budgets, 0 over budget, 29 over ceiling` (named debt); `backend/tests/test_curated_ledger_source_lines.py` unchanged at 134 lines.
- `uv run python scripts/check_comments.py --changed fd7e4d733` → exit 0: `0 unmarked comments added since fd7e4d733`.
- `make verify-static-changed BASE=fd7e4d733` → exit 2 `NOT MEASURED`: "0 python file(s) differ from fd7e4d733 — no linter has anything to check". Whole `make verify-static` → ruff, format, vulture, pyrefly, sizes, perf and context-map stages green; it stops at the pre-existing whole-tree `check_comments` pins, identical at fd7e4d733 (scripts +359, harness +38, evidence +24, other +7), not introduced here.
- `uv run python harness/devx/worklog_lint.py` → 0 red enforced (`LOG` 239 enforced, 0 red).
- `uv run python scripts/context_map.py --check` run LAST → `context-map: green — context-map.json matches this tree`.

These checks were run at derived tip `af09ba90f`; adding this section and the STATE update removes no code or derived pin (rederive clean at the new tip).

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find`: `not_used` — the brief and review named the exact file and pin.
- `make explain`: `not_run` — checks run directly and green/red read from output.
- `make cost`: `not_needed` — no wide gate started; bounded scripts and rederive only.
- `make verdict`: `not_run` — the only red is the named report pin.
- `make lanes`: `not_run` — edit confined to this lane's worktree.

## Three lines for the next lane

1. `report.py --check` is the check on a committed report pin: run it after every rederive
   commit, not only inside rederive.
2. A clean-tree rederive can freeze a live value; if a generated row disagrees with the live
   command, trust the command on the clean tip and rerun the writer.
3. The 1205 fixed figure was a transient base-side static_delta measurement; no stdout was kept,
   so do not quote it as a measurement of origin/main.
