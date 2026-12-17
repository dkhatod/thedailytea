# land-q53 — `lane/prune-2` landed on a moved `land/final5`, and the wall it never ran was red

Lane `land-q53`, worktree `/tmp/wt-lq53` (own), branch `lane/land-q53`, landed `lane/prune-2` @
`eb713b3e9`. **Base:** `origin/land/final5` = `7d95332c6` (the brief named `b2830ef7c`; moved by
land queues 51 and 52). Rebase → merge `--no-ff`, push `HEAD:refs/heads/land/final5`.

## What the rebase actually cost

Four lane commits replayed on `7d95332c6`; three conflicts, each a **derived number, not a prose
choice**:

| conflict | base said | lane said | resolution |
|---|---|---|---|
| `STATE.md` | land-q52's state | prune-2's state | keep prune-2's lane state in its commit, land-q53 writes its own at the tip |
| `evidence/projection/census.json` | `orphan_lines 38492` | `38437` | took the lane's intent, then `census.py` re-derived **38498** at the rebased tree |
| `scripts/tip_stamps.json` | `parameter-proofs` (post `knob-rename`) read at `593194314` | `knob-proofs` at `52edbc37a` | took the base's renamed stamps; the lane's stamps commit went **empty** and was dropped, replaced by re-reading the walls at the rebased tree |
| `docs/projection-layer-design.md` §6 | `tip-audit 52 · 24 · 3 · 10 · 15`, sum 260, `parameter_inputs`/`parameter_proofs` | `49 · 24 · 3 · 10 · 12`, sum 256, old `knob_*` names | took the base's renamed rows, re-derived the census rows at the rebased tree |

**Prune-2's own worklog is a tip-audit record**, so the census row moves when it lands: with
prune-2's worklog in and this one not yet, the rebased tree read `tip-audit 53 · 24 · 3 · 10 · 16`,
sum `83 + 82 + 53 + 43 = 261`; committing this landing worklog moved it once more to
`54 · 24 · 3 · 10 · 17`, sum `83 + 82 + 54 + 43 = 262`.

## The red the lane could not see: `doc-citation-symbol` BASELINE RED

`make sabotage` at the rebased tip: **42/43 guards bit, 1 BASELINE RED, exit 2**.
`doc-citation-symbol`'s gate (`uv run python scripts/check_doc_citations.py`) was red **before any
mutation** — four citations in prune-2's new paragraph of `docs/test-taxonomy.md`:

- `backend/tests/test_picture_facts_10.py::test_a_photograph_like_ground_states_no_box` — the lane
  **deleted** that test in the same commit, so the citation names a symbol that is not there;
- `matte.py::cmp@204#0`, `picture_quality.py::negate@213#0`, `layouts.py::cmp@174#0` — mutation
  keys, written in the sweep's `path.py::symbol` citation grammar, where `cmp` and `negate` are
  mutators and not symbols (`layouts.py` is also ambiguous: three files carry that name).

**Why the lane's own report said 60/60 green:** the `sabotage` wall's declared inputs
(`scripts/tip_audit.py::WALLS`) are `scripts/sabotage*.py` + `harness/selftest.toml` only. The docs
its gates read are **not** inputs, so a doc edit cannot move the wall's input digest: the stamp
stayed `green read` at `593194314`, `tip-audit` printed `0 of 4 STALE`, and `walls-refresh` had
nothing to re-read. Only running `make sabotage` sees it. **Reported as a finding, not redesigned
here** (owner decision: either hash each gate's subject, or say the wall certifies its machinery
only).

**Fix (separate commit, `docs/test-taxonomy.md`):** the deleted test is now named in prose inside
`` `test_a_photograph_like_ground_states_no_box` `` + the surviving file path, matching the page's
own paragraph for the first deletion; the three mutants are written as mutants (`cmp` in `matte.py`
at line 204, `negate` in `picture_quality.py` at line 213, `cmp` in `layouts.py` at lines 174/198).
`check_doc_citations.py` → `every pointer names code that is there`, exit 0. No allowlist entry was
added to `HISTORICAL`; no assertion weakened.

## Queue regenerated at the merged tree, shared lake read-only

Registry order matters: `value_signals.collect` first (a fresh worktree has no `.cache/` →
**9 222 nodeids** in 160.4 s), then

`uv run python scripts/test_taxonomy.py --queue --lake <main checkout>/.cache/tdt-visibility/visibility.duckdb --memory …/memory.jsonl`

**414 rows = 146 redundant + 268 unproven · weak_evidence 200 · cuts 414/214/83/19 · cost present
(143 612 lake rows, 4 411 tests) · 233 of 414 priced.** The shared lake is opened read-only.

