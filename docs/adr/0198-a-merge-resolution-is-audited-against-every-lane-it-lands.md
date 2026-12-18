# ADR-0198: a merge resolution is audited against every lane it lands, never trusted

**Status:** Accepted · **Date:** 2026-12-18 · **Supersedes:** nothing · **Related:** SELF-IMPROVE rot #13,
`docs/harness/LANDING.md` "The merged-tree precheck", ADR-0121 (a rule a defect has earned twice)

## Context

A merge is a second author of the tree, and at land-77 that author wrote silently wrong code twice over:

- `d2c28fb3b` (lane `ci-green-after-land76-1`) widened `scripts/tests/test_receipt_lane.py`'s
  holder from 6 s to 30 s. The last land-77 merge (`e4fb8afe4`, lane
  `ci-green-after-land75-1`) resolved a conflicting holder to the incoming side's older 6 s copy
  and dropped the 30 s one mainline had already landed. It surfaced as a load-flaky CI failure, not
  as a landing red (`git diff d2c28fb3b 8b4a44baa -- scripts/tests/test_receipt_lane.py`).
- `backend-reds-at-land77-1` then found merge-lost product fixes at the floor: weak ETag/Vary/304
  (`c7045938b`, `58e7c2b4b`), `picture_slice.owed_rows` lead-only, `_whole_from`'s
  `ResponseTooLargeError` catch, and `ComposeService.compose`'s `request_key`/`after_plan`
  ordering. Run on the land-76 range (`08386e4eb..3b048f13b`), `scripts/merge_audit.py` names
  those `compose.py` hunks at merge `276d9ea81`.

Nothing compared what a lane wrote to what the merge landed. A textual conflict masks a semantic
one: taking `--ours` on a whole file drops the *non-conflicting* hunks further down it, and no
gate ran the incoming lane's own tests at the merged tree. AGENTS.md: a defect seen twice is a
missing foundation, so the foundation comes before a third fix.

## Decision

**We will audit every merge resolution against every lane it lands, and a dropped hunk refuses the
merged-tree precheck unless a lander records a reason.**

1. `scripts/merge_audit.py --base <pre-merge sha> [--tip HEAD]` reads each first-parent merge `M`
   in `base..tip`, diffs its result against *both* parents, and asks of every lane hunk already
   landed (and the lane landing now): is it in `M`? An added line the merge result lacks, a
   removed line that came back, a renamed-away file or a file the lane deleted that is still there
   is **DROPPED** and named `branch path hunk` with the lost line and the merge sha. A loss is
   attributed to the first merge that caused it, and a file or line the incoming lane added or
   removed in its own diff is its visible edit, not a silent resolution: the merge result is never
   charged for the incoming lane's own change.
2. **Derived and pin files are exempt** — `STATE.md`, the census, the report page, the generated
   docs and view pins, `scripts/scripts_inventory.json`, `scripts/reachable_pins.json`,
   `scripts/size_budgets.json` and its pin test, `scripts/tip_stamps.json`, `scripts/concepts.*`,
   `docs/adr/README.md`, `openapi.json` with the generated client, the suite receipt and the
   worklogs, plus the `EXPECTED` line alone in `test_script_cli_imports.py`. They are counted and
   printed separately; a reconciliation of a pin is not a lost hunk.
3. **A deliberate conflict choice is a record, not silence.** `harness/merge_audit.json` holds
   `{branch, path, hunk?, why, date}` rows. A row without a non-empty `why` refuses the audit
   (exit 2, NOT MEASURED) rather than blessing a drop; a row that matches nothing is reported and
   is not a red.
4. **It is the first stage of `land-check --precheck`** (`land_precheck.stage_merge_audit`), ahead
   of the linters because a dropped hunk costs the most: measured **2.89 s** on the land-77 range
   (20 lanes, 385 hunks, 44 findings) and **3.44 s** on land-76 (19 lanes, 1879 hunks, 441
   findings) — about 3 s against the 430 s suite it replaces.

## Consequences

### Positive
- A resolution that loses a hunk is visible in about 3 s, before the suite, in the same verb
  the lander already runs.
- The reason a conflict was resolved toward one side is tracked with the resolution, in history.
- Land-77's 30 s revert is named at the exact merge (`e4fb8afe4`) — measured, not remembered.

### Negative
- 44 findings on the land-77 range is a real workload: most are deliberate supersessions the
  lander must record in `harness/merge_audit.json`. The count is the truth, not a budget; it was
  45 before the incoming lane's own additions were subtracted (a line-based `"""` coincidence).
- The check is line-based: a hunk present but semantically undone by another hunk is invisible,
  and a squash landing is audited only when its lane is named with `--lane`.

### Neutral
- `scripts/scripts_inventory.py` spends one ceiling slot (209 -> 210) with a dated `[[raise]]` row.

## Alternatives considered

- **Run each lane's owning tests at the merged tree:** the expensive version of the same question
  (a 430 s suite, after the fact) and it still misses a hunk no test covers.
- **Compare the tip only, not each merge:** flagged 191 hunks at land-77 including everything the
  lander's own reconcile commit rewrote; attribution to the merge that caused it left 45 and named
  the real one at `e4fb8afe4`.
- **Gate on a clean textual merge (`git merge --no-commit` twice):** a conflict resolution is a
  human choice; the question is what the result lost, not whether a conflict existed.

## References

- `harness-local/agent-workflow/SELF-IMPROVE.md` rot #13
- `scripts/merge_audit.py`, `scripts/land_precheck.py`, `scripts/tests/test_merge_resolution_audit.py`
- `harness/merge_audit.json`, `docs/harness/LANDING.md`
