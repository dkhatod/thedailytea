# agent-docs-1 — work log

**Wall clock:** 2026-12-17T11:31:36-05:00 → ~12:05 (derived from commit times; ~34 min)   **Commands:** 12 logged   **Guarded seconds:** owning tests 8 s (64 passed) · verify-changed 18.4 s (static 8.2 + tests 8.3)
**Tip at start:** 34d5c55b4   **Tip at end:** see last commit on `lane/agent-docs-1`   **Files touched:** 14 new/extended (8 script/test files, 4 evidence JSON, STATE, worklog; log/study data outside the branch)

## 1. Where I started, and why there

`git coworktree add -b lane/agent-docs-1 /tmp/wt-ad1 origin/land/final5` at `34d5c55b4` (the
land-train merge). Read the brief whole (it was cut by the context layer and re-read via
`ctx_execute`), `docs/harness/HEAD.md`, the scout study
`records/studies/agent-docs-context-scout-2026-12-17.md` §§6–9, `AGENTS.md`, `docs/README.md`, and the
four existing doc gates (`check_doc_citations`, `check_doc_headings`, `check_doc_freshness`,
`harness_docs`, `concepts`) plus how `make verify-docs` registers them and how `scripts/impacts`
blind-inventory treats new `scripts/*.py`.

**The brief's premise was stale on two counts, both recorded rather than assumed.**
1. The scout measured `lane/capacity-acceptance @ 2ef5242db`; at our base tip the tree is much
   larger: **504 tracked `.md` / 4,837,214 B** (scout 385 / 3,668,326), `AGENTS.md` **8,046 B**
   (7,383), `docs/README.md` **10,041 B** (8,955), `docs/adr/` **234 files** (232 before; 232 ADR
   records = 234 minus README/TEMPLATE), no `CONTEXT.md` on the tip.
