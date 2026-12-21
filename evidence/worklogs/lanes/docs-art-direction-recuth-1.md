# docs-art-direction-recuth-1 — work log

**Wall clock:** 2026-12-18T08:05:15-05:00 → 2026-12-18T09:00:57-05:00 (55.7 min)   **Commands:** 30   **Guarded seconds:** 49.4 s (owning tests) + 1,710.7 s (wall reads: 214.5 + 605.2 + 450.6 + 480.4 s)
**Tip at start:** 3b048f13b   **Tip at end:** (open — commit below)   **Files touched:** 2 (docs/art-direction.md, STATE.md) + worklog + derived stamps/census

## LOG

```jsonl
{"t": "2026-12-18T08:05:15-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-18T08:06:43-05:00", "stamp": "observed", "cmd": "make lane-start LANE=docs-art-direction-recuth-1 (worklog+sidecar created; commit 82dd217e2 at 08:06:43)", "exit": 0, "why": "start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/docs-art-direction-recuth-1 /tmp/wt-adr1 origin/land/final5", "exit": 0, "why": "worktree"}
{"t": null, "stamp": "none", "cmd": "git grep -n 'folio_mismatch' -- . ; git ls-tree -r --name-only HEAD | grep -E 'flow/invariants|flow/folios'", "exit": 0, "why": "proof"}
{"t": null, "stamp": "none", "cmd": "git log -p a17500e63..73f56f05b -- docs/art-direction.md (old lane edit fd4f71300)", "exit": 0, "why": "recon"}
{"t": null, "stamp": "none", "cmd": "git grep -n 'edition\\.(folio_mismatch|item_twice|reading_page_foreign|picture_missing|dead_page|glyph_overlap|word_cut)' -- '*.py' | grep -v tests", "exit": 0, "why": "proof"}
{"t": null, "stamp": "none", "cmd": "read governed paths: backend/app/curated/critic/art/*.py, contracts/art.py, contracts/type_ground.py", "exit": 0, "why": "reread"}
{"t": null, "stamp": "none", "cmd": "git show a17500e63:docs/art-direction.md vs floor docs/art-direction.md (floor had pre-edit row and paragraph)", "exit": 0, "why": "recon"}
{"t": null, "stamp": "none", "cmd": "python scripts/check_doc_freshness.py; check_doc_citations.py; check_doc_headings.py; harness_docs.py", "exit": 0, "why": "docs"}
{"t": "2026-12-18T08:06:43-05:00", "stamp": "observed", "cmd": "git commit (docs/art-direction.md + STATE.md + worklog): 82dd217e2", "exit": 0, "why": "commit"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python -m pytest scripts/tests/test_check_doc_freshness.py scripts/tests/test_check_doc_citations.py scripts/tests/test_projection_census.py scripts/tests/test_concepts.py -q", "exit": 0, "why": "tests"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed --base 3b048f13b (wrong spelling; --changed got HEAD)", "exit": 0, "why": "sizes"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 3b048f13b", "exit": 0, "why": "static"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed 3b048f13b --base 3b048f13b (vacuous: docs-only, no budget-scoped code file changed)", "exit": 0, "why": "sizes"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 3b048f13b", "exit": 0, "why": "seam"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (refreshed parameter-proofs at 82dd217e2: green in 214.5 s)", "exit": 0, "why": "derive"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_audit.py --require-tip (90/91, sole red = lander suite receipt; tree dirty)", "exit": 1, "why": "audit"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=3b048f13b (wall-signal red: tip_stamps.json uncommitted)", "exit": 2, "why": "gate"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (worklog in tree: census updated 204/151; projection quotes written)", "exit": 0, "why": "derive"}
{"t": "2026-12-18T08:18:33-05:00", "stamp": "observed", "cmd": "git commit worklog/STATE/census/projection doc/tip_stamps: 2aeb72b27", "exit": 0, "why": "commit"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py at 2aeb72b27 (report updated; stamps skipped dirty)", "exit": 0, "why": "derive"}
{"t": "2026-12-18T08:22:05-05:00", "stamp": "observed", "cmd": "git commit harness/report/report.{md,html}: b8cd83b04", "exit": 0, "why": "commit"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py at b8cd83b04 (walls: parameter-proofs green 450.6 s; sabotage red 605.2 s — 67/68, 1 BASELINE RED)", "exit": 0, "why": "derive"}
{"t": "2026-12-18T08:43:20-05:00", "stamp": "observed", "cmd": "git commit scripts/tip_stamps.json (sabotage red 67/68, parameter-proofs green): eaae4d8b2", "exit": 0, "why": "commit"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py at eaae4d8b2 (sabotage re-read because red-at-another-tree: 65/68, 2 BASELINE RED, 1 WRONG REASON; 480.4 s)", "exit": 0, "why": "derive"}
{"t": null, "stamp": "none", "cmd": "ran the 64 distinct catalogue gates directly: 1 red = pytest backend/tests/test_architecture.py::test_contract_source_modules_exist[Product code never imports telemetry] — missing app.composition, app.rankers", "exit": 1, "why": "proof"}
{"t": null, "stamp": "none", "cmd": "git ls-tree --name-only 3b048f13b backend/app/ (no composition, no rankers) — the failing gate predates this lane", "exit": 0, "why": "proof"}
```

