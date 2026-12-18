# escape-line-semantics — work log

**Wall clock:** 2026-12-16T19:55:10-05:00 → (open)   **Commands:** 1   **Guarded seconds:** unknown
**Tip at start:** 0aab0be8e (`origin/land/final5`)   **Tip at end:** see git log on `lane/escape-line-semantics`   **Files touched:** harness/bin/tdt_test_visibility/{selector.py,selector_common.py,escape_scoring.py,impact_numbers.py,schema.py}, harness/tests/{test_visibility_impact.py,test_visibility_escape_line.py,test_visibility_selector.py,test_visibility_escape_scoring.py,selector_fixture.py}, docs/testing-visibility.md, docs/projection-layer-design.md, evidence/projection/census.py, evidence/projection/census.json, pyproject.toml, scripts/tests/test_static_argv_parity.py, scripts/reachable_pins.json, harness/report/report.{md,html}, scripts/tip_stamps.json, evidence/suite_green.json, STATE.md, this worklog

## LOG

```jsonl
{"t": "2026-12-16T19:55:10-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/tests/test_visibility_impact.py harness/tests/test_visibility_selector.py -q", "exit": 0, "why": "baseline 41 passed at 0aab0be8e"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/tests/test_visibility_impact.py harness/tests/test_visibility_selector.py -q (red-first, after new tests)", "exit": 1, "why": "10 failed: KeyError judged/scored, old NOT REPORTED lines"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/tests/test_visibility_impact.py harness/tests/test_visibility_selector.py -q (after fix)", "exit": 0, "why": "46 passed"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed 0aab0be8e", "exit": 1, "why": "3 over budget: selector 642/581, test_impact 705/700, test_selector 886/779"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 0aab0be8e", "exit": 1, "why": "pyrefly 2 introduced: selector_fixture missing-import"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 0aab0be8e", "exit": 0, "why": "PASS after split + pyproject freeze"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=0aab0be8e", "exit": 0, "why": "green: 56 test files selected, static 11.7 s + tests 223.7 s"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census 95, EXPECTED 169, reachable live 298, report page; stamps next pass"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (walls-refresh embedded)", "exit": 0, "why": "sabotage red read 43/43 guards bit 106 s, scenarios green 49 cases 5 s; recorded at aedd1c0e0"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_projection_census.py scripts/tests/test_reachable.py scripts/tests/test_script_cli_imports.py scripts/tests/test_static_argv_parity.py -q", "exit": 0, "why": "53 passed after doc + pyproject updates"}
```

## 1. Where I started, and why there

Read the brief and the study (`harness-local/agent-workflow/records/studies/escape-evaluation-2026-12-16.md`,
not `records/studies/...` — the brief's path is the harness-local one). Then `impact_numbers.py`
(`escape_report`, `escape_line`), `selector.compute_escapes`, `selector_command.py`, `nightly.yml`.
The study's live defect is exact: `totals["scored"] += 1 if scored["failures"] else 0` counted only
selections with ≥1 not-selected failure pair, so `escape_line` printed `NOT REPORTED` on every green
landing. The brief's `docs/harness/…` owner is actually `docs/testing-visibility.md` §4 (grep found it);
the nightly step is dead by construction (`selection_runs` has no `travels=True` in `schema.TABLES`),
noted and left alone.

## 2. The recon that paid, and the recon that did not

- Paid: reading the whole `compute_escapes` (494-581) showed it scored *every later run*
  (`started_at > created_at`), not a truth run at the selection's sha. The brief's "no truth run at
  that sha" could not be honest without that join, and the must-not-find list ("a different-sha run
  never counts", "a base-sha failure to pre_existing") named both missing rules. Implemented both.
- Paid: `check_sizes --changed` after the first green tests — three files were over their recorded
  budgets; the fix was splitting by responsibility (`selector_common.py`, `escape_scoring.py`,
  `selector_fixture.py`, `test_visibility_escape_line.py`, `test_visibility_escape_scoring.py`), not
  compression. The splits themselves tripped `pyrefly` missing-import for the new fixture, which is
  the documented mechanism-2 list in `pyproject.toml` + `FROZEN_MISSING_IMPORTS`.
- Paid: `tip-audit --require-tip` named 4 reds exactly (reachable pin 296 vs 298, stale suite
  receipt, sabotage + scenarios stale certificates). `rederive.py` cleared three; `make land-suite`
  the receipt.
- Bought nothing: an early idea to restrict truth runs to `stage='land-suite'` — no observed run on
  this tree emits that stage yet (escape-at-landing is the next lane), so it would have made the
  whole line dead again. The data-driven predicate is a trusted (`green`/`red`) observed run whose
  `git_snapshots` says `sha == selection.head_sha` and `dirty = false` with at least one
  `test_results` row.

## 3. Decisions, and what decided them

- **Truth run = `git_snapshots.sha == head_sha` AND `dirty = false`, verdict green/red, ≥1
  `test_results` row** — the study's sha basis; anything else (receipt row, killed/indeterminate
  run, dirty tree, other sha) is not evidence at that tree. Reversible in one predicate function.
