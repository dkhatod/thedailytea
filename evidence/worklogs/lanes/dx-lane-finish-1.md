# dx-lane-finish-1 — work log

**Wall clock:** 2026-12-20T03:28:58-05:00 → 2026-12-20T03:46:47-05:00   **Commands:** see LOG   **Guarded seconds:** lane-start 1s / claim 8s
**Tip at start:** 898b9f10f   **Tip at end:** lane tip after final derived commit   **Files touched:** see §9

## LOG

```jsonl
{"t": "2026-12-20T03:28:58-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git -C /private/tmp/wt-l9... coworktree add -b lane/dx-lane-finish-1 /private/tmp/wt-lanefinish 898b9f10f", "exit": 0, "why": "provided tea-pgstack checkout was stale 2ef5242db; created lane worktree at base 898b9f10f"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/devx/tests/test_lane_finish.py -q (before implementation)", "exit": 1, "why": "red-first: ModuleNotFoundError: No module named 'lane_finish'"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/devx/tests/test_lane_finish.py -q (after implementation)", "exit": 0, "why": "12 passed in 7.01s"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/devx/tests/test_lane_finish.py scripts/tests/test_tool_inventory.py scripts/tests/test_explain_targets.py scripts/tests/test_explain_provenance.py scripts/tests/test_explain.py -q", "exit": 0, "why": "67 passed in 10.21s"}
{"t": null, "stamp": "none", "cmd": "uv run ruff check harness/devx/lane_finish.py harness/devx/tests/test_lane_finish.py scripts/explain_gate_lane.py scripts/explain_provenance_rows.py evidence/projection/census_classes_perf.py", "exit": 0, "why": "ruff clean after formatting; check-comments --changed 898b9f10f 0 unmarked"}
{"t": null, "stamp": "none", "cmd": "make lane-finish LANE=dx-lane-finish-1 BASE=898b9f10f ARGS=--dry-run", "exit": 0, "why": "printed plan; wrote and checked nothing"}
{"t": null, "stamp": "none", "cmd": "uv run python harness/devx/lane_finish.py --lane dx-lane-finish-1 --base 898b9f10f --check-only", "exit": 1, "why": "caught own worklog with only opening LOG row and no ## 10 before any write"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/devx/tests/test_lane_finish.py scripts/tests/test_tool_inventory.py scripts/tests/test_explain_targets.py scripts/tests/test_explain_provenance.py scripts/tests/test_explain.py scripts/tests/test_evidence_lane_start.py -q", "exit": 0, "why": "84 passed in 20.23s"}
{"t": null, "stamp": "none", "cmd": "make lane-finish LANE=dx-lane-finish-1 BASE=898b9f10f (three passes)", "exit": 0, "why": "pass1 refresh exit1 naming derived files 70.7s; after derived + scripts_inventory last-change commit, pass2 red on view.py last-change; final pass green 55.4s at clean tip"}
```

## 1. Where I started, and why there

The brief named repo /Users/dkat/Documents/cs/tea-pgstack and three blocked reviews (comments gate,
test framework, engine-ab identity) that all lost a pass2 to worklog/gate order. The provided
checkout was an old branch (`lane/capacity-acceptance` @ 2ef5242db) with unrelated dirty files and
no scripts/context_map.py or harness/devx, so I created /private/tmp/wt-lanefinish at 898b9f10f
using `git coworktree add` from /private/tmp/wt-l79reds. This is friction worth recording: the
brief had no Base/worktree line, unlike sibling briefs.

I read AGENTS.md, harness-local/agent-workflow AGENT-SKILLS.md/HANDOFF-CURRENT.md (§9/§19/§22/§33),
SWARM-BOARD, Makefile lane-start/verify-static-changed/log-lint/context_map targets,
scripts/context_map.py, harness/devx/worklog_lint.py, harness/devx/worklog_log.py,
scripts/land_precheck.py, docs/harness/WORKLOG.md and the three blocked review JSONs before editing.

## 2. The recon that paid, and the recon that did not

Paid: reading the existing seams — `land_precheck.tree_pins` already owns the tree-derived
pin order (size pins → ADR index → concepts → scripts inventory → projection census/quotes →
EXPECTED → reachable); `scripts/context_map.py --check` is the stale-map gate; `worklog_log` and
`worklog_lint` own the LOG/§10 rules; `verify-static-changed` already owns static + changed
comments/sizes + context-map. The wrapper only composes them in the missing order and refuses
uncommitted derived files. Also paid: `test_kit_receipts.py` pins the guarded verbs set and
`test_explain_targets.py`/provenance tests classify every make target — adding a non-guarded gate
target plus a gate catalogue row and one provenance row kept the existing surfaces green.

Did not pay: trying to put the new class/provenance rows at the end of their budgeted tables hit
`size_pins` refusals (`census_classes_different.py` 78→82, `explain_provenance_rows.py` 637→646);
moved the rows to the existing split/door modules rather than raising a budget.

## 3. Decisions, and what decided them

- **Reuse, not a new framework:** `harness/devx/lane_finish.py` calls existing owners:
  `worklog_log.log_defects` + `worklog_lint.defects`, `land_precheck.tree_pins`,
  `scripts/context_map.py --write/--check`, `harness/devx/worklog_lint.py` and the
  `verify-static-changed` make target. No second rule or second checker was added.