2. The two red doc gates the scout named are **green at this base** — `scripts/harness_docs.py`
   exits 0 ("26 old paths stay deleted · 14 pages under the 8192 B read cut · 12 over it with a
   TL;DR") and `scripts/concepts.py --check` exits 0 ("the ledger matches the tree"). No hygiene
   edit was needed; the scoreboard records both exit codes (0 / 0).

## 2. The recon that paid, and the recon that did not

- **Paid:** `git ls-files '*.md'` byte census and a 30-line Python prototype for the four metrics
  before writing code — 504 docs / 4,837,214 B, stack 21,320 B (2.6× 8,192), task sets 72,151 /
  52,355 / 54,785 B, read-cut scope 345 pages / 114 >8 KB / 13 TL;DR / **101 offenders**, orphans
  361 / 504 (2,871,006 B), `docs/adr/README.md` 0 links, 167 ADR orphans, 14 verified / 490
  unverified, rule restatements avg **9.9** in the 152-doc scope, 5-gram overlap **2.2 %**.
- **Paid:** `scripts/tests/test_blind_inventory.py` — a new `scripts/*.py` loaded with
  `spec_from_file_location` becomes a blind file red unless declared in `harness.toml` or pinned
  (and the pin may only shrink). Reading it before writing code chose the additive, hot-file-free
  route: tests **statically import** `from scripts import <module>`, so `impact.blind_files` sees
  the real consumer and no `harness.toml`/`blind_pins.json` edit was needed.
- **Paid:** `scripts/tests/test_script_cli_imports.py` pins `EXPECTED = 173` and probes every
  `scripts/*.py` in a child with `PYTHONPATH` stripped; rederive owns the count and our scripts
  import `harness.core.proc` only after inserting `ROOT`.
- **Did not pay:** grepping for the scout's `ROOT_OWNED` deny-list (`test_agent_context_layers`) —
  it lives on the unlanded `lane/repo-context-layers-pass3` branch, not here; wrote our own
  `RULES` data table from root `AGENTS.md`'s actual non-negotiables instead.

## 3. Decisions, and what decided them

- **Additive-only, static imports over harness.toml.** No Makefile/doc/AGENTS/harness.toml edit;
  the four scripts are imported by their tests (not loaded by path), so blind inventory and
  verify-changed both see them with zero data-edge edits. Reversible: wiring `make where`/gates
  later is one Makefile/explain-target edit (handoff below).
- **`check_read_cut` scope decided and stated:** tracked `docs/**/*.md`, every tracked `AGENTS.md`,
  root `README.md`/`CONTRIBUTING.md`/`SECURITY.md`. `STATE.md`, `evidence/**` and `harness/README.md`
  are out (records/specs with their own owners). TL;DR = a line in the first 20 lines that *opens*
  with `tl;dr` after emphasis — the same signpost rule as `harness_docs._opens_with_tldr`, wider
  window; `harness_docs` stays stricter for `docs/harness/`.
- **Ratchet semantics:** new offender red; baseline row grown is "not improved" red; fixed row is
  a stale row red until `--write-baseline` shrinks `pinned`; the writer refuses to add or grow any
  row. That makes a baseline rerun unable to hide the defect it exists for.
- **`docs_dupes` rule-owner first, scope stated:** 8 root `AGENTS.md` rules (the 7 non-negotiable
  clauses split as the scout did — `user_id`, `404_not_403`, `append_only`, `never_update`,
  `plugins_sdk`, `reasons_shape`, `never_log_secrets` — plus the `verify_fast` command rule), owner
  `AGENTS.md`. Population = tracked `*.md` minus `docs/adr/`, `docs/archive/`, `evidence/` and the
  owner: **152 docs, avg 9.9** restatements/rule (scout 10.9 on 385 docs; the evidence worklogs are
  records and excluded). Shingles second, 5-gram word
  overlap over 387 docs (excl. archive/evidence): **12,649 of 582,195 shared = 2.2 %**, top pairs
  `docs/test-value.md ↔ harness/report/test-value.md` 30.9 % (rendered copy),
  `emil-design-eng ↔ review-animations` 25.7 %.
- **`context_map` degrades honestly.** No `CONTEXT.md` exists on this tip, so every path prints
  `context: absent` and L2 is 0 files; `governs:` matches directory prefixes; tests come from
  declared `[[visibility.data_edges]]` globs (not guessed imports), commands from `[seam_checks]`
  longest prefix, triggers from `[doc_triggers]`; unmapped pages print `UNMAPPED`. Human output is
  capped at 2 KB per path. Deferred `make where` stays deferred (scout C6).
- **One owner per fact in the scoreboard:** `context_budget` composes `docs_dupes.rule_report`,
  `check_read_cut.scan`, `context_map.index`, `check_doc_freshness.front_matter` and runs the two
  named doc gates when present — no second parser for the same fact. `--check` is the budget gate
  (0/1/2); `--check-evidence` is the generated-file staleness gate.
- **Tests use fixture git repos and `harness.core.proc.run`**, never raw `subprocess` (the
  primitive-duplication ratchet) and never a mocked filesystem.

## 4. Dead ends, with their price

- **Untracked fixture pages are invisible** — `check_read_cut --write-baseline` did not see a
  new `docs/new-big.md` until the test ran `git add`; the contract is *tracked* docs, so the test
  was fixed, not the script (~2 min, one red run). Same for `docs_dupes` new restatement fixture.
- **`layer_for` put `backend/**/*.py` in L5** on the first run because the `.py` rule preceded the
  product-code rule; fixed the order and kept tests as L5 (~1 min, one red run).
- **`TOKEN_NOTE` tripped ruff S105** (hardcoded-password heuristic on a name containing `TOKEN`);
  renamed `APPROXIMATION_NOTE` (~30 s).
- **`context_budget` pyrefly error** — dict literal inferred as a union; annotated
  `document: dict[str, Any]` (~30 s).

## 5. What I could not find

- **No `CONTEXT.md` or ADR-0196 on this tip** — the 8 context files are on the unlanded
  `lane/repo-context-layers-pass3`. Every script was written to work when they land (context
  lookup walks ancestors; L2 counts `**/CONTEXT.md`), but the L2 budget and the `make where`
  reader could not be measured against real context files here.
- **No checked-in answer for "which page is L3 vs L4"** beyond the scout's table; I encoded the
  classification as data in `context_map.layer_for` / `context_budget._layer_rows` and stated the
  boundary in each docstring. A reader who argues with the boundary edits one table, not code.
- **No `docs/adr` markdown links to count** — `docs/adr/README.md` still has 0 markdown links on
  this tip (off by number/title only); the map reports 0 links and 167 of 232 ADR records orphaned,
  110 docs click-reachable from `AGENTS.md`/`docs/README.md`.

## 6. Where I waited

None ≥ 30 s. Owning tests 8 s; the full `context_budget` run (composes all three siblings + both
doc gates) 4.3 s; `make verify-changed` 18.4 s.

## 7. What I would delete, and what I would keep

- **Delete (after the queue, `agent-docs-2`):** the ~101 read-cut offenders' missing signposts are
  the ratchet's list; the first wins are `docs/curated-edition-design.md` §13 (63,115 B) and
  `docs/curated-edition-implementation-plan.md` §§1–10 (58,698 B) per scout §7.5, which also cuts
  the two biggest routed-set pages.
- **Keep:** `docs/dupes` rule-owner table as a pytest-visible deny-list — the 2.2 % shingle signal
  alone would stay green while `verify-fast` is restated in 18 non-ADR docs.

## 8. What I would tell the next lane, in three lines

1. Re-measure before trusting a scout's numbers: this tip's 504 docs moved `AGENTS.md` to 8,046 B,
   `docs/README.md` to 10,041 B and both named red gates are already green.
2. Import new `scripts/*.py` from their tests (`from scripts import trait`) — that single line
   clears the blind-inventory ratchet without touching hot `harness.toml`/`blind_pins.json`.
3. Run `uv run python scripts/rederive.py` after committing scripts/tests (EXPECTED 173 → 177)
   and regenerate the four evidence JSON files only after the last tracked-doc edit (worklog/STATE).

## 9. Honest numbers

- Owning tests: **64 passed, 0 failed**, 6.6 s at the final tree (`uv run pytest` on the four
  files). Red-first: all four files failed at collection on `3131d07a5` before any script existed
  (evidenced).
- Mutations: **12/12 bitten** (evidenced: `/tmp/mutate_ad1.py` run, 3 per script; each mutation
  restored after the targeted test failed).
- `make verify-changed BASE=34d5c55b4…`: final run green, 7 selected test files (census + CLI-pin
  edges joined after rederive), **111 passed, 1 skipped, 0 failed**, ~115 s (evidenced: rc 0,
  `verify-changed: green` at `d786905d4`; first run at `e06d4837e` was 4 files / 64 passed).
- `check_sizes --changed`: 8 files checked, 0 over budget / 0 over ceiling (evidenced).
- `static_delta --base 34d5c55b4…`: 0 introduced / 0 pre-existing (evidenced).
- Seam gate `harness.py check --fail-on-seam`: no seam touches (evidenced).
- Scout re-measured deltas at base: docs +119 files / +1,168,888 B; always-read 19,571 → 21,320 B
  (+1,749; ratio 2.4× → 2.6×); minimal task sets 68,922/50,606/49,614 → 72,151/52,355/54,785;
  read-cut offenders 124 → 101 of 114 (scope widened to 345 pages); orphans 248 → 361 of 504;
  verified 12 → 14 (of 504); duplicate avg 10.9 → 9.9 in scope (14.8 with worklogs); shingle 2.2 %
  unchanged; red doc gates 2 → 0 (evidenced by the commands above).
- Time from worktree add to final commit: ~35 min (derived from commit timestamps; untimed start).

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find` — not_used (the brief and study named every file; a domain-term search was not needed)
- `make explain` — not_used (no red gate to explain; the two base gates were green)
- `make cost` — not_used (owning tests peak 257 MB against a 4000 MB guess in verify-changed)
- `make verdict` — not_run (no merge; lane reports green verify-changed; lander runs its own)
- `make lanes` — not_used (own worktree, no shared-file claim)
- `make verify-fast` / `make verify-full` / `make land-suite` — not_run (never in a lane)

## LOG

```jsonl
{"t": "2026-12-17T11:31:36-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~11:33", "stamp": "derived", "cmd": "git ls-files '*.md' | wc -c + python prototype (4 metrics)", "exit": 0, "why": "re-measured base: 504 docs / 4,837,214 B; stack 21,320; tasks 72,151/52,355/54,785; read-cut 101/114; orphans 361/504; restatements avg 9.9; shingles 2.2%"}
{"t": "~11:34", "stamp": "derived", "cmd": "uv run python scripts/harness_docs.py; uv run python scripts/concepts.py --check", "exit": 0, "why": "both red gates the scout named are green at this base"}
{"t": "~11:36", "stamp": "derived", "cmd": "make lane-start LANE=agent-docs-1", "exit": 0, "why": "opened worklog + sidecar"}
{"t": "~11:37", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_context_budget.py scripts/tests/test_docs_dupes.py scripts/tests/test_check_read_cut.py scripts/tests/test_context_map.py -q", "exit": 2, "why": "red-first: 4 collection errors (modules absent) at 3131d07a5"}
{"t": "~11:42", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_*.py (4 new files) -q", "exit": 0, "why": "64 passed after implementation"}
{"t": "~11:44", "stamp": "derived", "cmd": "uv run ruff format/check + pyrefly check on 8 new files", "exit": 0, "why": "lint/type clean; renamed TOKEN_NOTE (S105), fixed layer order"}
{"t": "~11:45", "stamp": "derived", "cmd": "make verify-changed BASE=34d5c55b4557df52eb4b817b006cf636f2eb0067", "exit": 0, "why": "64 passed, 4 selected tests, static 8.2 s + tests 8.3 s = 18.4 s"}
{"t": "~11:46", "stamp": "derived", "cmd": "uv run python scripts/check_sizes.py --changed 34d5c55b4…; uv run python scripts/static_delta.py --base 34d5c55b4…; harness.py check --fail-on-seam", "exit": 0, "why": "sizes 8 files 0 over; static 0 introduced; no seam touches"}
{"t": "~11:47", "stamp": "derived", "cmd": "uv run python /tmp/mutate_ad1.py", "exit": 0, "why": "12/12 mutations bitten (3 per script), each restored after the red"}
{"t": "~11:48", "stamp": "derived", "cmd": "scripts --write-baseline/--write for evidence JSON; git commit", "exit": 0, "why": "evidence/context-budget.json, context-map.json, read-cut-baseline.json, docs-dupes-baseline.json committed"}
{"t": "~11:50", "stamp": "derived", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census/EXPECTED(177)/reachable(309); §6 re-quoted 25 json flags, consumers 86+85+91+45=307; sabotage wall re-read 47/47 BITE"}
{"t": "~12:10", "stamp": "derived", "cmd": "make verify-changed BASE=34d5c55b4…", "exit": 0, "why": "final: 7 test files, 111 passed, 1 skipped, 0 failed, ~115 s"}
```
