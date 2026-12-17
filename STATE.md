# STATE — lane docs-followups-sweep

Lane `lane/docs-followups-sweep` off `origin/land/final5` = `c0ca5ef29`. Worktree `/tmp/wt-dfs`.
Worklog `evidence/worklogs/lanes/docs-followups-sweep.md`. Brief
`harness-local/agent-workflow/briefs/docs-followups-sweep.md`.

## Recon that decided the lane

- The floor still **has** the generated toolbelt card: `docs/harness/HEAD.md:102-116` holds the
  `TOOLBELT-CARD` block, `scripts/toolbelt_card.py` + `scripts/tests/test_toolbelt_card.py` exist,
  `make help` prints the card (12 rows) + one pointer, `toolbelt_card.MAX_LINES = 15`,
  `FLOOR_ROWS = {"rows": 12}`. The deletion is **unlanded**: `lane/harness-router-no-card` tip
  `95ad0ddf0` (reviewed 0 blockers) is not an ancestor of `origin/land/final5`.
- So brief items 2 (`test_first_minute` pins the four verbs; MAX_LINES=6) and 3 (guard a re-added
  `TOOLBELT-CARD` block) are premises of that unlanded branch, not of this tree: the floor's door
  names `make find` and `make lanes CLAIM=` but **not** `make verify-changed`/`make land-gate`, and
  a marker-absence guard would red on the floor (the block is here). Skipped with evidence in the
  report and worklog; `scripts/tests/test_tool_inventory.py` is also edited by that branch.
- `docs/harness/MAP.md` line 6-10 (dated snapshot at `9ee33fc8d`, "108 targets") left as written:
  unlanded `lane/docs-truth-pass3` (in the land queue) edits exactly those lines. Measured today at
  `c0ca5ef29`: 111 targets, 192 target-and-`.PHONY` lines.

## Items done (item 1 + item 4)

- `docs/harness/HOWTO-tooling.md`: scenarios 47 → **49** cases (measured `make scenarios`: 49 cases
  · 6.4/6.6 s warm at `c0ca5ef29`), `verify-changed` sentence untouched; `explain_gates.py` budget
  948 → **935** lines (`wc -l`, `scripts/size_budgets.json:1573`).
- `docs/harness/TOOLBELT.md`: "The measured load, tonight" → a labelled snapshot (15 Dec 2026, base
  `1084f1eaa`, `evidence/worklogs/lanes/harness-audit.md`), with today's count from `make explain
  ARGS=--map` (111 targets · 35 with an entry · 3 alias · 73 declared non-gate at `c0ca5ef29`); card
  row count 11 → **12** rows (`make help`, `toolbelt_card.FLOOR_ROWS`).
- `docs/composition-engine-operating.md`: "19 findings at its scrub step / seam check and 169
  harness tests pass" → measured at `c0ca5ef29`: seam check `uv run lint-imports` breaks *the
  curated flow pours with the typesetter only* (`flow` imports `styles`), scrub 6 home-path findings
  (`evidence/worklogs/lanes/` + `scripts/tests/test_arm_trace.py`), `pytest harness/tests -q` 1
  failed / 1087 passed / 1 skipped (`test_product_facts.py::test_the_product_fact_count_only_falls`,
  99 vs pin 96), other steps pass.
- `docs/adr/0034-e2e-smoke-gate-and-nightly.md`: one-block supersession note under the header table
  (16 Dec owner ruling: full verification in CI nightly, `make verify-full` the local equivalent;
  points at `docs/testing-and-deployment.md` §1; history kept).

## Last thing that worked

Final commit `871815803` on a clean tree. `make harness-docs` exit 0; owning doc tests
(`test_harness_docs`, `test_tool_inventory`, `test_check_doc_headings`, `test_doc_whole_paths`,
`test_vocab`, `test_explain*`) 169 passed / 1 skipped with `test_projection_census`, `test_view`;
`make verify-changed BASE=c0ca5ef29` green (static 10.0 s + tests 93.8 s, 2 declared tests, run
`20261217T042202-d1676f65e7`); `static_delta --base c0ca5ef29` PASS; `check_sizes --changed
c0ca5ef29` vacuous (doc-only diff, no `.py`/`.svelte`); seam `--base c0ca5ef29` 0 touches;
`rederive.py` at the final commit: every pin matches (census 95; explain consumer 85, tip-audit
consumer 69; walls: sabotage re-read at `029e14222` 47/47 BITE, the other three at `34bae5cbd`).
`make tip-audit ARGS=--require-tip` at `871815803`: 69/70, 0 of 4 walls STALE, 1 red = the stale
`evidence/suite_green.json` receipt (read at `612400df7a68`) — **the lander's**, per the brief.

## Next command

Lander: nothing code-shaped to resolve. Rebase onto the then-current floor, re-run `rederive.py`
twice (dirty then clean) and a fresh `make land-suite` receipt; conflicts expected only in
`STATE.md`, `census.json`, `tip_stamps.json`, `docs/projection-layer-design.md` §6 (derived).
Items 2 and 3 of the brief are **not done and cannot be on this floor**: they need
`lane/harness-router-no-card` (unlanded at `c0ca5ef29`) — see the work log §8 for the two
test shapes to add once the toolbelt card is deleted.