## 1. Where I started, and why there

Tip 3b048f13b, lane base 3b048f13b (floor from `origin/land/final5`; the brief said 3b048f13b or newer and
the fetch confirmed 3b048f13b). I read the brief and the pass2 review first. The review leaves one surviving
edit: `docs/art-direction.md` (ADR-0117 accepted, the check unbuilt, only `edition.folio_mismatch` exists).
The old lane's two other edits (profiles.py comment, docs/data-model.md §3 clause) are obsolete after
migration 0043 (land-76) and were not ported.

## 2. The recon that paid, and the recon that did not

- `git grep -n 'folio_mismatch'` → only `backend/app/curated/flow/folios.py:101` in code; ADR-0117 line 30 and
  `backend/tests/test_curated_book.py` as the only other carriers. Paid.
- `git ls-tree -r --name-only HEAD | grep invariants` → only `backend/tests/test_schema_invariants.py`; no
  `flow/invariants.py`. Paid.
- `git grep -n 'edition\.' docs/art-direction.md` → floor line 337 still claims the seven edition.* checks as
  built, and floor's following paragraph says every check is one rule in `critic/art/`. The floor did NOT
  already have the fix (land-76 did not touch this page). Paid.
- `git show a17500e63:docs/art-direction.md` vs floor: the old base already held the corrected row wording
  (proposed) and the corrected paragraph ("Every built check above is one rule in the module its row names,
  run by the critic (the flow, for `edition.folio_mismatch`)"), so the pass2 lane's diff only flipped
  proposed→accepted. On the new floor both halves are absent, so the re-cut applies the whole surviving
  art-direction edit (row + the adjacent paragraph that named `critic/art/` for every check) and bumps
  `verified:` after re-reading the governed paths. The floor's Movements row (which the earlier lane had
  also refined) was NOT touched: it is outside the surviving ADR-0117 edit and the brief says only that edit.
- Reading the governed paths (`critic/art/__init__.py` registry, `contracts/art.py`, `contracts/type_ground.py`)
  confirmed the §12 rows still name the live modules (`ghost`, `lineage`, `legible`, `ma`, `ration`/`native`/
  `dominant`, `subject` (`fitted`/`hidden`/`stills`), `movements`, `off_page`, `depth`) and that the edition
  row is the only one not in `critic/art/`. Paid: bumping `verified: 2026-12-16` to `2026-12-18` is backed by a
  re-read, not by a stamp.
- Bought nothing: probing `check_sizes --changed --base` spelling (see §4).

## 3. Decisions, and what decided them

- **Edit both the row and the following paragraph, not just the row.** The floor paragraph says every check
  above is one rule in `backend/app/curated/critic/art/`; once the row names `flow/folios.py` for
  `edition.folio_mismatch`, that sentence is false under its own row. The old lane's surviving wording makes
  the paragraph say "the module its row names ... (the flow, for `edition.folio_mismatch`)". Reversal: one
  line. Evidence: `flows/folios.py:101` and `critic/art/__init__.py:42-63`.
