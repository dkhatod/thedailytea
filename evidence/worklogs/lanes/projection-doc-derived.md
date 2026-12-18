# projection-doc-derived — work log

**Wall clock:** 2026-12-16T16:30:01-05:00 → (open)   **Commands:** 1   **Guarded seconds:** unknown
**Tip at start:** e796b3470   **Tip at end:** e796b3470   **Files touched:** 0

## LOG

```jsonl
{"t": "2026-12-16T16:30:01-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-16T16:30:20-05:00", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_projection_census.py -q  # RED proof 1 at base: +1 comment line in scripts/verify_commit.py, census.py re-derived", "exit": 1}
{"t": "2026-12-16T16:30:20-05:00", "stamp": "observed", "cmd": "uv run python scripts/impact.py --base HEAD  # RED proof 2 at base: census.json touched", "exit": 0}
{"t": "2026-12-16T16:30:20-05:00", "stamp": "observed", "cmd": "uv run python scripts/verify_changed.py --base HEAD --plan  # GREEN: a census-only change selects test_projection_census.py by data", "exit": 0}
```

## 1. Where I started, and why there

## 2. The recon that paid, and the recon that did not

## 3. Decisions, and what decided them

## 4. Dead ends, with their price

## 5. What I could not find

## 6. Where I waited

## 7. What I would delete, and what I would keep

## 8. What I would tell the next lane, in three lines

Lane `lane/projection-doc-derived`, worktree `/tmp/wt-pdd`, branch off `origin/land/final5` =
`9b6d5adb5`. Brief: `harness-local/agent-workflow/briefs/projection-doc-derived.md`. The class:
`reviews/surface-ratchet.json` blocker (census re-derived, §6 doc rows + sum stale →
`test_projection_census.py` 1 failed at the branch tip, green at base) and
`reviews/p7-night-dispatch.json` blocker 1 (same, 3 failed at `1a93ba17d`), plus FOLLOWUPS rows
43/46/47.

## 1. Where I started, and why there

At the caller: `scripts/tests/test_projection_census.py` (700 lines) was the guard; read it whole
to see what it pins before choosing an owner. Then `scripts/rederive.py` (214 lines, at its
recorded size budget 214/214), `evidence/projection/census.py` (929/929 — also at its budget),
`scripts/impact.py` (549 lines, no recorded budget, 700 ceiling), `scripts/verify_changed.py`, and
`harness/harness.toml [visibility]`. `grep -rln projection-layer-design` showed the doc is cited
only in prose (Makefile comment, `scripts/view.py`, `test_view.py`, `census.py` exclusion list).

## 2. The recon that paid, and the recon that did not

- **Paid:** reading the budget table first. `rederive.py` 214/214 and `census.py` 929/929 meant
  "make rederive write the doc tables" could only be done by growing an at-budget file (blocked:
  "never raise a ceiling") or registering a new script (EXPECTED 169 + reachable row + selftest or
  explain registration + a hand `why`/`expires`). That decided the shape before any code: strip the
  numbers, do not generate them.
- **Paid:** the empirical red at base with a one-line comment in `scripts/verify_commit.py` →
  `census.py` → 2 failed. It also showed *what* moves: one comment line moves both `line_split`
  and the consumer counts.
- **Paid:** `git grep -l "UNPROVED_IN_FILE"` after the sabotage wall went red: the two guard files
  have per-file debt pins that are never widened, so adding 3 tests to `test_impact_base.py` and 1
  to `test_verify_changed.py` required 4 mutation rows in `scripts/sabotage_catalogue_gates.py`.
- **Did not pay:** trying to work out "2 UNCOVERED" from `sabotage_discovery.unproved` by hand;
  my first two approximations said 6 and 115. The exact call is `_catalogue()` → `catalogue_patterns`
  → `guard_ids` → `unproved(ids, covered, UNPROVED_IN_FILE)`; the pins are the missing term.
- **Did not pay:** guessing why tip-audit docs went 3 → 2 on the first re-derive. `STATE.md` at the
  base tip mentions `tip-audit`, ends in `.md` and is not under `docs/` or `evidence/`, so
  `consumers()` counts it as a **doc**. My rewritten `STATE.md` did not, hence 3 → 2. (A lane's
  scratch state file moves a published census number — the best single argument for the fix.)

## 3. Decisions, and what decided them

1. **Owner = `evidence/projection/census.json`; the doc quotes none of it.** The brief allowed a
   generator, a template, or a strip. A generator in `rederive.py`/`census.py` is blocked by the
   size budget, and it only kills the class on the path that runs the generator (a lane running
   `census.py` directly, as the p7 lane did, still leaves a stale doc). Stripping makes
   `test_projection_census.py` *structurally* unable to red from a stale page: it no longer
   compares the page with any census figure, and asserts the old hand-copy shapes are absent, so a
   number copied back in is a red whose fix is a pointer.
   **Trade:** the design page loses its inline tables (the 87-row §3 enumeration, the §6 consumer
   and line-split tables, the wall matrix, the byte-baseline table). They are all in
   `census.json` next to the doc and `census.py` prints them; the design argument (criterion,
   falsifier, what the layer buys per module, the trap) stays in prose.
2. **The falsifier moved from prose arithmetic to a test on the data**:
   `test_the_falsifier_is_decided_against_the_original_shape` asserts `views/orphans < 0.5`. A tree
   that crosses half reds there, not in a sentence.