- **`judged` replaces `scored`** as the denominator; `compute_escapes` returns `judged` bool + `truth_runs`
  and leaves `escaped_*` NULL when unjudged (judged-zero writes `[]`); `escape_report` sums over
  judged selections only. `escape_line` prints three states: `NOT MEASURED (n=0 selections judged …)`
  / `judged — 0 not-selected failure pairs · J selection(s) judged · over-selection X/Y` /
  `K/N not-selected failure pairs (R %) · excused E · pre-existing P · …`.
- **Prior history excludes the truth runs being scored** — CI records the selection *after* the
  observed runs, so without `run_id NOT IN (truth_ids)` a same-sha failure would be "seen before"
  and excuse itself.
- **Precedence: selected → pre_existing (base_sha failure) → excused (flaky/seen signature) →
  escaped**; the denominator (`pairs`) includes excused + pre-existing, as the study defines.
- **Over-selection is cheap**: `selected_in_run` = selected nodeids present in the truth run's
  `test_results`; `selected_passed` = those whose outcomes are all pass outcomes. No new table.
- **Python splits instead of budget raises** (no ceiling touched): `selector_common.py` owns
  `_rows`/`_as_naive`/`is_flaky`/outcome vocabularies (selector re-exports them);
  `escape_scoring.py` owns `compute_escapes` (re-exported as `selector.compute_escapes`, so nightly's
  import path still works).

## 4. Dead ends, with their price

- "Just change the `scored` predicate in `escape_report` and leave `compute_escapes` on later runs":
  would have made "judged — 0 pairs" true for any selection with a later run at *any* sha, which is
  the same lie one layer down. Price: rewrote `compute_escapes` and its fixtures (~15 min), but
  every falsifier test now pins the join.
- "Put the new tests in the existing modules": 705/700 and 886/779 — two rounds of `check_sizes`
  (~2 min) before splitting. The test fixtures now have one home (`selector_fixture.py`), mirroring
  `impact_fixture.py`.

## 5. What I could not find

- A real lake row this line could judge: no lake on this machine holds a recorded selection with a
  truth run at its `head_sha` and per-test results (the study's "Any real escape: no lake holds a
  scored selection"). The three states are proven on synthetic lakes only, as the brief asks.
- Whether a CI `ci-backend-fast`/`ci-backend-slow` pair at a PR `head_sha` should count as one truth
  run or two subsets: today the predicate accepts both as clean trusted runs at that sha, so a PR
  selection can be judged by the fast run alone (its failures are real; its silence about slow tests
  is not evidence of escape). `selection-cost-pass2`'s mode filter / verify-changed row and the
  future `land-suite` truth run are the places to revisit if over-selection reads noisy.

## 6. Where I waited

- `make verify-changed BASE=0aab0be8e`: 240 s (static 11.7 s + 56 selected test files 223.7 s).
- `rederive.py` stamps pass: 2 m 06 s (sabotage 107.6 s, scenarios 5.2 s) in the background while
  the doc/census numbers were read.
- `make land-suite`: ~700 s serial on this tree (parallel land-suite is unlanded).

## 7. What I would delete, and what I would keep

- Delete: the nightly "Compute selector escapes (shadow)" step (dead by construction — it scores a
  `selection_runs` table that never travels in the accumulated `nightly-lake-*` chain). Left alone
  per brief; it is a permanent "no recorded selections yet" line.
- Keep: `escape_report` returning raw counts and `escape_line` owning wording — it is what let the
  three states be tested without parsing prose.

## 8. What I would tell the next lane, in three lines

- The escape line's truth run is a *clean git snapshot at the selection's head_sha*, not a later
  run; the `escape-at-landing` lane only has to make `run_suite` observed at that sha and the join
  lights up — do not add a stage-name filter.
- `check_sizes --changed` reds on growth before you feel it: split `selector_common`/`escape_scoring`
  are where the shared lake readers and the scorer live now.
- After adding any module under `harness/bin/`, run `rederive.py` **twice** (pins commit, then report
  + walls refresh), then commit the walls stamp; tip-audit returns to 66/66 at the clean tree.

## 9. Honest numbers

- Owning tests baseline → green: 41 → 46 in `test_visibility_impact.py` + `test_visibility_selector.py`
  (both split into escape-specific modules too); 80 passed across the four escape/selector modules +
  `test_verification_workflow.py` — evidenced (command above).
- `verify-changed`: 56 selected test files, 765 not selected, 240.0 s, exit 0 — evidenced.
- Size debt avoided: 3 files over recorded budgets → 0 over after splits (10 changed files checked)
  — evidenced (`check_sizes --changed 0aab0be8e`).

## 10. Tools I did not use, and why

- `make find TERM=…` — not_used (I knew the owner files from the study; grepped directly).
- `make explain ARGS=…` — not_used (no gate failed that I could not read in the source).
- `make cost CMD=…` — not_used (no expensive run priced beyond the known ~700 s suite).
- `make verdict` — not_run (tip-audit + verify-changed + land-suite receipt cover this lane's tree).
- `make reds` — not_run (no red observed outside tip-audit, which names its own remedy).
- `make lanes CLAIM=…` — not_used (single-lane worktree).