**Independent check of the deletion's effect on the survivors** — diffed the base tree's 416-row
queue (`7d95332c6`) against this 414-row one row by row: the **two deleted nodeids are the only
removals, zero additions, 119 surviving rows differ in `seconds` only** (the lake grew); no
`klass`/`points`/`reason` moved. So the two deleted tests left no ghost cost on the kept rows (they
were body-identical duplicates; the keeper kills the same mutants). The `controls` list gained
`test_curated_critic_membership.py::test_a_more_row_stated_as_a_cut_continuation_is_not_a_second_print`
and lost `test_config.py::test_corpus_parameters_are_known_env_vars` — a base-tree (`followups-3`)
move, not the prune.

**Residual, unguarded (reported, not fixed here):** `harness/report/sources/kill-map/backend/app/
{core/picture_quality,services/layouts}.json` still list the two deleted nodeids as killers. No
check refuses a ghost nodeid in a map; the survivors' verdicts are unchanged because the deleted
tests were exact duplicates.

## Walls at the rebased tip

`rederive.py` is commit-pinned: it re-read what the tree had moved and kept what it had not —
`parameter-proofs` 17/17 proved (50.5 s), `scenarios` 49 cases (4.5 s), green; `parity` and
`sabotage` kept at their own shas. **No red reading was signed.** The `sabotage` re-run after the
doc fix is **43/43 guards bit, exit 0**. `make tip-audit ARGS=--require-tip` at this tree: **65/65
checks · 0 red · 0 of 4 STALE · exit 0**.

## Checks run

- `pytest scripts/tests/test_taxonomy*.py scripts/tests/test_test_value*.py scripts/tests/test_projection_census.py scripts/tests/test_static_argv_parity.py -q` — **89 passed**
- parity trio (`test_static_argv_parity.py`, `harness/tests/test_selftest.py`, `harness/tests/test_primitive_duplication.py`) — **76 passed**
- owning backend tests (5 files: `test_layout_look_width`, `test_layout_service`, `test_picture_facts_9`, `test_picture_facts_10`, `test_picture_kind`) — **125 passed**
- `scripts/test_taxonomy.py --check` / `make test-taxonomy ARGS=--check` — green (the count holds)
- `scripts/check_sizes.py --changed 7d95332c6` — 5 changed files, **0 over budget, 0 over ceiling**
- `uv run ruff check .` **0** · `ruff format --check .` **2 368 files already formatted** · `uv run pyrefly check` **0 errors**
- `scripts/reachable.py --check` — live 295 · manual 9 · one-shot 1 · orphan 2, as pinned
- `scripts/report.py --check` — matches this tree · `scripts/rederive.py` — every pin matches this tree
- `make brief-check BRIEF=harness-local/agent-workflow/briefs/land-queue-53.md` — exit 0
- `uv run python scripts/check_doc_citations.py` — exit 0 after the doc fix
- `make verify-docs BASE=7d95332c6` — seams: none; **`harness.py scrub` still reds on 4
  pre-existing home paths in files this merge does not touch** (`arm-b1.md`, `scripts-roles.md`,
  `test-value-queue.md`, `test_arm_trace.py`); the one finding that was ours (prune-2's worklog
  quoting the lake's absolute path) is scrubbed in its own commit
- `make sabotage` — see above
- `make tip-audit ARGS=--require-tip` — **65/65 · 0 red · 0 of 4 STALE · exit 0**

Skipped: `verify-fast`/`verify-full` (never started in a lane, per the standard); the live
`--deletion-queue` figure `501` in `docs/test-taxonomy.md` was not re-measured (it is the lane's
live count, not derived from the committed queue); the 4 pre-existing scrub findings are not this
merge's to fix.

## The one paragraph of ambition

The goal beyond landing was **a merge whose every derived number is true at the merged tree, not at
its parent** — which is why every conflict above was resolved by re-running the owner
(`census.py`, `collect` + `test_taxonomy --queue`, the walls) instead of picking a side of a diff,
and why the wall was re-run rather than inherited from its stamp. The outside judge was the repo's
own instruments: the census test, the queue ratchet, `tip-audit --require-tip` at the merged sha, a
row-by-row diff of the committed queue as a consumer reads it, and `make sabotage` as the one gate
whose subject is the whole tree. Borrowed from other fields: metrology's rule that a certificate is
only true at the object it measured (a wall is signed, never inherited — and a certificate whose
declared inputs miss its subject certifies nothing), and accounting's control total (diff the
416-row ledger against the 414-row one to prove two deleted lines did not silently re-price the
rest).

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed

## LOG

No block was written while the lane ran; the log above is prose. The opening row is stamped
derived from the commit that first added this log, which is a real anchor and not a
remembered clock; the command row is stamped `none` because the log records no clock for it.

```jsonl
{"t": "2026-12-16T12:57:10-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "make sabotage", "exit": 2, "why": "42/43 guards bit, 1 BASELINE RED: doc-citation-symbol hidden until re-run"}
```
