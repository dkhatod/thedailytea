# curated-prune-levers-2 — work log

**Wall clock:** 2026-12-16T20:10:00-05:00 → 2026-12-16T21:20:00-05:00   **Commands:** 30   **Guarded seconds:** unknown
**Tip at start:** `origin/land/final5` `c7178e1f5` + `lane/curated-prune-templates` `528fb141b` (merged `--no-ff`)
**Tip at end:** see `git log -1`   **Files touched:** 8 tracked (`flow/search.py`, `flow/arrange.py`,
`flow/arrangement_offer.py` new, two tests, ADR amendment 39, `docs/decisions.md`,
`docs/composition-engine.md`, `docs/adr/README.md`)

## LOG

```jsonl
{"t": "2026-12-16T20:10:00-05:00", "stamp": "derived", "why": "lane start"}
{"t": "2026-12-16T20:12:00-05:00", "stamp": "observed", "cmd": "git coworktree add -b lane/curated-prune-levers-2 /tmp/wt-cpl2 origin/land/final5; git merge --no-ff lane/curated-prune-templates", "exit": 0, "why": "stack: templates not in origin/land/final5 (merge-base check); 3 derived conflicts (STATE.md, census.json, tip_stamps.json) resolved to HEAD and re-derived later"}
{"t": "2026-12-16T20:16:00-05:00", "stamp": "observed", "cmd": "createdb -O dailytea dailytea_cpl2_1216; DATABASE_URL=... migrate.py; seed.py (SOURCE_DB_URL=dev dailytea)", "exit": 0, "why": "scratch DB, migrated to 000000000042, 16 sources, profile 1dd9c66d"}
{"t": "2026-12-16T20:19:00-05:00", "stamp": "observed", "cmd": "PRUNE_PID=... PRUNE_OUT=/tmp/cpl2 probe_prune.py 0..5 (issue 0 fills the pool; 1..5 warm)", "exit": 0, "why": "post-templates baseline: p50 9.72 s, 72 composes/iss, families"}
{"t": "2026-12-16T20:24:00-05:00", "stamp": "observed", "cmd": "uv run pytest backend/tests/test_curated_walk_reuse.py (2 new tests) -q", "exit": 1, "why": "red-first: crowns recomposed (a4,cand,0.0) and (a4,cand,0.5) twice; brief_columns offered"}
{"t": "2026-12-16T20:26:00-05:00", "stamp": "observed", "cmd": "probe_prune.py 6..10 on dailytea_cpl2_1216, cloned to _b first", "exit": 0, "why": "first paired probe (data-prune variant of brief_columns)"}
{"t": "2026-12-16T20:34:00-05:00", "stamp": "observed", "cmd": "probe_prune.py 6..10 on _b (data-prune variant: desk_options.news -> [brief_band])", "exit": 0, "why": "found the allowance shrank 5 -> 4 on crown-free frames (trials 10 -> 9/iss): rejected, reverted the data edit"}
{"t": "2026-12-16T20:42:00-05:00", "stamp": "observed", "cmd": "uv run pytest backend/tests/test_curated_walk_reuse.py backend/tests/test_curated_walk_templates.py -q", "exit": 0, "why": "green at the declined-offer shape: 3 passed"}
{"t": "2026-12-16T20:45:00-05:00", "stamp": "observed", "cmd": "uv run pytest backend/tests/test_curated_j5_judge.py test_curated_score_flatplan.py test_curated_scale.py test_curated_compose_settle.py test_curated_settle_cost.py test_curated_suite_arrangement.py -q", "exit": 0, "why": "owning neighbours: 37 passed, 1 xfailed, 330.5 s"}
{"t": "2026-12-16T20:51:00-05:00", "stamp": "observed", "cmd": "uv run pytest backend/tests/test_curated_crown.py -q", "exit": 0, "why": "the crown's own suite: 4 passed, 125.75 s"}
{"t": "2026-12-16T21:03:00-05:00", "stamp": "observed", "cmd": "createdb -T clones _c_before/_c_after; probe 11..15 base code (git checkout 3b2992c3e -- flow files), then changed code", "exit": 0, "why": "paired proof: before p50 12.61 s (72 composes), after 10.49 s (57 composes)"}
{"t": "2026-12-16T21:07:00-05:00", "stamp": "observed", "cmd": "compare.py DB_A=_c_before DB_B=_c_after; findings_diff.py", "exit": 0, "why": "page identity: items identical 5/5, 29 derived leaves/edition, only tried differs (2 findings/edition); candidate_budget identical"}
{"t": "2026-12-16T21:12:00-05:00", "stamp": "derived", "cmd": ".venv/bin/python scripts/check_sizes.py --changed 3b2992c3e", "exit": 0, "why": "first red: arrange.py 348/338, search.py 392/369 -> split the offer to flow/arrangement_offer.py; now 337/338, 359/369, new file 38"}
{"t": "2026-12-16T21:16:00-05:00", "stamp": "observed", "cmd": "make verify-changed BASE=3b2992c3e", "exit": 2, "why": "static green (19 passed, ruff, format, pyrefly, card, sizes); its make tests stage selected 254 of 823 files for the flow import closure and was killed at the 600 s timebox (exit 124); rerun with TIMEOUT=2300 in the background"}
{"t": "2026-12-16T21:22:00-05:00", "stamp": "observed", "cmd": "make verify-static-changed BASE=3b2992c3e; scripts/static_delta.py --base 3b2992c3e", "exit": 0, "why": "static green at the tip (5 files; ruff/format/pyrefly 0 introduced, 0 pre-existing; sizes 0 over); static_delta PASS"}
{"t": "2026-12-16T21:25:00-05:00", "stamp": "observed", "cmd": "make tip-audit ARGS=--require-tip", "exit": 1, "why": "65/66 pass, 0 of 4 walls stale; the 1 red is the lander's suite receipt (evidence/suite_green.json read at e058b0691 = origin/land/final5's tree) — reproduced at base 3b2992c3e in a detached worktree: 65/67, 2 red (the same suite receipt + the scenarios wall this lane re-read)"}
{"t": "2026-12-16T21:35:00-05:00", "stamp": "observed", "cmd": "make tests FILES=\"$(cat /tmp/cpl2-run/files.txt)\" TIMEOUT=2300 (the verify-changed selection, 254 files, background)", "exit": 137, "why": "memory cap, not a test failure: 0 failing, 17 % in at 1168 s, peak 4102 MB vs cap 4000 MB guessed (no recorded peak for any of the 254 files); the selection cannot finish in one invocation at the default cap — wide-gate question for the owner"}
{"t": "2026-12-16T21:38:00-05:00", "stamp": "observed", "cmd": "pytest backend/tests/test_curated_compose_plans.py test_curated_book.py test_curated_compose_db.py test_curated_cache_isolation.py test_curated_compose_page.py -q", "exit": 0, "why": "remaining walk-touching neighbours run directly: 58 passed, 8 skipped, 12 s"}
```

