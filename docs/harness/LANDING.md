# LANDING.md — what a creator hands its lander, and why a lander is someone else

**TL;DR:** the creator never lands — it writes a landing pack (PATCH, COMMITS, NUMBERS, PROOF, TRAPS,
LEFTOVER); a fresh lander lands from the pack, re-measures its numbers at the landed tree, commits by
pathspec after printing `git diff --cached --name-only`, and reports what the creator got wrong. Precheck,
suite receipt, tip-audit, push; `harness/merge_audit.json` records every deliberately dropped hunk.

**Decision (14 Dec):** the agent that built a thing does **not** land it. It produces a **landing pack**;
a fresh lander lands from the pack. Reasons, both measured tonight:

- **Independence is the product.** The engine-A/B lander found that the "83 px hole / 46 % air" reproduced in
  **none of 1 148 stored plans** — the creating lane had reported it, and only a re-measurer could refute it.
  The pr-stack lander found the draft's replay bug because its proof, not the report, was the input.
- **A creator's context is real, but it is not portable.** It knows the traps; a conversation about them costs
  the same as an artefact that carries them. So the context is *written down*, not inherited.

**When the creator lands instead:** when the landing needs a design judgement only it can make (an ambiguous
falsifier direction, a number it alone measured), it lands that *one* commit — and says why in the message.

## The pack, exactly

```
PATCH     /tmp/<lane>.patch — format-patch <parent>..<tip>, and name the PARENT sha.
          `git diff --stat <parent> HEAD -- <paths>` is the first command the lander runs: it
          shows which paths have moved since, so the set is applied knowingly, not hopefully.
COMMITS   <sha> <subject> per commit, IN ORDER — and whether the order matters (land first,
          re-render second; never the reverse). A lander that has to discover the commit count
          discovers it in the tree that owns the artefact, which is where the cost is.
NUMBERS   the figures the message must carry, each with its command and sha, and marked
          **live** (expected to move under the lander's tree) or **pinned** (a captured
          artefact with a date). Every number in the pack is a CLAIM TO RE-DERIVE.
PROOF     the commands a lander runs, in priority order, with expected output. A proof item
          that cannot pass on the landed tree is not a bad proof — it is the pack's most
          valuable line, and the lander should say so rather than delete it.
TRAPS     MANDATORY. What cost more than one command; what looks like a red and is not; what
          the re-cutter must re-run; and — the one that saved a gate here — *run the change's
          own drift guard in the tree that LACKS its live source*.
LEFTOVER  what you did NOT do, and the one-line brief that would do it. POINT AT IT in the
          lane's handoff; do not restate it (a restatement is a second owner that will
          disagree within the month).
```

A pack missing `NUMBERS` or `TRAPS` is not a pack; the lander should ask for it rather than guess.

## The merged-tree precheck, before the suite

`make land-suite` costs the whole Python suite (measured below) and answers the whole tree. Rot #4 (`harness-local/agent-workflow/SELF-IMPROVE.md`):
after merging N lanes the lander met six cheap, local failures *only there* — an E501, a doc page past its
window, a stale derived row, the owning tests of a file whose conflict was hand-resolved — and each cost a
whole suite. So after the merge and the re-derivation, **before** the suite:

```
make land-check BASE=<pre-merge sha> ARGS=--precheck      # same verb, a fourth mode
uv run python scripts/land_precheck.py --base <pre-merge sha>
```

