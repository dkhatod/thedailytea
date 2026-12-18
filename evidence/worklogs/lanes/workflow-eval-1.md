# workflow-eval-1 — work log

**Wall clock:** 2026-12-18T~07:00-05:00 -> this commit   **Commands:** in the LOG block
**Tip at start:** 08386e4eb   **Tip at end:** (this commit)

## LOG

```jsonl
{"t":"2026-12-18T07:05:00+00:00","stamp":"observed","cmd":"git fetch origin land/final5; git coworktree add -b lane/workflow-eval-1 /tmp/wt-wfe1 origin/land/final5","exit":0,"why":"lane start"}
{"t":"2026-12-18T07:40:00+00:00","stamp":"observed","cmd":"uv run pytest scripts/tests/test_workflow_eval.py -q (red: no scripts/workflow_eval.py yet)","exit":1,"why":"red first"}
{"t":"2026-12-18T08:16:00+00:00","stamp":"observed","cmd":"uv run python scripts/workflow_eval.py --write --records <shared>/records/workflow-eval","exit":0,"why":"real derivation at floor"}
{"t":"2026-12-18T08:50:00+00:00","stamp":"observed","cmd":"uv run pytest scripts/tests/test_workflow_eval.py scripts/tests/test_reachable.py scripts/tests/test_scripts_inventory.py scripts/tests/test_explain_targets.py scripts/tests/test_tool_inventory.py -q","exit":0,"why":"owning tests green"}
```

## 1. Where I started, and why there

Clean worktree /tmp/wt-wfe1 at origin/land/final5 @ 08386e4eb; OptMem skipped. Recon read
HEAD.md, HOWTO-*, SELF-IMPROVE.md, HANDOFF-CURRENT.md, MILESTONES.md, records/land-76-recon.md,
tip_stamps.json, suite_green.json, PERF.md, harness/scripts.toml and the review schema in
scripts/review_verdict.py before writing a line.

## 2. Premises corrected against the tree

- **`reviews/*.json` is `harness-local/agent-workflow/reviews/*.json`** (150 files at the floor), not a
tracked root dir; `records/land-76-recon.json` likewise lives in `harness-local/.../records/data/`.
- **A make target is not free**: adding `workflow-eval` grew `explain_targets.SURFACE_PINS['targets']`
112 -> 113 and `test_the_surface_may_only_shrink` reds unless paired with a queued deletion. The brief
offered either; the documented `uv run python scripts/workflow_eval.py` ships instead, registered in
`harness/scripts.toml` (view + 2 library helpers, 3 dated raises, ceiling 199) and reachable live via
its test (346 live, 0 manual added).
- **One file cannot carry it in 700 lines**: `ruff format` expanded the compact version to 840, so the
work split along real seams — `_evidence.py` (disk artefacts), `_page.py` (render/diff), `_workflow_eval.py`
(git/reviews/walls/CLI) — 571/326/440 lines.
- **`verify-changed` fallback and cap hits have no artefact**: `land_check` prints stage lines and
persists nothing, so both print NOT MEASURED with that reason; SELF-IMPROVE #5 asks this instrument to
start the record.
- **Measured numbers corrected**: refreshes/landing is 23/57 = 0.404 (walls measured after the first
receipt, 36 = all history); reds live-open is 23 (22 open + 1 expired acceptance); awaiting re-review
is 22 reviews whose sha is off the train.

## 3. Dead ends and their price

- First real run emitted a scoreboard with threshold `why` strings stale from the probe (0.63 vs 0.404,
5 vs 22 awaiting) — ~2 min to reconcile every `why` against the generated JSON; recorded because a
threshold's prose is data and drifts silently.
- `ruff format` + E501 on long table rows: 124 findings, ~10 min of wrapping; the page module now builds
rows as wrapped tuples so the formatter cannot blow the 700-line ceiling.

## 4. What I could not find

No structured record of `verify-changed` whole-suite fallback or the 600 s observer cap (neither
`land_check` nor `land-check` persists a receipt); no timestamp on a review verdict file (oldest waiting
age is derived from the reviewed sha's commit date, and the page says so).

## 5. One deletion I believe in

None in this lane; the instrument's `--check` compares the artefact-derived snapshot and excludes the
live `hygiene` block by name rather than storing a number that is true for one minute.

## 6. Three lines for the next lane

- The records store is SHARED: run `--write --records /Users/dkat/.../thedailytea/harness-local/agent-workflow/records/workflow-eval` from a lane worktree.
- To add a metric: one derive function (`workflow_eval_evidence.py`), one row in `render_md`'s `_sections`, one threshold row in `scripts/workflow_eval_rules.json`.
- A make target would grow the pinned make surface; keep the documented command until a surface deletion is queued.

## 7. Estimates (tagged)

- `workflow_eval.py --write` at the floor: ~2.5 s (evidenced, observed), dominated by `check_sizes.tracked_files` + `check_doc_freshness.scan`.
- `--check` re-derives the same and compares: ~2.5 s (evidenced).
- Brief said 700-line budget per python file; the three modules are 571 / 326 / 440 (evidenced by `wc -l`).

## 10. Tools I did not use, and why

- `make find` — `not_used`: the brief named every artefact path; one `ls` answered.
- `make explain` — `not_used`: read scripts/explain_gates.py and explain_non_gates.py directly (a make target would have grown the pinned surface).
- `make cost` — `not_run`: the widest commands were pytest at ~25 s and the eval at ~2.5 s.
- `make verdict` — `not_needed`: no merge or push; the lander decides.
- `make lanes` — `not_used`: one lane in its own worktree, no shared file touched.