## 1. Where I started, and why there

`origin/land/final5` (`c7178e1f5`) did not contain `lane/curated-prune-templates` (`528fb141b`), so the
lane merged it `--no-ff` first (three derived conflicts — `STATE.md`, `evidence/projection/census.json`,
`scripts/tip_stamps.json` — resolved to HEAD and re-derived at the lane tip). Base for the checks:
`3b2992c3e` (that merge). Then the study's probe on the templates-pruned tree, which is what the brief
asks for: the study's lever ranking is pre-templates.

## 2. The recon that paid, and the recon that did not

- Paid: `git diff` + reading `flow/search.py::crowns`, `rank`, `best_at` end to end. `crowns` called
  `best_at` only to read the step; the paper it wanted is the incumbent already in hand and
  `PagePlan.scale_step` states it. 20/20 duplicate keys measured.
- Paid: `Built.arrangements` has **no reader** in `backend/app/` — that is why every arrangement
  option prints the same paper, and it is a stronger fact than the 0-wins measurement.
- Paid: checking the budget *after* the first probe. My first shape (data prune of
  `score.desk_options.news`) kept the paper identical but dropped `composed_calls` by 5 on the frames
  where no crown runs: allowance 5 -> 4, trials 10 -> 9/issue, `layout.candidate_budget` changed on
  one frame per issue. The templates lane's lesson is exactly this and the 14 December ruling forbids
  it; reverted the data edit and declined the offer in the walk instead, counting it.
