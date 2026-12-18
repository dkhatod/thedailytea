# workflow-eval-followups-1 — work log

**Wall clock:** 2026-12-18T~11:47-12:20 UTC   **Commands:** in the LOG block
**Tip at start:** `08386e4eb` (origin/land/final5); merged `lane/workflow-eval-1-pass2` fast-forward to `0a8577f81`, effective floor `0a8577f81`
**Tip at end:** this worklog/STATE commit on top of `2ba99c550` (the last python-changing commit); reported in the lane report

## LOG

```jsonl
{"t": "2026-12-18T11:50:59Z", "stamp": "observed", "cmd": "git coworktree add -b lane/workflow-eval-followups-1 /tmp/wt-wef1 origin/land/final5 && git merge --no-edit lane/workflow-eval-1-pass2", "exit": 0, "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git fetch origin && git rev-parse origin/land/final5", "exit": 0, "why": "read"}
{"t": "2026-12-18T11:56:28Z", "stamp": "observed", "cmd": "git commit -m 'wip(lane): red-first tests for linked-worktree refusal and tracked floor snapshot'", "exit": 0, "why": "red-first commit bf288df77 (commit time)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_workflow_eval.py -q -k 'linked_worktree_claiming or every_why or floor_snapshot'", "exit": 1, "why": "red first: 2 failed (missing floor snapshot), 1 passed (refusal)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_workflow_eval.py -q -k linked_worktree_claiming", "exit": 1, "why": "mutation: neutered refusal branch (if False) -> 1 failed (exit 0 != 2); restored"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_workflow_eval.py -q -k 'every_why or floor_snapshot'", "exit": 1, "why": "mutation: floor extract reviews.blocked 45->44 -> 2 failed; restored sha256 94f1d04f…"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_workflow_eval.py -q -k every_why", "exit": 1, "why": "mutation: rules why 547.3->500.0 -> 1 failed; restored"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_workflow_eval.py -q", "exit": 0, "why": "13 passed"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_scripts_inventory.py scripts/tests/test_explain_targets.py scripts/tests/test_tool_inventory.py scripts/tests/test_reachable.py scripts/tests/test_blind_inventory.py scripts/tests/test_check_doc_freshness.py scripts/tests/test_harness_docs.py -q", "exit": 0, "why": "99 passed"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_workflow_eval.py scripts/tests/test_check_doc_freshness.py scripts/tests/test_harness_docs.py -q", "exit": 0, "why": "44 passed after floor extract"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 0a8577f81", "exit": 0, "why": "PASS new 0 pre-existing 0"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed 0a8577f81", "exit": 0, "why": "1 changed file, 0 over budget, 0 over ceiling"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 0a8577f81", "exit": 0, "why": "no seam touches"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/workflow_eval.py --write|--check|--delta --records /tmp/wef1-scratch", "exit": 0, "why": "write/check/delta green (as_of 2026-12-18T11:59:22Z, tip 3b048f13b)"}
{"t": "2026-12-18T12:07:14Z", "stamp": "observed", "cmd": "uv run python scripts/verify_changed.py --base 0a8577f81", "exit": 0, "why": "green at 2ba99c550: 13 passed, 0 skipped, 1 file, static 19.2 s + tests 65.5 s = 88.4 s (wall 89 s)"}
{"t": "2026-12-18T12:30:30Z", "stamp": "observed", "cmd": "uv run python scripts/verify_changed.py --base 0a8577f81", "exit": 0, "why": "green at 71c9ffa2f: 57 passed, 1 skipped, 3 of 903 files (census change declares 2), static 19.4 s + tests 268.6 s = 292.5 s (wall 293 s)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_audit.py --require-tip", "exit": 1, "why": "86/87; sole red lander suite_green.json receipt; 0 of 4 walls STALE"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census/projection unchanged after floor extract; every pin matches"}
{"t": null, "stamp": "none", "cmd": "uv run python harness/devx/worklog_lint.py --repo /tmp/wt-wef1", "exit": 0, "why": "own worklog lint check"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census/projection updated after worklog (records +1); committed 1e9ebc652"}
{"t": "~12:26", "stamp": "derived", "cmd": "uv run python scripts/tip_stamps.py --refresh", "exit": 0, "why": "sabotage wall 64/64 in 477.6 s at 1e9ebc652 (stamp commit 56b96aae0)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "at 56b96aae0: every pin matches, census unchanged, report green, 0 of 4 walls to re-read"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_audit.py --require-tip", "exit": 1, "why": "86/87 at 56b96aae0; sole red lander suite_green.json; 0 of 4 walls STALE"}
```

## 1. Where I started, and why there

