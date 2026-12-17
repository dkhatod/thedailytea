# repo-context-layers-pass3 — work log

**Wall clock:** 2026-12-17T05:20:26-05:00 → 2026-12-17T05:27:00-05:00 (7 min after lane-start; work began ~05:05)   **Commands:** 15 (LOG rows)   **Guarded seconds:** 103.1 s (verify-changed) + 136.1 s + 133.4 s (sabotage wall, re-read twice as the census moved) + seam gate (3 checks)
(verify-changed) + 136.1 s sabotage wall (re-read by rederive) + seam gate
**Tip at start:** `9b69d8f89` (lane started ~05:00; `make lane-start` ran at 05:20 after recon and
the first two commits — the opening row's clock is the reading, the work before it is in §1)
**Tip at end:** derived tip at 2026-12-17 (see report)   **Files touched:** 23 (incl. the merged pass2 files)

## LOG

```jsonl
{"t": "2026-12-17T05:20:26-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/repo-context-layers-pass3 /tmp/wt-rcl3 origin/land/final5", "exit": 0, "why": "worktree at 9b69d8f89; branch off land/final5"}
{"t": null, "stamp": "none", "cmd": "git merge --no-edit lane/repo-context-layers-pass2 (299dce48c)", "exit": 0, "why": "4 derived conflicts (STATE, projection §6, census, tip_stamps); rerere applied, later re-derived because the resolved census was stale for 9b69d8f89"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/adr_index.py --write; --check", "exit": 0, "why": "ADR-0196 added; 233 ADRs on disk, 233 reachable"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_agent_context_layers.py -q", "exit": 1, "why": "red-first after the test edits: new `test_path_token_filter_documents_the_classes_it_skips` failed on the missing `_path_tokens` docstring (1 failed, 4 passed)"}
{"t": null, "stamp": "none", "cmd": "mutation M5: append 'append-only' to docs/agent-context/README.md", "exit": 1, "why": "the extended deny list now bites the index: 2 failed, 3 passed; restored"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_agent_context_layers.py -q", "exit": 0, "why": "5 passed after the docstring, the 8 CONTEXT.md edits and the index rule"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_doc_citations.py; check_doc_headings.py; vocab.py; check_doc_freshness.py", "exit": 0, "why": "all four doc gates green; freshness exit 0, prints its own counts (not quoted)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_agent_context_layers.py scripts/tests/test_projection_census.py -q", "exit": 0, "why": "15 passed in 6.58 s"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 9b69d8f89", "exit": 0, "why": "seam gate passed: 3 seam checks for composition + schema"}
{"t": null, "stamp": "none", "cmd": "make check-sizes-changed BASE=9b69d8f89", "exit": 0, "why": "1 changed file, 0 over budget, 0 over ceiling"}
{"t": null, "stamp": "none", "cmd": "make verify-static-delta BASE=9b69d8f89", "exit": 0, "why": "PASS — 0 introduced, 0 pre-existing"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=9b69d8f89", "exit": 0, "why": "49 passed, 1 skipped, 0 failed, 103.1 s (static 7.8 + tests 93.7), peak 1143 MB, 3 selected test files"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census moved for 9b69d8f89 (explain 84->87, selftest 85->87, tip-audit 80->81; §6 re-quoted 87+87+81+44 = 299); sabotage wall re-read 47/47 BITE, 136.1 s at 73d68c48d"}
{"t": null, "stamp": "none", "cmd": "make log-lint", "exit": 2, "why": "pre-existing reds at base: 82 tracked logs, 33 red on the LOG rule; none of the red names this lane (checked after the work log was written)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "after the work log + STATE: census 88/87/83/44 (§6 302); sabotage wall re-read at 69fd97ebc, 47/47 BITE, 133.4 s; final rederive is a clean no-op"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 2, "why": "69/70 at 5bd382e98 and again at a2dcf79ab, tree clean, 0 of 4 wall(s) STALE; the one red is the lander's suite receipt (evidence/suite_green.json stale)"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=9b69d8f89 (final at a2dcf79ab)", "exit": 0, "why": "green: 89.8 s (static 7.7 s + tests 80.4 s), 3 selected test files, run 20261217T102543-91bdb9d097"}
```

## 1. Where I started, and why there

Read the brief (`harness-local/agent-workflow/briefs/repo-context-layers-pass3.md`; the brief's
`reviews/…json` lives under gitignored `harness-local/agent-workflow/reviews/`), the pass-2 review
spec (`repo-context-layers-pass2.json`: 4 blockers, 7 followups), the pass-1 review and study, the
standard (`docs/harness/HEAD.md`), `AGENTS.md` ("A defect seen twice signals a missing foundation.
Record an ADR before a third fix"), the eight `CONTEXT.md` files, the index, the template, the gate
test, `docs/adr/README.md` rules, `docs/decisions.md`, `docs/adr/TEMPLATE.md` and the pass-2 work
log. Started the lane with a merge of `lane/repo-context-layers-pass2` @ `299dce48c` onto
`origin/land/final5` @ `9b69d8f89`; the four predicted derived conflicts appeared (STATE, projection
§6, census, `scripts/tip_stamps.json`), resolved by re-deriving at the final commit.

## 2. The recon that paid, and the recon that did not

- Paid: `python3 -c` dump of `[tool.importlinter]` contracts — `Core does not import features`
  forbids only `app.features`; `Repositories are reached through services` forbids only `app.api`
  from `app.repositories`. Both false sentences named a boundary the TOML does not enforce.
- Paid: `git grep -n 'from app.repositories' -- backend/app/core` → the three imports in
  `backend/app/core/auth/provider.py:28` and `backend/app/core/auth/service.py:41-42`; the honest
  pointer names the exception instead of claiming purity.
- Paid: `backend/app/core/models/tools.json` keys (`schema`, `note`, `matte`); `scripts/fetch_core_models.py`
  `MODELS` (three file/URL/SHA-256 tuples); `grep -n '^THRESH|^MAX_BOXES|…'` in `text_detect.py`,
  `upscale.py`, `subject_mask.py`; `git grep -l '<sha>' -- backend/tests` → empty. Every tunable/hash
  claim can point at its real owner.
- Paid: `harness/README.md` frontmatter `governs:` line names only `harness/bin/` and
  `scripts/explain.py`, `scripts/cost.py`, `scripts/defect_replay.py`; the page names more.
- Paid: `check_doc_citations._defines` accepts constants at line start, so `::THRESH` etc. are
  checkable by the gate. `evidence/projection/census.py::tool_caps` showed the consumer regexes so the
  work log's tool names are predictable inputs to the census.
- Did not pay: reading `docs/adr/README.md` in full beyond the "Adding an ADR" rules (~15 s);
  `scripts/rederive.py` beyond its docstring/order (the verb prints what moved).

## 3. Decisions, and what decided them

- **ADR first, class not sentences.** Wrote `docs/adr/0196-a-context-file-states-what-a-gate-pins-or-points-at-the-owner.md`
  (status accepted) with the rule: a `CONTEXT.md` states only what a mechanical gate pins or points
  at the owner; added the generated index row (`adr_index.py --write`) and one paragraph in
  `docs/decisions.md`. Then trimmed the 8 files to that rule instead of patching only the four
  sentences.
- **Drop the pure-core clause, name the exception.** `backend/app/core/CONTEXT.md` now names the one
  enforced contract (`Core does not import features`), says `backend/app/core/auth/` imports
  `backend/app/repositories/` directly, and points at `pyproject.toml` `[tool.importlinter]`.
- **Tunables and hashes point at owners.** `tools.json` owns the matting rows (`file`, `md5`,
  runtime budget); the picture modules' tunables are module constants (`THRESH`, `MAX_BOXES`,
  `MAX_ENLARGED_PER_RUN`, `TILE`, `MODEL_PX`); the three weights' digests are
  `scripts/fetch_core_models.py::MODELS`. Fixed the same stale "SHA in the module's test" line in
  `backend/app/core/models/README.md:17`.
- **Repositories state the TOML's one boundary.** `Repositories are reached through services` forbids
  `app.repositories` importing `app.api`; the three-verb widening from pass 2 is gone.
- **The deny list covers the index too.** `test_no_context_file_copies_a_rule_the_repository_root_owns`
  iterates `[*_context_files(), INDEX]`; mutation M5 (`append-only` in the index) is red now, was
  green before. Docstring and STATE/worklog wording say five short phrases, not sentence-for-sentence.
- **`_path_tokens` documents what it skips.** New docstring names the punctuation/glob characters
  (` <>*?=$|"'(),…`), the family name `CONTEXT.md`, and bare names without a `FILE_SUFFIXES`
  suffix; a new test pins the classes and the docstring (red first, then green). Module docstring
  now says the list is a backstop, not a paraphrase proof.
- **Small trims to conform.** Paragraph restatements in `composition/CONTEXT.md` and
  `services/CONTEXT.md` became pointers; hard-coded counts that rot were dropped (`76 modules`,
  `176 tracked files, 141 top-level entries`, `700 lines`, `4.6/4.7/4.9 MB` sizes); the harness rule
  "two or more consumers" became a `docs/harness/MAP.md` pointer; `scripts/CONTEXT.md` points at
  `scripts/check_sizes.py::SCOPES`. All eight `Last verified against:` stamps now name the lane base
  `9b69d8f89`, not pass 1's `90565a148`.
- **No hard-coded freshness counts.** Removed `488` from the pass-2 work log (LOG row, §2, §9); the
  sweep prints the count at the tip. The tracked docs already omitted it.
- **Re-derive, do not trust rerere.** The merge's resolved `census.json` still said 84/85/80/44; at
  this tree `rederive.py` printed 87/87/81/44 at the conform commit and 88/87/83/44 after this
  work log and STATE existed (explain 88, selftest 87, tip-audit 83, scorecard 44; §6 re-quoted).

## 4. Dead ends, with their price

- `git merge` reported the four derived conflicts "resolved using previous resolution" and the tree
  was clean — the resolved `census.json` was a prior tree's numbers (~0 s to accept, caught only by
  running `rederive.py`, ~2 s).