3. **The data edge lives in `harness/harness.toml` `[[visibility.data_edges]]`**, not as a constant
   in `impact.py` or the vendored `selector_closure.py`: the repo's rule is choices are data, and
   `[visibility]` is already where this checkout declares what the selector reads. `scripts/impact.py`
   reads the rows; `test_impact_base.py` pins this checkout's own row and that its test file exists.
4. **The data rung pushes the `selected` route, not a fallback.** A census-only branch used to read
   "no python changed — the static stage is the whole answer" and exit 0 (`route()` read `changed`
   and `removed` only). `Selection.data` is the third field `route()`, `unattributed()` and
   `plan_lines()` read, so the guard runs instead of a silent green.
5. **Scope note, flagged not fixed:** writing `STATE.md` per HEAD.md reds `check_doc_headings.py`
   against the *land* tip (`STATE.md: heading removed with no replacement: "STATE — lane/landing-floor
   (pass 2)"`). The make gate compares against `origin/main`, so it is green there; `--base
   origin/land/final5` reds. Out of scope here; the next lane will hit it.

## 4. Dead ends, with their price

- A first draft of the doc-citation text wrote bare `census.py::CLASSES`; the sweep answered
  "ambiguous file" (five `census.py` files resolve under `harness-local/.../scratch/`). Fixed to
  `evidence/projection/census.py::…`; ~1 min.
- `scripts/sabotage_catalogue_gates.py` row `replace=` string was 105 chars → `static_delta` said
  "ruff: 1 introduced", and the report page recorded it as `1 introduced` until fixed. ~3 min.
- The sabotage wall reads **red** at the first re-read ("43/43 guards bit (43 BITE, 2 UNCOVERED)");
  I first suspected a pre-existing gap, then proved by construction it was my 4 new tests. Signed
  red once at the tip (105 s) before adding the 4 mutation rows, then green (122 s) — the red stamp
  is re-read at every new sha ("a red stamp is not a clearance"), so the loop only converges once
  the wall reads green.
- `rederive.py` on a clean tree after a commit that moved wall inputs spends ~160 s on the four
  walls; a red wall re-read costs ~100 s each extra commit.

## 5. What I could not find

- No way to make `make tip-audit ARGS=--require-tip` 100 % green at a lane tip: the `suite` check compares `evidence/suite_green.json`'s tree digest with `git ls-files -s` (receipt excluded), and the base's receipt (sha `5624084ece9d`) matches the base tree, so base `origin/land/final5` `9b6d5adb5` reads 66/66; a lane's edits move the digest, and only the lander's `make land-suite` (559 s) signs it at the landing tip. The brief's "66/66" is the base's own count; this lane's four new sabotage catalogue rows took it 66 → 70 (47 anchors + 23 other checks).
- No pre-existing reader of `[visibility]` besides `selector_closure.layout_of`; `data_edges` is a
  new table with one reader (`scripts/impact.py`) and one pin.

## 6. Where I waited

Sabotage wall (105–122 s × 3), `rederive` wall refresh (~160 s), `verify-changed` (84 s), the
`test_view.py` baseline test (98 s on a dirty tree, skipped by design).

## 7. What I would delete, and what I would keep

- **Delete:** the per-file debt pins in `sabotage_discovery.UNPROVED_IN_FILE` as a growth brake if
  lanes keep paying it with 4 catalogue rows; the pins are right, but the failure text ("2
  UNCOVERED") does not name the new test — it names `guard` only in the coverage row, and
  `_summary` prints just the count.
- **Keep:** the 18-shape doc lint (`HAND_COPIES`) in `test_projection_census.py`; it is what stops
  the numbers walking back into the page.
- **Named, not fixed:** the 70th tip-audit check (`suite`) is red at every lane tip by construction.

## 8. What I would tell the next lane, in three lines

1. The projection doc has no numbers; if you want a fact visible, add it to `census.py` (JSON keys
   are free) and point at `census.json` — never quote it in the page.
2. A new data file a test opens by path needs a `[[visibility.data_edges]]` row in
   `harness/harness.toml`, or `verify-changed` selects nothing for it.
3. Adding tests to `test_impact_base.py` / `test_verify_changed.py` costs one sabotage mutation row
   per test in `scripts/sabotage_catalogue_gates.py`; the wall says "N UNCOVERED" without names.

## 9. Estimates

- Census-number fan-out (how many places a re-derived number lives): **evidenced** — the base's
  §3/§6 had 18 hand-copy shapes (all 18 asserted in `HAND_COPIES`), and a one-line comment in a page
  script redded 2 tests.
- Cost of the class in lanes: **evidenced** for two reviews (`surface-ratchet`, `p7`), plus the
  land-q54 worklog ("every conflict was a re-derived number or stamp").
- Time to fix: ~2 h of lane wall clock, 3 slow gates (~7 min) and one 9-min `land-suite` skipped:
  **evidenced**.

## 10. Tools I did not use, and why

- `make find` — `not_used`: the brief and the reviews named the files; `grep -rln` was enough.
- `make explain` — `not_used`: not a gate contract change; `docs/harness/HOWTO-tooling.md` and the
  script docstrings answered.
- `make cost` — `not_used`: the wall costs were printed by `tip_stamps.refresh` and `rederive`
  before spending, which is the same number.
- `make verdict` — `not_run`: it reads the suite's recorded run, which is the lander's receipt;
  `verify-changed` and `tip-audit` were the lane's gates.
- `make lanes` — `not_used`: nobody else was editing `scripts/impact.py` or the projection pages in
  this worktree.