- **Bump `verified:` to 2026-12-18** because I re-read the three governed paths on this date; the freshness
  gate still saw the page fresh at 2026-12-16 (last governed changes: critic/art 2026-12-06, contracts/art.py
  2026-12-16, contracts/type_ground.py 2026-12-02), but not re-dating after a re-read would leave a stale
  stamp on a page I verified today. Reversal: one line.
- **Do not port the profiles.py comment or the data-model.md clause.** Brief + pass2 blocker 2: migration
  0043 dropped `profiles.composer`/`layout` and the legacy composer; the old edits are false on this floor.
  The seam check confirms the diff has no code seam touch (`no seam touches detected`, exit 0).
- **Worklog path** `evidence/worklogs/lanes/docs-art-direction-recuth-1.md` (no `lane-` prefix), per the
  pass2 followup and HEAD.md convention; `scripts/arm_trace.py` looks up `<lane>.md`.

## 4. Dead ends, with their price

- `uv run python scripts/check_sizes.py --changed --base 3b048f13b` printed "green (vacuous: nothing changed,
  so nothing was checked)". Cause: `--changed` takes an optional BASE value; with `--base` next it consumed
  const `HEAD`, and HEAD-vs-worktree was clean after my commit. Cost: 1 command, 2 s. Fix: `--changed <sha>`
  (or `make check-sizes-changed BASE=<sha>`). Then `--changed 3b048f13b --base 3b048f13b` still prints vacuous
  because `docs/*.md` is not in any budget scope; the honest whole-tree answer is `make check-sizes` (§9).
- `make verify-changed BASE=3b048f13b` exited 2 before running tests: `tip_stamps.py --signal` red at
  82dd217e2 because rederive had refreshed `scripts/tip_stamps.json` in the working tree but it was not
  committed. Cost: 1 command, 2 s. Fix: commit tips_stamps.json (the wall certificate) and re-run.
- `timeout` is not on this machine (`/bin/bash: timeout: command not found`); used the harness's own
  memguard via make targets and avoided hand wait loops. Cost: 1 command, <1 s.

## 5. What I could not find

- Which sabotage entry went BASELINE RED from rederive alone: rederive prints only the wall's verdict
  line, never the failing row. I recovered it by running the catalogue's 64 distinct gates directly
  (fast) and found one red gate, the pre-existing architecture contract above. A `--rows` summary on a
  wall read would have saved that sweep.
- Why the second sabotage read (eaae4d8b2) reported one more BASELINE RED and 1 WRONG REASON than the
  first (b8cd83b04) on an unchanged tree: both runs are recorded; the one reproducible red gate is the
  floor architecture test. A receipt of per-row status would answer it.
- Whether land-76 had partly fixed art-direction.md: it had not — the floor text was the pre-fix original.
  Confirmed by reading floor lines 328-346 and comparing with the old base blob.
- No tool printed the full list of the parameter-proofs wall's 56 inputs when it refreshed; `tip_inputs.py`
  exposes `wall_inputs(wall, declared)` requiring the declared table. I did not need the list; rederive did.
  A one-line `--show-inputs` on tip_stamps would have saved the guess about whether worklog/STATE commits
  could re-stale the wall (they do not: the final rederive at the last commit reported 0 of 4 walls to
  re-read).

## 6. Where I waited

- `rederive.py` ran the `parameter-proofs` wall refresh inline: 214.5 s measured, one wait ≥ 30 s. No detached
  wall was left owed.

## 7. What I would delete, and what I would keep

- **Delete**: the `--changed`'s vacuous-green wording for a non-code diff ("nothing changed") — it reads as a
  proof when it only means no budgeted code file changed; naming "no budget-scoped file changed" would stop
  a lane quoting it as the sizes gate.
- **Keep**: the `governs:` front matter on `docs/art-direction.md`. It is what made the governed-path re-read
  a 3-file check instead of a guess.

## 8. What I would tell the next lane, in three lines

1. The floor's art-direction.md was the un-fixed original; the re-cut is 4 lines in that one file plus
   `verified:` 2026-12-18 (governed paths re-read).
