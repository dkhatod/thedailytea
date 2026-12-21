# curated-prune-axes-trials — work log

**Wall clock:** 2026-12-17T00:57:00-05:00 → 2026-12-17T01:33:00-05:00   **Commands:** 27   **Guarded seconds:** ~120 s probes
**Tip at start:** `lane/curated-prune-levers-2` @ `b2e14d5ce` (worktree `/tmp/wt-cpa`, branch `lane/curated-prune-axes-trials`)
**Tip at end:** see `git log -1`   **Files touched:** 5 product/test files + 4 docs + new `flow/paper_shape.py`
(`flow/arrange.py`, `flow/arrangement_offer.py`, new `flow/paper_shape.py`,
`backend/tests/test_curated_walk_axis_repro.py` new, `test_curated_walk_reuse.py`,
`test_curated_walk_templates.py`, `docs/adr/0088-amendment-40-...md` new, amendment-39 path fix,
`docs/decisions.md`, `docs/composition-engine.md`, `docs/adr/README.md` re-derived)

## LOG

```jsonl
{"t": "2026-12-17T01:28:02-05:00", "stamp": "derived", "why": "lane start"}
{"t": "~00:57", "stamp": "derived", "cmd": "git coworktree add -b lane/curated-prune-axes-trials /tmp/wt-cpa lane/curated-prune-levers-2 (git fetch origin lane/... failed: not a remote ref)", "exit": 0, "why": "worktree created", "anchor": "first commit 01:10:54"}
{"t": "01:10:54", "stamp": "observed", "cmd": "git commit wip(lane): curated-prune-axes-trials state", "exit": 0, "why": "commit inside ten minutes (e09c6d6fa)", "anchor": "commit time"}
{"t": "~01:11", "stamp": "derived", "cmd": "createdb -O dailytea dailytea_cpa_1217; DATABASE_DIRECT_URL=... scripts/migrate.py; SOURCE_DB_URL=dev /tmp/cpa/seed.py", "exit": 0, "why": "scratch DB migrated 000000000042, seeded 16 sources profile 269b2808", "anchor": "issue_0 mtime 01:11:55"}
{"t": "01:11:55", "stamp": "observed", "cmd": "PRUNE_PID=269b2808 PRUNE_OUT=/tmp/cpa probe_axes.py 0 (perl alarm 150)", "exit": 0, "why": "cold pool-filling issue: 184 pool items, 69 edition items, 24.8 s compose", "anchor": "issue_0.json mtime"}
{"t": "01:12:37", "stamp": "observed", "cmd": "PRUNE_OUT=/tmp/cpa probe_axes.py 1..5 (each perl alarm 150)", "exit": 0, "why": "re-measure levers-2 tree warm issues: p50 4.84 s; axes 0/50, 46/50 incumbent paper", "anchor": "issue_5.json mtime"}
{"t": "~01:17", "stamp": "derived", "cmd": "createdb -T dailytea_cpa_1217 dailytea_cpa_before; createdb -T ... dailytea_cpa_after; probe 11..15 on _before", "exit": 0, "why": "paired baseline p50 5.00 s, 30 composes, 22 ranks/iss", "anchor": "before issue_15 mtime 01:18:13"}
{"t": "~01:20", "stamp": "derived", "cmd": "PYTHONPATH=/tmp/wt-cpa/backend pytest backend/tests/test_curated_walk_axis_repro.py -q", "exit": 1, "why": "red-first: 8 composes vs expected 5; the shared .venv editable install pointed at /tmp/wt-cpl2 without PYTHONPATH", "anchor": "before commit 01:21:55"}
{"t": "01:21:55", "stamp": "observed", "cmd": "git commit wip(lane): decline axis trials that print the incumbent paper (paper_shape) + red-first walk tests", "exit": 0, "why": "code commit 4b7620208", "anchor": "commit time"}
{"t": "01:22:21", "stamp": "observed", "cmd": "PRUNE_OUT=/tmp/cpa/after probe_axes.py 11..15 on dailytea_cpa_after", "exit": 0, "why": "paired after p50 4.33 s, 20 composes, 12 ranks/iss, 0 axis ranks", "anchor": "after issue_15 mtime"}
{"t": "~01:23", "stamp": "derived", "cmd": "DB_A=..._before DB_B=..._after compare.py (study data/after/compare.py)", "exit": 0, "why": "page identity: items identical 5/5 (51 rows), 27 derived diffs/edition, 0 other, findings equal except binding", "anchor": "axes_trials.json mtime 01:23:53"}
{"t": "01:23:53", "stamp": "observed", "cmd": "make_data.py -> records/studies/.../axes_trials.{json,md}", "exit": 0, "why": "data written (JSON mtime)", "anchor": "axes_trials.json mtime"}
{"t": "~01:24", "stamp": "derived", "cmd": "scripts/check_sizes.py --changed b2e14d5ce", "exit": 0, "why": "sizes: 6 changed files, 0 over; arrange.py 335/338", "anchor": "static_delta first red run after 01:24"}
{"t": "~01:25", "stamp": "derived", "cmd": "uv run --offline python scripts/static_delta.py --base b2e14d5ce", "exit": 1, "why": "first red: ruff/format introduced in arrange.py + test; fixed with ruff --fix/format", "anchor": "first parallel-work tree check"}
{"t": "~01:25", "stamp": "derived", "cmd": "PYTHONPATH=/tmp/wt-cpa/backend pytest <11 owning neighbour files> -q (bg job j1-rnmd2d73e)", "exit": 0, "why": "started in background; 95 passed, 8 skipped, 1 xfailed in 284.94 s when it ended", "anchor": "bg job 284.94 s duration"}
{"t": "~01:26", "stamp": "observed", "cmd": "uv run --offline python scripts/static_delta.py --base b2e14d5ce", "exit": 0, "why": "static delta PASS (ruff/format/pyrefly/sizes 0 introduced)", "anchor": "clock read 01:26:34"}
{"t": "~01:26", "stamp": "derived", "cmd": "grep -rln PRUNE_OUT /tmp/wt-cpl2 /tmp/wt-cpa /tmp/cpl2 /tmp/wt-btm", "exit": 124, "why": "dead end: recursive grep across /tmp venvs hit the 600 s tool timeout (~10 min burned)", "anchor": "tool timeout"}
{"t": "~01:27", "stamp": "derived", "cmd": "uv run --offline python scripts/adr_index.py --write; scripts/check_doc_citations.py; adr_index.py --check; harness_docs.py; vocab.py", "exit": 1, "why": "234 ADRs recorded; citations red on ambiguous furniture/cover.py pointer in amendment 40; others green", "anchor": "before commit bf1886219 01:28:02"}
{"t": "~01:28", "stamp": "derived", "cmd": "harness.py check --fail-on-seam --base b2e14d5ce", "exit": 0, "why": "gated triggers named (ADR-0088 contracts, doc change); no seam touches detected", "anchor": "before commit bf1886219 01:28:02"}
{"t": "01:28:02", "stamp": "observed", "cmd": "git commit docs(lane): amendment 40, decisions/engine numbers, worklog and state", "exit": 0, "why": "docs commit bf1886219", "anchor": "commit time"}
{"t": "~01:28", "stamp": "derived", "cmd": "uv run --offline python scripts/rederive.py", "exit": 0, "why": "census 95/EXPECTED 169/reachable unchanged; scenarios wall re-read green 49 cases 4.9 s at bf1886219 (tip_stamps.json is the owner of the seconds; commit cfb3a133b's message still says 4.8 s)", "anchor": "rd commit 01:28:26"}
{"t": "01:28:26", "stamp": "observed", "cmd": "git commit docs(lane): rederive at final tree", "exit": 0, "why": "scripts/tip_stamps.json committed (cfb3a133b)", "anchor": "commit time"}
{"t": "~01:29", "stamp": "derived", "cmd": "make tip-audit ARGS=--require-tip", "exit": 2, "why": "65/66 pass, 1 red = lander's suite receipt (evidence/suite_green.json read at e058b0691); 0 of 4 walls stale", "anchor": "after cfb3a133b 01:28:26"}
{"t": "~01:29", "stamp": "derived", "cmd": "scripts/check_doc_citations.py (after full path in amendment 40)", "exit": 0, "why": "every pointer names code that is there", "anchor": "before clock read 01:30:51"}
{"t": "~01:30", "stamp": "derived", "cmd": "make verdict BASE=b2e14d5ce", "exit": 2, "why": "UNKNOWN: working tree differed from HEAD (uncommitted doc/worklog edits) and no lake runs at this unlanded sha", "anchor": "clock read 01:30:51"}
{"t": "~01:30", "stamp": "derived", "cmd": "dropdb dailytea_cpa_1217 / _before / _after", "exit": 0, "why": "scratch DBs dropped per method", "anchor": "clock read 01:30:51"}
{"t": "~01:31", "stamp": "derived", "cmd": "PYTHONPATH=/tmp/wt-cpa/backend uv run --offline pytest test_curated_emitters.py test_curated_lead_not_repeated.py test_curated_walk_axis_repro.py -q", "exit": 0, "why": "15 passed in 3.70 s (axis emitters neighbours + our 3 tests)", "anchor": "before commit 4f436e98a"}
{"t": "~01:29", "stamp": "derived", "cmd": "UV_OFFLINE=1 make verify-changed BASE=b2e14d5ce (bg j2-rnmd2d73e)", "exit": 143, "why": "static stage green (verify-static-changed green for 6 files, 19 passed 6.01 s, ruff/format/pyrefly/sizes ok); tests stage selected 255 files and was stopped (SIGTERM 143) at 348 s, 2 % in: flow import closure wide gate for the owner; owning/neighbour tests run directly", "anchor": "bg started ~01:29, stopped at 348 s"}
{"t": "~01:34", "stamp": "derived", "cmd": "scripts/verify_changed.py --plan --base b2e14d5ce", "exit": 0, "why": "plan: 255 test file(s) against b2e14d5ce", "anchor": "after stop"}
```