Seven stages, in this order, **stopping at the first red**, one line each with its exit and its seconds:
`merge-audit` (`scripts/merge_audit.py --base`: every hunk each merged lane introduced is in the
merged tree or has a recorded why — rot #13, ADR-0198) · `static` (ruff check · ruff format · pyrefly
on the touched `.py` files, from `scripts/static_changed.py`) ·
`doc-freshness` (`scripts/check_doc_freshness.py`) · `static-delta` (`scripts/static_delta.py --base`) ·
`sizes` (`scripts/check_sizes.py --changed`) · `owning-tests` (`scripts/impact.select` +
`verify_changed.route` — the selector `verify-changed` itself uses; the child pytest gets
`LAND_PRECHECK_DEPTH=1` so `test_land_precheck.py` skips its scratch trees when the diff selects
it) · `derived-pins` (`land_check.pins(pins_only=True)`: census, `EXPECTED`, reachable; the report
page and the wall stamps are still the lander's next step). Measured on the land-75 merged diff (100
touched `.py` files, 18 Dec): static 0.5 + doc-freshness 1.3 + static-delta 9.0 + sizes 0.3 +
owning-tests `skipped` at the 25-file cap + derived-pins 17.0 = **28.1 s to the seventh stage**; a
1-file landing with its pins re-derived is **green on seven stages in 41.5 s** (owning-tests 11.3–13.9 s,
review-measured); on a 23-file selection owning-tests was killed at the 240 s budget and reported
`skipped` in 244.5 s (this lane's own 14-file diff, 18 Dec). A 1-line E501 is named in 0.1 s, a
failing owning test in 23 s.
**A stage-budget kill (exit 124) is not a defect:** `owning-tests` stops at its 240 s budget and
prints `skipped — owning tests exceeded the 240 s precheck budget on N test file(s); make land-suite
owns them`; the run exits **0** with `1 skipped` — a slow selection is the suite's job, never a red
tree. **Pytest's exit 5 (`collected no tests`) is a skip as well:** when every test in the selection
skips itself (e.g. `test_land_precheck.py` under `LAND_PRECHECK_DEPTH=1`), `owning-tests` prints
`skipped — pytest collected no tests in the N selected file(s) — a selected test that skips itself
inside the precheck does not red it; make land-suite owns them` and the run exits **0** with
`1 skipped` — an empty selection is never a red tree.

## A merge resolution is audited, not trusted (ADR-0198)

**The lander's sentence:** after the merge and before the suite, write one `harness/merge_audit.json`
row — `{branch, path, hunk?, why, date}`, with the branch and path `merge-audit` printed — for every
conflict you resolved on purpose, and restore the hunk for every one you did not; the stage names the
dropped `branch path hunk` and the lost line in about 3 s (measured 2.89 s land-77 / 3.44 s
land-76) rather than after the suite. A row with no `why` refuses the audit (exit 2), and a row that
matches nothing is reported by name (`branch path`), not a red. Measured on land-77
(`3b048f13b..8b4a44baa`, 20 lanes, 385 hunks): **44 findings in 2.89 s**; on land-76
(`08386e4eb..3b048f13b`, 19 lanes, 1879 hunks): **441 findings in 3.44 s** — naming the 30 s holder
that merge `e4fb8afe4` reverted to 6 s. **What it cannot see:** derived and pin files (a reconciliation
is not a loss), a hunk present but semantically undone, a squash landing whose lane is not named with
`--lane`, and whether a `why` is a good reason.

**It is a precheck, never a gate.** `make land-check`'s nine steps, its 1200 s owner-tests cap and `make land-suite`'s
receipt are unchanged; this weakens nothing and replaces no receipt. **What it cannot see:** the walls and the
report page (commit-pinned, 150–280 s — the lander's refresh step), the whole suite when the selector falls
back, attributes more than 25 test files, or exceeds the 240 s owning-tests stage budget (it prints
`skipped` and names the count or the budget), sabotage, and the frontend suites. **Order matters:** commit the resolution, *then* re-derive, because a pin derived from an
uncommitted edit records the day before the commit and drifts the moment it lands.

## What a PR run's land-check compares against

**A PR run's `make land-check` compares against the last landed floor, not `main`**, while the seam
gate keeps the PR base. The base comes from one owner, `scripts/land_floor.py`: the newest
`chore(receipt): land-suite green at this tree` commit that is a strict ancestor of the
checked-out PR head, and the PR base only when there is no such commit (a shallow clone, a branch
with one receipt, or a failed `git log`). The walk is `git log --topo-order` from `head^@` — every
strict ancestor, all parents of a merge head included — so a receipt merged in from a side branch
is a candidate too, and a head that is itself a receipt compares with the receipt below it. Owner
ruling 18 Dec, measured at `746ebe584`: `verify-changed --base db5085eb` (`main`, 4 086 commits
back) is red on `8 389 unmarked comment(s) added since db5085eb` — comments that predate the
why-marker rule — and `--base 8b4a44baa` (the land-77 receipt) is green. A push run keeps its
`before` sha; the seam gate and the selector shadow row keep
`github.event.pull_request.base.sha`, because they ask what *this* diff changed and not what landed
since the last floor. **What it cannot see:** a floor that is not a land-suite receipt
(`chore(receipt): walls green at this tree` is not one); a PR whose history has no receipt at all,
or whose `git log` fails (a bad ref, not a repository), reads as no receipt and falls back to the
PR base and prints why.

## The whole-suite receipt, and what it costs

**Decision (18 Dec, rot #12):** `make land-suite` runs the whole Python suite — `scripts/tests`,
`backend/tests`, `harness/tests` (`land_suite_config.SUITE_PATHS`) — and writes
`evidence/suite_green.json` with `scope` naming those three directories. Before this the receipt was
named `suite_green` and printed `green — 2431 passed`, while the run was `scripts/tests` alone; a
fresh clone at the floor then had **18 red `backend/tests`/`harness/tests` fast tests and 18 red slow
tests** that the landing floor never saw (measured at `8b4a44baa` with `-m "not slow"`: 5756 passed,
18 failed, 245 skipped; `-m slow` with `TEST_DATABASE_URL`: 793 passed, 18 failed, 1 error, 45
skipped). `tip-audit`'s `suite_green` check now refuses a receipt whose `scope` is not the whole
suite, so an old `scripts/tests`-only receipt cannot certify a landing. On a floor still carrying
those 18 fast + 18 slow reds (owner: the `fresh-clone-reds` lane), `make land-suite` is red and
writes no receipt.

**What a lander needs locally:** `TEST_DATABASE_URL` pointing at a disposable, migrated test database
(`scripts/setup.py` or the `.env.example` setup) and `frontend/node_modules` (`npm ci` in `frontend/`,
for `harness/tests`' real-vitest cases). Without the database the DB tests skip naming
`TEST_DATABASE_URL` and the existing skip-guard rule refuses **exit 2 NOT MEASURED** rather than
certifying a partial run; without `node_modules` the vitest cases fail. This is the price of the
receipt meaning the suite, and it is why the local run is longer.

**Measured at floor `8b4a44baa`, fresh clone, 4 xdist workers under a loaded machine:** `scripts/tests`
2411 passed, 6 skipped, **718 s** (CI land-suite job measured **702 s** on a 4-vCPU runner);
`backend/tests harness/tests -m "not slow"` with `TEST_DATABASE_URL` 5775 passed, 18 failed, 226
skipped, 4 xfailed, **239 s** (no DB: 256 s, 245 skipped, the same 18 failed); `-m slow` with
`TEST_DATABASE_URL` 793 passed, 18 failed, 1 error, 45 skipped, **117 s**. Whole suite ≈ **18 min** of
pytest on 4 workers. The CI `land-suite` job provisions Postgres 17 + creates/migrates
`dailytea_test`, installs `frontend/node_modules` and ripgrep, and its budget is **35 minutes**
(owner-approved 25 → 35 on 18 Dec 2026, rot #15): setup adds ~1–2 min, so the projected 19–23 min
leaves ~12–16 min of headroom instead of the 4–5 min at 25. Do not raise it silently: the lane that
measures a new cost records the numbers here and in the workflow comment.

**Rejected:** keeping `scripts/tests` as the receipt and adding a second backend/harness receipt the
lander runs earns the same time and prerequisites while adding a two-receipt contract, a second
fail state and a second CI step; qualifying the name alone would make the text honest but still
leave the hidden reds. The whole-suite receipt is one scope, one command, one gate.

**What it cannot see:** frontend Vitest unit tests and Playwright (`make tests-fe` / the browser
suites stay in their own jobs), and `-m slow` is included so it cannot hide that either. The
nightly `known_reds` ratchet stays `scripts/tests` only on purpose (its frozen list is a
scripts/tests list; `suite_argv(..., tests="scripts/tests")`).

## The corpus-quality stage (private corpus, not CI)

**Decision (19 Dec, `corpus-quality-gate-1`):** `make land-suite` covers the whole Python suite,
but the private corpus (`harness-local/corpus/real`, untracked) exists only in the owner's tree — not
in CI, nightly or a fresh clone. Corpus-backed curation tests (page hashes, desk flow, stories live
day, variety, exhibit, …) therefore skip in every automated gate: the fresh-clone receipt (9065
passed, 279 skipped at `746ebe584`) carried corpus-guarded skips, while a repo-context tree with the
corpus measured **35 assertion reds** at `746ebe584` (6 stale-baseline A / 20 real-quality B / 9 test-drift
C; audit `records/studies/curation-quality-audit-2026-12-19.md`). `land-suite` now counts those
skips from the observed `test_results` rows as `corpus_skipped`.

- **`land-suite` receipt and `suite_green`:** `evidence/suite_green.json` now carries integer
  `corpus_skipped` beside `skipped`/`xfail`, counted from the observed `test_results` rows
  (`outcome='skipped'`, not `xfail`, reason naming the corpus via `skip_guard.is_corpus_guard`).
  When it is >0 the run prints `land-suite: N corpus-guarded test(s) skipped (private corpus absent)
  — curation table not measured here`; `tip-audit`'s `suite_green` refuses a receipt with no
  integer `corpus_skipped` and accepts a fresh-clone receipt reporting corpus skips in either tree
  context (the tree digest is the tie, not the current corpus directory). The truth run itself
  (`run_suite` / `make land-suite`) refuses **exit 2 NOT MEASURED** when it reports corpus-guarded
  skips while `harness-local/corpus/real` exists in this tree.
- **`make land-corpus` / `land_check.py --corpus`:** refuses **exit 2 NOT MEASURED** when
  `harness-local/corpus/real` is absent; where it exists, runs the 20 named files in
  `land_suite_config.CORPUS_QUALITY_FILES` (page hashes, desk flow, stories, variety, exhibit,
  page compositions, rhythm, video credit, real pictures, spine rules, reading front, pairing,
  rest sheet, back-page geometry, drawing second consumer, picture shape, short-entry landings,
  rundown source line, watching-aired), reds on any red test, and writes
  `evidence/corpus_quality.json` only when green. The receipt names `sha`, the tree `digest`
  (same `git ls-files -s` content digest as the suite receipt, both receipts excluded) and
  `hermeticity` (`declared`/`present`/`missing`/`values` for `harness-local/corpus/real`);
  `suite_green` reads it when present and reds a stale or fieldless receipt naming
  `make land-corpus`. Budget: 1800 s (two files exceed 300 s under load:
  `test_curated_video_credit` 220.7 s, `test_curated_rhythm_corpus_order` 334.1 s untimed).
- **`land-check`'s `corpus-quality` step:** in CI (corpus absent) it is **exit 0 with a loud
  `NOT MEASURED — private corpus is not in this tree; the lander runs make land-corpus on the
  repo-context tree`** line, never silent green; in a corpus-present tree it runs the 20 files and
  reds with them. The lander runs `make land-corpus` on the repo-context tree before push; CI
  cannot provide the private corpus.
- **Honest current state:** the corpus stage lands red-capable; at `746ebe584` it reds the
  corpus tree with those 35 assertion reds (classes A/B/C above). No test is skipped or weakened to pass.

## What the lander owes back

- Re-measure **the pack's numbers** on the landed tree or in a detached worktree at the commit; a number it did
  not re-run cannot enter the message.
- Run `make land-corpus` in the repo-context tree where the private corpus exists (CI has no corpus)
  and report its receipt line; `land-suite` says `corpus_skipped` when it skipped corpus tests.
- Mint `evidence/suite_green.json` with `make land-suite` on the landed clean tree; never hand-edit
  a receipt field. `suite_green` refuses the floor receipt until this run mints it.
- Print `git diff --cached --name-only` before committing, and commit by pathspec.
- Report **what the creator got wrong**, in one line each — a landing that finds nothing has either a perfect
  creator or a lazy lander, and the second is commoner.