2. Re-cut commits before `verify-changed` or its `tip_stamps.py --signal` reds on an uncommitted
   `scripts/tip_stamps.json` from rederive (costs one round trip).
3. Never spell `check_sizes --changed --base <sha>`: it silently becomes HEAD-vs-worktree; the docs-only
   change has no budgeted code file, so `make check-sizes` is the whole-tree number. On this floor the
   guards wall reads red on the pre-existing `test_contract_source_modules_exist` (missing app.composition,
   app.rankers) and `tip_stamps.refresh` re-reads a red wall at every new HEAD (red-at-another-tree rule),
   so a red wall cannot reach 0-to-re-read; commit the red-reading stamp and cite the floor gate.

## 9. Honest numbers

- Owning doc tests at 82dd217e2: **66 passed in 49.43 s** (`test_check_doc_freshness.py`,
  `test_check_doc_citations.py`, `test_projection_census.py`, `test_concepts.py`); re-run at the final
  commit is reported in the exit report. `evidenced` (pytest output).
- Doc gates at the edit: freshness exit 0 ("no page moved — 15 doc(s) verified, 0 expired, 627 unverified,
  0 partly expired"), citations exit 0, headings exit 0, harness_docs exit 0. `evidenced` (script exit).
- `static_delta.py --base 3b048f13b`: PASS (0 introduced; 0 fatal new; 16 pre-existing). `evidenced`.
- Seam check `harness.py check --fail-on-seam --base 3b048f13b`: exit 0, "no seam touches detected"
  (pre-existing floor lint-imports red not reached because no seam touch; recorded honestly). `evidenced`.
- `tip_audit --require-tip` at 82dd217e2 (dirty): 90/91, sole red = lander's `evidence/suite_green.json`
  stale (read at 579b2bc865c2); 0 of 4 walls STALE. `evidenced`.
- `rederive.py`: every pin matches; pin steps green at eaae4d8b2 (census 204 total / 151 records, 104 in
  universe). Wall reads: parameter-proofs green in 214.5 s at 82dd217e2 and green in 450.6 s at
  b8cd83b04 (17 numbers, 17 proved, 0 red, 0 with no proof); sabotage red at b8cd83b04 in 605.2 s
  (67/68 guards bit, 1 BASELINE RED) and red again at eaae4d8b2 in 480.4 s (65/68, 2 BASELINE RED,
  1 WRONG REASON). The pre-existing red gate is
  `backend/tests/test_architecture.py::test_contract_source_modules_exist[Product code never imports telemetry]`:
  it names `app.composition` and `app.rankers`, deleted by the cutover commit 18c1489d0 (16 Dec) before
  the floor 3b048f13b; running the gate directly at this tree reproduces it, and `git ls-tree 3b048f13b
  backend/app/` has neither directory. The extra BASELINE/WRONG REASON counts in the second reading are
  not explained by this diff (no file this lane touched runs in that gate); recorded as measured.
  `evidenced` (script output, direct gate run).
- `scripts/tip_stamps.py --signal` at eaae4d8b2: all 4 walls current; the red reading is the floor gate,
  not a moved input. `evidenced`.
- Savings/losses: skipped the obsolete profiles.py and data-model.md edits (2 files, 6 trial-merge conflicts
  avoided per pass2 review); saved the old lane's 233 s verify-changed re-derivation by scoping to docs.
  `unevidenced` (no receipt for the avoided work). One wrong `--changed` spelling cost ~2 s and one
  verify-changed round trip from an uncommitted stamp ~2 s. `evidenced` (log rows).

## 10. Tools I did not use, and why

- `make find` — not_used (first move was named proof paths in the brief; git grep found them in 1 call).
- `make explain` — not_run (no red gate to explain; seam and sizes were read from their scripts).
- `make cost` — not_run (no pytest run large enough to price: 4 doc test files, 66 tests, 49 s; rederive's
  wall read was the only long command and it is a make target with its own guard).
- `make verdict` — not_run (lane standard: `make verdict` is the merge question; I used static_delta,
  seam, rederive and tip-audit at the lane's base).
- `make lanes` — not_run (single writer in `/tmp/wt-adr1`; no shared file edited except the tracked log
  and STATE which I own in this branch).