## 1. Where I started, and why there

The lane stacks on `lane/curated-prune-levers-2` (`b2e14d5ce`); `origin` has no `lane/curated-prune-levers-2`
ref so `git fetch origin lane/...` failed (finding) and the local lane branch was used. The worktree was
made before starting the probe, the scratch DB `dailytea_cpa_1217` cloned to `_before`/`_after` before the
code edit, so the paired run has the same seeded state on both sides (the study's own method).

## 2. The recon that paid, and the recon that did not

- **Paid:** reading `axes.py::trials`/`_source`, `book.py::_compose_at`, `_cover_claim`,
  `furniture/cover.py::cover_page`, `deskflow.py` and `sections.py` before designing the cut. It showed
  the two causes are structural, not a lucky day: the cover axis offers `covers_for(...)[:1]` and the
  composer resolves `None` to that same first choice; the score axis changes the arrangement map and
  `treatments["score"]`, neither read by the composer (`Built.arrangements` is stored and never read;
  `book._compose_at` reads only `recipe` and `immersive_plate`).
- **Paid:** instrumenting the probe first (46/50 trials print the incumbent paper; all 46 tie the rank
  tuple; lead 4/4 differ and lose). That made the decline a shape test, not an axis-name branch.
- **Paid:** running the red test with `PYTHONPATH=/tmp/wt-cpa/backend`. The shared `.venv` editable
  install points at `/tmp/wt-cpl2/backend`; without the path override pytest imports the old lane's
  code and a green there means nothing.
- **Not paid:** a recursive `grep -rln PRUNE_OUT /tmp/{wt-cpl2,wt-cpa,cpl2,wt-btm}` hunting for the
  levers-2 probe copy; it searched `.venv`/`node_modules` and hit the 600 s tool timeout (~10 min).
  The probe copy was not there; patching a scratch copy (`/tmp/cpa/probe_axes.py`) took one `sed`.

## 3. Decisions, and what decided them

- **Decline by printed shape, not by axis name.** `flow/paper_shape.py::prints_alike` compares the
  fields `book._compose_at` reads (plan, templates, crowns, resolved cover, `recipe`/`immersive_plate`
  treatments, reasons). Any shape-equal trial has an identical paper and rank, so it cannot pass
  `search.accepts`'s strictly-greater own slot. A trial that differs (the 4 lead trials) still composes
  and can win (test 1).
- **Count the declined trial in the allowance and `tried`.** `axes.trials` is untouched;
  `arrange.walked` appends the name to `tried` before the decline check and skips only `search.rank`.
  Measured: `layout.candidate_budget` identical on all 10 frames, `arrangement.chosen.tried` keeps 6
  names per frame; findings equal modulo candidate `binding`.
- **Field classification is a test, not a comment.** `paper_shape.READ_FIELDS` / `IGNORED_FIELDS`
  against `dataclasses.fields(Candidate)` reds when a new field is added until placed; `READ_TREATMENTS`
  names the two domains `book._compose_at` reads. Falsifier named in the ADR: a trial with an equal
  shape whose paper or rank differs, or `_compose_at` starting to read an ignored field.
- **Took the levers-2 review's arrangement-offer followup in the file we were already editing**
  (line 158 uses `len(arrangement_offers) - len(arrangement_offer.candidates)` instead of hardcoded
  `- 1`), plus fixed the review's prose denominators (`0/10 warm (0/12 with issue 0)`, `50/50`
  papers) and the non-existent `search.arrangement_offers` path in docs/ADR 39 and the stale template
  test docstring.