- The first `edit` call on the test file carried a stray no-op edit and failed to match, nothing
  written (~10 s). Re-issued with the three real edits.
- The second edit shaped `repositories/CONTEXT.md` for the contract; the seam gate still flags the
  file (`schema` domain) and ran its three checks green — expected, not a dead end, 3 checks.

## 5. What I could not find

- No test under `backend/tests` holds any of the three weight SHA-256 digests (by inspection:
  `git grep -l` over `backend/tests` is empty; only `scripts/fetch_core_models.py` and ppocr's line
  in `models/README.md`). The CONTEXT now says so by pointing at the owner.
- No owner ruling on the tombstone citations (96–115 lines in 55–57 files, followup 4 of the pass-2
  review): unchanged, recorded in `docs/CONTEXT.md` and the study.

## 6. Where I waited

- `make verify-changed BASE=9b69d8f89`: 103.1 s (static 7.8 s + tests 93.7 s; 49 passed, 1 skipped).
- `rederive.py` sabotage wall re-read because the census moved: twice — 136.1 s, 47/47 BITE at
  `73d68c48d`; 133.4 s, 47/47 BITE at `69fd97ebc`.
- `make lane-start`: 10 s waiting for a capacity holder (`parameter-proofs` + `observe run`).
- No other wait ≥ 30 s.