Clean worktree `/tmp/wt-wef1` at `origin/land/final5` `08386e4eb`; `lane/workflow-eval-1-pass2`
(`0a8577f81`) merged fast-forward, so the floor became `0a8577f81` (all pass2 scripts/tests included).
OptMem skipped. Read HEAD.md, the three HOWTO pages, the followup brief, the pass2 review JSON,
pass2 worklog/STATE, `WORKFLOW-EVAL.md`, rules, workflow_eval modules/tests/fixtures, and the shipped
shared snapshot at `harness.core.home.shared_checkout()` = `/Users/dkat/Documents/cs/tea-pgstack`.

## 2. Premises corrected against the tree

- **A verbatim full-snapshot copy adds a code consumer on top of the worklog drift.** The shipped
  `latest.json` contains the census patterns (the wall-stamp key in `sources` and
  `conflicts.top_files`), so a tracked copy under `scripts/` would be counted as a tip-audit code
  consumer (code 33→34, total 181→182). The **33-path `floor_metrics` extract** keeps the same
  `as_of 2026-12-18T11:15:58Z` values and provenance without that spurious code-consumer shift, so the
  fixture itself moves nothing. The new lane worklog still names the audit and explain commands, which
  adds one records consumer in `consumers()` (total 181→182); `rederive.py` refreshed
  `evidence/projection/census.json` and projection quotes (committed `1e9ebc652`), and because census
  is one of the sabotage wall's 41 inputs the wall was re-read with `tip_stamps.py --refresh`
  (**64/64 in 477.6 s**, stamp committed `56b96aae0`).
- **The why-floor test now reads a tracked file, not the untracked shared store.** It no longer calls
  `shared_checkout` and never skips; the shared store is an optional extra assertion only.

## 3. The two followups

1. **Owning test for the linked-worktree-claiming-shared refusal.** `test_a_linked_worktree_claiming_itself_shared_is_refused`
   creates a fixture linked worktree, writes a one-review worktree-local store and a local lake
   `.cache/tdt-visibility/visibility.duckdb`, then runs `--write --root <worktree>` with no `--inputs`:
   asserts exit 2, `shared checkout resolved to this linked worktree` and `tea-shared-checkout` in stderr.
   Red proof: neutering the branch in `inputs_root()` (`if False:`) makes the same invocation exit 0
   into the worktree-local store and the test fails (exit 0 != 2); branch restored byte-identical.
2. **Portable why-floor guard.** `scripts/workflow_eval_floor_snapshot.json` is the tracked floor-metrics
   extract (sha256 `94f1d04f3d8f7c4c6cd3d147c1b9f90a97ea5caf76ad24564d91d23e4877ab99`).
   `test_every_why_names_the_shipped_snapshot_floor` reads it with no skip (red-first commit
   `bf288df77`: before the extract existed, 2 failed / 1 passed). `test_floor_snapshot_copy_matches_the_shipped_shared_snapshot`
   compares every leaf and every rules `floor_metrics` path against the shipped timestamped snapshot
   at the same `as_of` when the shared store exists, and skips only when the shared store is absent.
   Mutations: extract `reviews.blocked` 45→44 reds both why tests (why names 45, snapshot has 44; leaf
   mismatch 44 != 45); rules `why` 547.3→500.0 reds the why test; both restored (extract hash re-checked).
   Live `--write`/`--check`/`--delta` behaviour unchanged (same code; scratch run green).
3. **Timing and provenance record.** Pass2's committed worklog recorded `verify_changed` 239.7 s at
   `a1b0c607d`, not at its final tip `0a8577f81`; the reviewer's rerun at `0a8577f81` was green
   **67 passed, 1 skipped, 7 files, 244.2 s** (static 30.3 s + tests 208.0 s), recorded in the pass2
   worklog addendum. The brief's 251.2 s has no receipt and is not claimed. This lane's observed scoped
   run at `2ba99c550` (base `0a8577f81`) was green **13 passed, 0 skipped, 1 file, 88.4 s**
   (static 19.2 s + tests 65.5 s; wall 89 s). At the final tip `71c9ffa2f` (after derived census/wall
   stamp/worklog) the same command was green **57 passed, 1 skipped, 3 of 903 files,** **292.5 s**
   (static 19.4 s + tests 268.6 s; wall 293 s): the census change declared two upstream tests
   (`test_projection_census.py`, `test_view.py`) beside `test_workflow_eval.py`. This last commit
   only records that receipt in prose.
   Pass2's red-first provenance gap (`199de0dc2` tests+fix together; pass1 `f649970b7`) stays
   disclosed in §4/pass2 worklog/WORKFLOW-EVAL.md; this lane's floor guard is replayable red-first
   (`bf288df77`) and the refusal test's red proof is the logged mutation above (branch predated test).

## 4. What I could not find

- No artefact records the reason the refusal branch predated a test (pass2 verified it by manual probe);
  the mutation proof is the closest replayable ownership evidence.