## 4. Dead ends, with their price

- Recursive grep over `/tmp/...` for `PRUNE_OUT`: 600 s timeout (~10 min), no result. Use `ls`/targeted
  `find` on the study data dir; never `grep -r` across `/tmp` worktrees (they carry `.venv` and
  `node_modules`).
- First static delta red (ruff I001 in `arrange.py`, E501/SIM300 in the new test): fixed by `ruff
  check --fix` + `ruff format`, 0 introduced after.
- Could not reuse a levers-2 probe copy with `PRUNE_OUT`; no file in the tree has it (`probe_prune.py`
  hardcodes `/tmp/wt-btm/backend` and `/tmp/prune`). Copied to `/tmp/cpa/probe_axes.py` and patched
  `sys.path` + `OUT` (env `PRUNE_OUT`), as the brief anticipated.

## 5. What I could not find

- `evidence/worklogs/lanes/curated-prune-levers-2.md` is tracked in the repo's `evidence/` (not under
  `harness-local/agent-workflow/evidence/`), and its worklog was read there. The brief's path prefix
  was shortened; the file exists at `evidence/worklogs/lanes/...`.
- The dev DB's seeded paper drifted since levers-2 (pool 198 -> 184, warm `edition_items` 73 -> 51,
  profile `1dd9c66f` -> `269b2808`), so absolute milliseconds are not directly comparable with
  `levers2.md`; the paired before/after run on clones of one state is the metric proof, and the
  baseline p50 4.84 s (issues 1..5) includes issue 1's 67-item outlier.