- Not paid: reading `docs/decisions.md` late. The 14 December entries ("memoise compositions", "a
  budget is an input") decide both the arrangement shape and the scale-step deferral; they were read
  after the first probe rather than before.

## 3. Decisions, and what decided them

- **Crowns reuse `composed.scale_step`** (no cache, no key): `search.crowns` reads the incumbent paper
  the family before it composed; `arranged.walked` passes `reused_steps.append` so the declined walk
  still counts in `composed_calls`.
- **The walk composes each printed desk's default arrangement only**; the declared options stay
  offers (`flow/arrangement_offer.py::arrangement_offers`) and count in the denominator. `tried` in
  `layout.arrangement.chosen` loses the declined candidate name; everything else in the paper is
  identical (measured, 5 paired editions).
- **The scale steps `+0.5`/`+1.0` are measured but not pruned.** 0 of 30 unpinned `best_at` chose
  them (warm 0 of 24), but `-1.0` was chosen 3/30 in the cold issue and the study's base chose
  `-0.5` 54/109, and pruning the ladder 5 -> 3 sends `composed_calls` 55 -> 33/frame: budget 5 -> 3,
  trials 10 -> 6/issue. Blocked on the budget-as-input design (the ruling's full form), not on the
  paper.
- **`axes_trials` (0 wins/50, 1 222 ms/iss) left alone**: it is the style's declared axes, and
  removing them changes `tried` and the search's design.
- **Size gate**: `arrange.py` 348/338 and `search.py` 392/369 were red after the edit; split the
  arrangement offer into `flow/arrangement_offer.py` (38 lines) rather than raise or compress.
  Updated the templates lane's allowance formula in `test_curated_walk_templates.py` for the declined
  term (`expected` now adds `declined`), and the unit typo the review flagged in `arrange.py`'s
  template comment (16 candidates / 80 composes).

## 4. Dead ends, with their price

- **Data-pruning `news:brief_columns`** (one line of `rules.json`): 1 probe pair (~4 min) to see the
  allowance drop to 4 on crown-free frames. Reverted. Cost: the `_b` clone (6 issues) is spent.
- **A `reused` callback closure** in `walked` cost 4 lines against a zero-headroom budget; replaced
  by a `reused_steps: list[int]` accumulator (`reused_steps.append`).

## 5. What I could not find

- Whether a non-news desk's `score.desk_options` option ever appears in a real day: in these five
  issues only `news` printed — `watching`/`more` options were never offered (0 candidates), so
  their decline rests on the code fact (`Built.arrangements` unread), not on a measurement.
- A `make verify-changed` test receipt in one pass: the selection is 254 files and the `tests` stage
  timebox is 600 s (`scripts/tests_cmd.py` default `TDTOBS_TESTS_TIMEOUT`); the templates lane hit
  the same wall. Owning tests were run directly; the selected suite re-run with `TIMEOUT=2300`.

## 6. Where I waited

- `make verify-changed BASE=3b2992c3e` tests stage: 602.9 s then killed (exit 124, 600 s timebox).
  Re-run as `make tests FILES="<254 files>" TIMEOUT=2300` (file list from `verify_changed.py --plan`):
  killed again, `exit 137`, peak 4102 MB against a 4000 MB cap **guessed** ("no recorded peak for
  254 of 254 file(s)"), 0 failing, 17 % in at 1168 s. The flow import closure reaches 254 test
  files and cannot finish in one `make tests` at the default cap: a wide gate for the owner, not a
  lane's to widen (`docs/harness/HEAD.md`). Owning and neighbour tests were run directly instead.
- `make tip-audit ARGS=--require-tip` at the lane tip: 65/66, the one red is `suite green at this
  tree` — the receipt's digest is over the whole tracked tree and was read at `e058b0691`
  (`origin/land/final5`); every lane tip diverges from it until the lander runs `make land-suite`.
  Reproduced at base `3b2992c3e` (detached worktree): 65/67, the same red plus the `scenarios`
  wall this lane then re-read. Not this lane's to run: `make land-suite` is the full suite and
  `docs/harness/HEAD.md` forbids a wide gate in a lane.
- The heavy `test_curated_crown.py` took 125.75 s (the 60 s stack dump printed during it).

## 7. What I would delete, and what I would keep

Delete: `search.candidates` as a name (it is `arrangement_offer.candidates` now; `arrange.candidates`
still aliases `search.candidates` for old callers). Keep: `score.desk_options` as declared data —
it funds the allowance denominator and names each desk's legal arrangements.

## 8. What I would tell the next lane, in three lines

- The denominator is offers x steps: any prune of a composer offer (templates, arrangement options,
  crown walk, scale ladder) must either keep the offer counted or wait for the budget-as-input design.
- Probe with `/tmp/wt-cpl2/.venv/bin/python` (`uv run --offline` builds it in 0.2 s), clone the DB
  with `createdb -T` before a paired run, and copy `probe_prune.py` per tree for `sys.path`.
- `check_sizes` treats `arrange.py` as zero-headroom (338): the next edit there needs a split.

## 9. Honest numbers

- Post-templates warm (issues 1..5): compose p50 **9.72 s**, mean 10.25 s, 72 composes/iss (evidenced:
  `/tmp/cpl2/issue_*.json`, `levers2.json`).
- Paired before -> after (issues 11..15, cloned DB, back-to-back): p50 **12.61 -> 10.49 s (-2.12 s,
  -16.8 %)**, composes 72 -> 57/issue, levers' measured cost 1 862 ms/iss (evidenced:
  `/tmp/cpl2-pair-before2`, `/tmp/cpl2-pair-after2`, `compare.py`, `findings_diff.py`).
- Page identity: 5/5 editions `edition_items` equal (56 rows), 29 `edition_id`-derived plan leaves per
  edition, 0 other diffs, 2 `tried` findings per edition, `candidate_budget` identical (evidenced:
  `findings_diff.py`).
- Scale-step prune left on the table: 1 010 ms/iss (`+0.5` 509 + `+1.0` 501), evidenced above.

## 10. Tools I did not use, and why

- `make find` — not_needed: `git grep` on the named flow modules was the index.
- `make explain` — not_needed: the gates were named by the brief and `harness.toml`.
- `make cost` — not_needed: every probe issue was capped with `perl alarm` at 150 s.
- `make verdict` — not_run: the merge gate belongs to the landing.
- `make lanes` — not_used: no other lane held the curated flow files.