- **Clean tracked tip is the contract:** default mode refuses dirty tracked edits or an untracked
  worklog before writing anything; it refreshes tree-derived pins, writes context-map last, runs
  the checks, and exits 1 naming any changed derived files. Exit 0 only on a clean tracked tip,
  because committing a derived file after the gate was the repeated failure.
- **No auto-commit/push:** the helper never commits or pushes; it prints the exact next command
  including `make lane-finish LANE=... BASE=...` to rerun after the derived commit.
- **Modes:** `--check-only` writes nothing and catches a stale committed map (it does not re-read
  tree-derived pins; rederive has no read-only mode, printed in its receipt); `--dry-run` prints
  the ordered plan and writes/checks nothing.
- **Existing gates stay authoritative:** new target classified as a gate in
  `scripts/explain_gate_lane.py`, provenance row in `scripts/explain_provenance.py`, census class
  in `census_classes_perf.py`; no new scripts/ module (harness/devx tier, consistent with
  worklog_lint). Guarded-verbs set unchanged (not a KIT_GUARD verb; no KIT receipt test drift).

## 4. Dead ends, with their price

- Creating the worktree from the named checkout was impossible (stale/dirty); ~1 min to find the
  shared clone and use wt-l79reds.
- First `tree_pins` run failed size pins on two catalogue tables; ~1 min to relocate rows.
- TDD first implementation run had 2 failures from my own test fixture (missing parent dir after
  `git rm`; wrong backtick placement in a needle) and invalid escape warnings in a hint string;
  fixed the fixtures/hint with no production behavior change; 12 tests then passed. This is why
  the red-first evidence is the `ModuleNotFoundError` collection failure before implementation.

## 5. What I could not find

- A read-only mode for `scripts/rederive.py`/`evidence/projection/census.py`, so `--check-only`
  cannot honestly re-read tree-derived pins; it states that limit and checks context-map instead.
  A future split could expose census's document builder for a real check-only mode.
- No mechanical way to prove the owner/ADR marker on a `# why:` comment is approved; the existing
  comments gate remains shape-checked + human-reviewed.

## 6. Where I waited

No wait ≥ 30 s except `scripts/tests/test_projection_census.py` (32 s for 10 tests, including its
git worktree fixture) and `tree_pins` (~10 s); both run during focused verification only.

## 7. What I would delete, and what I would keep

Delete: the need for lanes to remember the order at all — `make lane-finish` replaces the three
hand-typed orders that failed today. Keep: the existing LOG/§10 rules, `tree_pins`, and
`verify-static-changed`; they already own the facts this wrapper composes.

## 8. What I would tell the next lane, in three lines

1. Commit every tracked edit (including the worklog with `## LOG` and `## 10`) before running
   `make lane-finish LANE=<lane> BASE=<sha>`.
2. If it refreshed derived files it exits 1 naming them: commit those files LAST, then rerun; exit
   0 only comes from a clean tracked tip.
3. Use `ARGS=--check-only` for a read-only check (stale map caught; derived pins not re-read) and
   `ARGS=--dry-run` to see the plan.

## 9. Honest numbers

- **Before:** 3 lanes on 20 Dec (comments gate, test framework, engine-ab identity) were blocked
  in review on worklog/gate order (HANDOFF §20/§31/§33): each needed a pass2 branch and a fresh
  independent review; the same defect hit 3 of the day's lanes.
- **After:** `lane-finish --check-only` immediately caught this lane's own worklog (only opening
  LOG row + no §10) before any write; the helper tests cover stale map → refresh → red until the
  derived commit → rerun green, missing blocks, tracked edit after map, no changes green, failed
  checks, failed derived pins, dry-run and exit codes.
- **Measured:** red-first collection failure → 12 lane-finish tests passed (7.01 s); focused explain
  + lane + evidence-lane-start tests 84 passed (20.23 s); check-comments --changed 0 added;
  check_sizes --changed 7 files 0 over budget/0 over ceiling.
- **Dogfooded lane-finish:** first refresh on committed tip 05f80554b took 70.7 s and exited 1
  naming 7 derived files; after committing them and one `scripts_inventory.json` last-change
  correction (commit date moved when `scripts/view.py` landed), rerun at 645cec192 was green in
  55.4 s (derived-pins 19.6 s, map-write 0.2 s, log-lint 0.1 s, verify-static-changed 34.9 s,
  map-check 0.3 s). Projection census 10 passed (29.76 s); static_delta PASS 0/0/0; final
  verify-static-delta 0 introduced/0 pre-existing. Worklog/STATE finalized and the same
  lane-finish passed clean before review.

## 10. Tools I did not use, and why

- `make explain` — `not_used`: I read `explain_gate_lane.py`, `explain_provenance.py` and the
  inventory tests directly; `make explain` was not needed to edit the target catalogue.
- `make cost` — `not_used`: no heavy command to price; tests and gates are seconds-scale.
- `make verdict` — `not_used`: no merge/landing in this lane.
- `make lanes` — `not_used`: the only claim was made with `scripts/lanes.py` and the worktree is
  owned by this lane.