- The shared store's hygiene numbers are live; the tracked extract freezes the shipped floor reading and
  the honesty test skips when the shared snapshot moved to a different `as_of` or is absent.
- `origin/land/final5` moved from `08386e4eb` to `3b048f13b` on the shared clone during the lane;
  this lane stays on its merged floor and does not merge new landings. The scratch write at `12:05Z`
  therefore names tip `3b048f13b`; `--check` stayed green.

## 5. One deletion I believe in

Reverted the verbatim 549-line snapshot copy (which would have changed census/wall inputs) to the
33-path floor-metrics extract; the guard keeps every number it checked while the census stays byte-idle.

## 6. Three lines for the next lane

- A full tracked snapshot copy under `scripts/` triggers the census consumer grep via `tip_stamps`
  and stales the sabotage wall; keep fixtures in `scripts` free of `tip_audit|tip-audit|tip_inputs|tip_stamps`
  or accept a 409.7 s wall re-read.
- The why-floor guard reads `scripts/workflow_eval_floor_snapshot.json`; when adding/changing a
  `floor_metrics` row, extend that extract from the shipped snapshot and keep the honesty test green.
- The linked-worktree-claiming-shared refusal is owned by the fixture-lake test; mutating
  `inputs_root()` should red it.

## 7. Checks run (commands and counts)

- `uv run pytest scripts/tests/test_workflow_eval.py -q` — red first commit: **2 failed, 1 passed**
  (targeted); final **13 passed**.
- Mutation proofs: refusal branch neutered → **1 failed** (exit 0 != 2); floor extract blocked 45→44
  → **2 failed**; rules why 547.3→500.0 → **1 failed**; all restored.
- Inventory/reachability/docs: **99 passed** (inventory, explain targets, tool inventory, reachable,
  blind inventory, doc freshness, harness docs); after floor extract **44 passed** (workflow_eval +
  doc freshness + harness docs).
- `static_delta --base 0a8577f81` — **PASS** (new 0, pre-existing 0).
- `check_sizes --changed 0a8577f81` — 1 changed file, **0 over budget, 0 over ceiling**.
- `harness.py check --fail-on-seam --base 0a8577f81` — **no seam touches**, exit 0.
- `workflow_eval.py --write/--check/--delta --records /tmp/wef1-scratch` — all exit 0; write
  `as_of 2026-12-18T11:59:22Z`, inputs shared checkout, check green, delta first snapshot; rerun after
  the wall refresh at `12:23:35Z` write/check/delta exit 0 (tip `3b048f13b`).
- `verify_changed.py --base 0a8577f81` — at `2ba99c550`: **green 13 passed, 0 skipped, 1 of 903
  files, 88.4 s** (static 19.2 + tests 65.5; wall 89 s). At final tip `71c9ffa2f`: **green 57 passed,
  1 skipped, 3 of 903 files (1 changed + 2 declared), 292.5 s** (static 19.4 + tests 268.6; wall 293 s).
- `rederive.py` — after the worklog commit: census/projection updated (records consumer +1) and
  committed `1e9ebc652`; at `56b96aae0` every pin matches, census unchanged, report `--check` green,
  0 of 4 walls to re-read.
- `tip_stamps.py --refresh` — 1 of 4 walls stale (sabotage, census input); re-read **64/64 guards bit
  in 477.6 s** at `1e9ebc652`, stamp committed `56b96aae0`.
- `tip_audit.py --require-tip` — 86/87; 0 of 4 walls STALE at `56b96aae0`; sole red is the lander's
  stale `evidence/suite_green.json` receipt read at `279863bc7d35` (unchanged from pass2).
- Line counts: `test_workflow_eval.py` 408 (was 337), `workflow_eval.py` 654 unchanged, fixture module
  398 unchanged; all under the 700-line ceiling.

## 8. Estimates (tagged)

- Scoped `verify_changed` at base `0a8577f81`: **88.4 s** before the census change and **292.5 s** at
  final tip (evidenced, observed receipts; 89 s / 293 s wall).
- Targeted 3-test run: **1.96 s**; full workflow_eval file 13 tests: ~**44 s** (evidenced, observed).
- Sabotage wall re-read after census moved: **477.6 s** paid once (evidenced, observed; the extract
  avoided a second census shift but not the worklog's records-consumer shift).
- The guard now runs in CI/fresh clones where it previously skipped: **13 tests instead of 12**
  locally and **no skip** for the why test (evidenced, observed).

## 10. Tools I did not use, and why

- `make find` — not_used: the brief named the files; read them directly.
- `make explain` — not_used: the brief named the gates and the owning tests were read directly.
- `make cost` — not_run: widest command was scoped verify_changed, observed 1246 MB peak in its own receipt.
- `make verdict` — not_needed: no merge or push in the lane.
- `make lanes` — not_used: single lane worktree; shared writes were limited to nothing (scratch records only).
