# STATE — lane docs-followups-sweep-pass2

Lane `lane/docs-followups-sweep-pass2` off `lane/docs-followups-sweep` @ `e540e3c27` (that lane is
**not** in `origin/land/final5` — `git branch -a --contains e540e3c27` names only it). Worktree
`/tmp/wt-dfs2`. Worklog `evidence/worklogs/lanes/docs-followups-sweep-pass2.md`. Brief
`harness-local/agent-workflow/briefs/docs-followups-sweep-pass2.md`; reviewed
`harness-local/agent-workflow/reviews/docs-followups-sweep.json` (1 blocker + 4 followups).

## What this pass closed

- **Blocker** (`scrub` 7 findings where `docs/composition-engine-operating.md:220-226` claims 6):
  `evidence/worklogs/lanes/docs-followups-sweep.md:177` was this lane's **own** home path — reworded
  without a literal path; its LOG row for the scrub run said `"exit": 0` → **1** (scrub exits 1 on
  findings). `uv run harness/bin/harness.py scrub` now prints **6** findings, exit 1: the same six
  lines (same file, line and text) that exist at `c0ca5ef29` — `arm-b1.md:23`,
  `land-suite-parallel.md:37`, `land-suite-parallel.md:91`, `scripts-roles.md:4`,
  `test-value-queue.md:111`, `scripts/tests/test_arm_trace.py:75`. The composition page sentence
  **stands** (doc untouched).
- **Followup 1** (text): `docs/harness/TOOLBELT.md:12-17` — "its last line printed" → the gate-table
  command and its `# NN gates catalogued; …` census line (`make explain ARGS=--map`: 93 lines,
  census at line 80, last line `#   law-check`); snapshot date 15 → **14 December 2026**
  (`1084f1eaa` 14 Dec 11:47, table commit `688f938f4` 14 Dec 13:17). Numbers 111/35/3/73/0 and the
  `c0ca5ef29` sha unchanged.
- **Followup 2** (worklog truths): previous worklog header `Tip at end: b735a558b` → **`e540e3c27`**;
  `Files touched: 11` → **9** (`git diff --name-only c0ca5ef29..e540e3c27`); §2 names **both**
  `legacy-composer-s2-backend` (line 159) and `-pass2` (line 156).
- **Followup 3** (trial-merge conflicts in 4 derived/state files) — **lander's**, not touched. The two
  skipped items of the previous brief still premise the unlanded `lane/harness-router-no-card`.

## The census trap this pass hit

`evidence/projection/census.py::consumers` greps the tracked tree: a file under `evidence/` is a
**record** consumer. This pass's work log names the `tip-audit` target, so tip-audit's record leg
moves 30 → 31 (total 69 → 70) and `docs/projection-layer-design.md` §6's rows and pinned sum
(280 → 281) move with it, committed after the worklog. `STATE.md` stays an `explain` docs consumer
(it names `explain_gates.py`) and a `tip-audit` docs consumer, so those legs do not move.

## Last thing that worked

`uv run python scripts/rederive.py` at the tip: every pin matches. Owning doc tests
(`test_harness_docs`, `test_check_doc_headings`, `test_projection_census`, `test_view`) green on the
clean tip. `make verify-changed BASE=e540e3c27`: 0 python changed, static stage 16.5 s. `static_delta
--base e540e3c27` PASS; `check_sizes --changed e540e3c27` vacuous; seam `--base e540e3c27` 0 touches;
`make harness-docs` exit 0. The walls audit (`ARGS=--require-tip`): 1 red = the stale
`evidence/suite_green.json` receipt — **the lander's** (brief forbids `land-suite` here).

## Next command

Lander: rebase onto the then-current floor and re-run `rederive.py` at the rebased clean tip; the
conflict set is unchanged from the review (STATE.md, `docs/projection-layer-design.md` §6,
`evidence/projection/census.json`, `scripts/tip_stamps.json`) with §6/`census.json` now one record
consumer higher on tip-audit. No code changed on this branch, so no fresh suite receipt is needed
for *this* pass — the floor's receipt is the one that is stale.