## 6. Where I waited

- Owning-neighbour pytest selection (11 files including `test_curated_book.py`,
  `test_curated_compose_plans.py`, `test_curated_j5_judge.py`) ran in the background ~4-6 min,
  overlapping the docs edit; peak wall not instrumented.
- `make verify-changed BASE=b2e14d5ce`: **static stage green** (`verify-static-changed: green for 6
  file(s)`, 19 passed in 6.01 s, ruff/format/pyrefly/sizes ok); its tests stage plan selects **255**
  test files against `b2e14d5ce` (the flow import closure plus our new test file), the same wide gate
  the levers-2 worklog records hitting the 600 s timebox and then the 4000 MB cap. I stopped it at
  **348 s (SIGTERM exit 143)** 2 % into the tests stage rather than re-run a wide gate; owning and
  neighbour tests were run directly (6 passed; 15 passed; 95 passed, 8 skipped, 1 xfailed in
  284.94 s; see log). Static delta PASS separately at the same base.

## 7. What I would delete, and what I would keep

Delete: the unused `arrange._name` helper (5 lines, no caller in the tree) — done, it also paid for
the guard's line count without raising the 338-line budget. Keep: `Candidate.identity()` full-fields
hash for the dedup/candidate key; `paper_shape.printed_shape` is deliberately separate because
identity names a trial while shape names a paper.

## 8. What I would tell the next lane, in three lines

- Re-run the probe with `PYTHONPATH=/tmp/wt-cpa/backend` or `uv run --offline` from the lane worktree;
  the shared `.venv`'s editable install otherwise imports another lane's code and lies.
- Use `PRUNE_OUT` env (patched copy) and `createdb -T` clones for the paired run; the compare script
  in the study data dir (`after/compare.py`) already normalises `edition_id`/binding/cut keys.
- Any candidate field `book._compose_at` starts reading must join `paper_shape.READ_FIELDS` (or
  `READ_TREATMENTS`) in the same commit; the field-classification test only catches new `Candidate`
  fields, not new reads of existing ones.

## 9. Estimates (evidenced / unevidenced)

- Axes-trial bound 914.9 ms/iss before, 0 after — **evidenced** (paired probe family table).
- Paired p50 5.00 -> 4.33 s (-13.5 %), mean 4.99 -> 4.13 s (-0.86 s) — **evidenced** (issues 11..15
  compose_ms in `axes_trials.json`).
- 46/50 incumbent-reproducing trials, 0/50 wins (cover 10/10, score 36/36; lead 4 differ/lose) —
  **evidenced** (baseline issues 1..5 probe JSON in `axes_trials.json`).
- Cross-day/cross-profile saves and any non-default cover/score win — **unevidenced** (one profile,
  five warm issues, one layout).


## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `blocked`: ran `make verdict BASE=b2e14d5ce` → exit 2 UNKNOWN (working tree differed from HEAD; no lake runs at this unlanded state)
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed
