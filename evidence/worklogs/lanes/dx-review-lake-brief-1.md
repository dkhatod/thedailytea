# dx-review-lake-brief-1 — a compact lake-at-sha brief for blind reviewers

Lane `lane/dx-review-lake-brief-1`, worktree `/private/tmp/wt-reviewlake`, base `898b9f10f`.
Brief: `/private/tmp/tdt-briefs/dx-review-lake-brief-1.md`. 20 Dec 2026.
Skills applied: reframe, be-ambitious, no-comments.

## Reframe + Ambition

**Reframe.** The brief could name three problems: (1) *evidence provenance join* — the lake has
rows at a sha but no one asks whether the recorded blobs and env actually match the reviewed tree
(no false green); (2) *review packet economics* — a reviewer needs a compact decision brief, not
three raw SQL tables; (3) *re-review cache miss* — the same lane is rerun because the lake answer
was not readable at the reviewed sha. The expert term is **content-addressed evidence reuse**:
join by blob and env fingerprint, not by trusting a sha label; the sign is stale/wrong-sha rows
being counted as proof. Rewritten brief: extend the existing review command with a read-only
lake+git brief that says TRUSTED/PARTIAL/UNKNOWN, env scope, owner-nodeid outcomes, gaps and the
exact observed backfill command; missing data must say UNKNOWN, never 0/trusted.

**Ambition.** Goal beyond: a reviewer spends minutes on the diff, not on rerunning what the lake
already proved. Types: **Depth** (raw lake rows, git blobs, env snapshots; reuse the merge gate's
join instead of a second implementation) and **Altitude** (turn 4.7 could_not_check/review and
45.8% re-review into named gaps and an exact backfill command). Skipped Speed (the metric is
cycle cost) and Range (one right shape). Outside judge: the red-first test file
`scripts/tests/test_review_brief.py` (14 tests, each falsifying a false-green path) plus a real
lane measurement at `48f43e835` / `bb9113598`; I did not grade my own output by prose.

## What changed

- `scripts/review_verdict.py` gains `--brief <sha> --base <base>`: read-only, no tests run,
  reuses `verdict_lake`/`verdict_sources` content join, `verify_tally` owner mapping and
  `runner_common` env snapshot. Whole-change proof plus env match is `TRUSTED`; partial content
  is `PARTIAL`; wrong sha/content, missing/mismatched env, dirty run without recorded blobs,
  receipt and killed runs are never trusted. Prints owner-test nodeids with outcome buckets,
  env fingerprint/scope, could-not-check gaps, and the exact observed backfill command
  (`TDTOBS_TESTS_OBSERVE=verify-changed make tests FILES="..."`). Missing lake or unresolved
  sha/base exits 2 with `UNKNOWN`; an empty lake says no trusted suite run, never zero.
- `scripts/tests/test_review_brief.py`: red-first truth tests (clean trusted, wrong sha, dirty
  no blobs, stale overlay, matching overlay disclosed, env mismatch, missing env, missing lake
  exit 2, empty lake unknown, unknown sha/base, missing owner file + exact backfill, ownerless
  module asks for a test, dirty/wrong current checkout warning, missing base run unattributed).
- `docs/harness/REVIEW.md` (review template), `docs/harness/HOWTO-tooling.md` and
  `docs/testing-visibility.md` (task row + governed script) wire how reviewers use it.
- Derived pins refreshed by `rederive.py`/`scripts_inventory.py --write`/`context_map.py --write`
  for the grown module and new test (no new top-level script; ceiling not raised).

## Usage

```sh
uv run python scripts/review_verdict.py --brief <reviewed-tip> --base <base>
```

Cite `TRUSTED` rows instead of rerunning; copy `## Could not check / gaps` into the verdict's
`could_not_check`; run the exact `## Must run fresh` backfill command from a clean worktree at
the reviewed sha. `--check` / `--followups` are unchanged.

## Measured impact proxy (real lane `48f43e835`, base `bb9113598`)

- Before, the recorded work at that sha is `verify-changed` 60-63 s wall, peak 1244-1255 MB,
  105 tests (receipts `be91970e...`, `d805112e...`, `1511f1cb...`); a reviewer rerunning it pays
  that. Three manual `$OBS sql` queries answered only rows/env/receipts: 0.60 s total, 245
  output lines / 46.2 KB, and could not prove blob content, env match, owner gaps or backfill.
- After, `review_verdict.py --brief 48f43e835 --base bb9113598`: **1.59 s wall** (including
  `uv run`), **41 lines / 6,860 bytes**, **0 tests**, **0 MB** test peak; prints 3 TRUSTED runs
  (10/10 changed paths, env match), 31 passed owner nodeids, partial/unknown runs, and the
  current-worktree warning. So the safe read path is ~39x cheaper than the recorded rerun and
  ~6.7x smaller output than the raw SQL tables while adding the trust decision.
- Red-first tests: 14 passed before the pin updates; focused together with `test_review_verdict`
  41 passed. `make verify-static-changed BASE=898b9f10f`: green (3 changed python files, 0 over
  budget/ceiling, 0 unmarked comments, docs/context-map green; docs freshness names pre-existing
  `docs/review-rubric.md` STALE only). `make log-lint`: see run below.

## Limits

- Whole-change trust only: a partial content match is shown as `PARTIAL` and is not cited as
  trusted; per-module partial evidence stays a merge-gate concern.
- Searches the reviewed sha and the newest 32 lake shas for content matches; the diff base is
  consulted only for whether any base run exists (`has_base`), not for content matches. Older
  lake history is not scanned. Receipts carry no per-test rows, killed runs are not trusted, and
  neither can prove outcomes.
- Expected env is the current checkout's snapshot (python/pillow/platform/corpus/model files/
  parameters); a reviewer on a different environment sees a mismatch and is told to run fresh,
  which is the intended refusal, not a pass.
- Owner mapping is the Python owner map (`verify_tally`); changed `.svelte`/`.ts` files are
  named as unmapped gaps rather than silently treated as covered. Frontend vitest outcomes are
  outside this brief.
- The brief is evidence, not a judgement of code quality; `could_not_check` still belongs to the
  reviewer's verdict. The generated deliverables are the test/real-lane numbers above, not a
  claim about total review seconds saved (not directly logged).

## LOG

```jsonl
{"t": "2026-12-20T08:16:31Z", "stamp": "observed", "why": "lane start"}
{"t": "~08:16Z", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_review_brief.py scripts/tests/test_review_verdict.py -q -p no:randomly", "exit": 0, "why": "41 passed after red-first tests"}
{"t": "~08:16Z", "stamp": "derived", "cmd": "make verify-static-changed BASE=898b9f10f", "exit": 0, "why": "green for 3 changed python files, docs/context-map green"}
{"t": "~08:16Z", "stamp": "derived", "cmd": "uv run python scripts/review_verdict.py --brief 48f43e835 --base bb9113598", "exit": 0, "why": "real lane brief: 41 lines, 6860 bytes, 1.59 s, 0 tests"}
```

## 10. Tools I did not use, and why

- `make explain` — `not_used`: the brief named the seams and I read the owner modules.
- `make cost` — `not_used`: I measured recorded receipt time/peak and wall time directly.
- `make verdict` — `not_used`: this change is tooling/tests/docs, no merge; the review command
  itself reuses the same content join.
- `make lanes` — `not_used`: single-lane worktree, one writer per file, no shared file edited.

## Friction

- Adding a new top-level `scripts/` file costs a `harness/scripts.toml` ceiling slot and five
  derived pins; extending the existing `scripts/review_verdict.py` command (same review seam)
  avoided burning a slot. Cost: one move and rederive; smallest fix is to prefer an existing
  command surface unless the tool needs its own invoker.
- Pre-existing: `docs/review-rubric.md` reads STALE in docs freshness at this base; it is not
  this lane's file and `make verify-static-changed` still exits 0.