## 7. What I would delete, and what I would keep

- Deleted: the false durable facts — "core imports no repository", "every tunable is a row in
  `tools.json`", "the hash in its test", "Repositories never call services, APIs or features", the
  index-scoped deny-list blind spot, the `_path_tokens` silence, the stale `488`, the stale
  `models/README.md:17` "SHA in the module's test".
- Kept: the eight layer files, the index, the triage of layer facts that are true and durable, the
  merge of pass 2 rather than a rewrite.

## 8. What I would tell the next lane, in three lines

1. A `CONTEXT.md` claim about a boundary, tunable, hash or test is only allowed as a pointer to its
   owner (ADR-0196) — the gate reads paths, headings, targets and five phrases, nothing more.
2. When you merge a lane with derived files, `rederive.py` is the authority; rerere can leave a
   clean-looking census from another tree, and §6 must be re-quoted from it.
3. Followup 4 (tombstone citations in 55–57 files) is still open and is a docs-owner sweep, not a
   gate fix.

## 9. Honest numbers

- Gate: 184 → 207 lines, 5 tests, 1.38 s warm — **evidenced** (pytest output).
- Mutation M5: `append-only` in `docs/agent-context/README.md` → 2 failed, 3 passed (was 4 passed
  before the test change) — **evidenced**.
- `verify-changed BASE=9b69d8f89`: 49 passed, 1 skipped, 0 failed, peak 1143 MB, 3 selected test
  files at `f45111a0f` (103.1 s, run `20261217T101742-78b30b39e8`) and again at the final
  `a2dcf79ab` (89.8 s: static 7.7 s + tests 80.4 s, run `20261217T102543-91bdb9d097`) —
  **evidenced**.
- Sabotage wall re-read: 47/47 BITE, 136.1 s at `73d68c48d` and 133.4 s at `69fd97ebc` — **evidenced**
  (`scripts/tip_stamps.json`).
- Census consumers at the final tree: explain 88, selftest 87, tip-audit 83, scorecard 44
  (`88+87+83+44 = 302`) — **evidenced** (`evidence/projection/census.json`, re-derived at the final
  commit).
- `check_doc_freshness`: exit 0; the sweep prints its counts (not quoted) — **evidenced**.
- `make log-lint`: exit 2, 33 red of 82 tracked logs at this base, none this lane — **evidenced**
  (pre-existing at base; measured after writing this file).
- `tip-audit --require-tip` at `5bd382e98`, clean tree: 69/70, 0 of 4 walls STALE, the one red is
  the lander's suite receipt (`evidence/suite_green.json` read at `068007b5b` — expected for a
  lane; never run `land-suite`) — **evidenced** (command output).
- "The prose states only gate-pinned claims or pointers" — **evidenced** for the four blockers and
  the two paraphrases; a new claim a reviewer reads against the code is **unevidenced** by any gate.

## 10. Tools I did not use, and why

- `make find` — not_used: the review JSON, the eight `CONTEXT.md` files and the gate test were the
  whole index; `git grep` was narrower for the two config lookups.
- `make explain` — not_used: the review and `docs/harness/HEAD.md` already said what each verb is.
- `make cost` — not_used: `verify-changed` printed its own peak (1143 MB) under the 4000 MB cap.
- `make verdict` — not_used: docs-only diff; no code-owner adjudication asked.
- `make lanes` — not_used: the lane edited files already on its own merged lane, no product code.
- `make land-suite` / `verify-fast` / `verify-full` — not_run: the brief forbids a lane running them;
  the lander re-reads the suite receipt.
