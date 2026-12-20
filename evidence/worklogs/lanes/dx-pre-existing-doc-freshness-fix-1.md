# dx-pre-existing-doc-freshness-fix-1 — work log

**Wall clock:** 2026-12-20T09:00Z → 2026-12-20T09:20Z   **Commands:** ~25   **Guarded seconds:** fast checks only (~5s total)
**Tip at start:** 898b9f10f (base, branch lane/dx-pre-existing-doc-freshness-fix-1, /private/tmp/wt-docfresh)   **Tip at end:** final lane commit follows this log   **Files touched:** docs/review-rubric.md, worklog, derived context-map

## LOG

```jsonl
{"t": "2026-12-20T09:09:41Z", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "read brief, AGENTS.md, AGENT-SKILLS.md, HANDOFF §9/§19/§22/§51/§68/§79, SWARM-BOARD, check_doc_freshness.py, docs/review-rubric.md, docs/README.md conventions", "exit": 0, "why": "lane opened on base 898b9f10f after creating worktree via git coworktree add"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_doc_freshness.py", "exit": 0, "why": "baseline: 1 look-here STALE — docs/review-rubric.md verified 2026-12-19, backend/app/curated/ moved 2026-12-20"}
{"t": null, "stamp": "none", "cmd": "git log 4397d7771..898b9f10f -- backend/app/curated/ pyproject.toml harness/harness.toml scripts/check_sizes.py; git show 2eb58ee98", "exit": 0, "why": "governed-path move since last verification: page_parts.py -> part_adapter.py rename and restate_more desk-name fallback only; no contract or rubric claim changed"}
{"t": null, "stamp": "none", "cmd": "test -e each path cited in docs/review-rubric.md; grep pyproject [tool.importlinter], harness.toml [capacity]/doc_triggers, Makefile targets", "exit": 0, "why": "all cited paths and targets exist (contracts/flow/editor/styles/critic/facts/plugins, scripts, docs/agent-context, tests, pyproject, harness.toml)"}
{"t": null, "stamp": "none", "cmd": "uv run lint-imports", "exit": 0, "why": "14 contracts kept, 0 broken; matches rubric's dependency-contract pointer"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_naming.py -q", "exit": 0, "why": "6 passed; placement ratchets own naming rules"}
{"t": null, "stamp": "none", "cmd": "make concepts ARGS=--families-py; make search TERM=Reason; uv run python scripts/check_sizes.py --changed 898b9f10f", "exit": 0, "why": "concept families report (memo 5, matching sixth-memo red example), search and size gates work"}
{"t": null, "stamp": "none", "cmd": "uv run python harness/bin/harness.py check --fail-on-seam", "exit": 2, "why": "stale rubric command without --base reds gate mode: --base is required; fixed both copies in rubric to --base <sha>"}
{"t": null, "stamp": "none", "cmd": "uv run python harness/bin/harness.py check --fail-on-seam --base 898b9f10f", "exit": 0, "why": "no seam touches; confirmed corrected command shape works"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_doc_headings.py; check_doc_citations.py; vocab.py; adr_index.py --check; harness_docs.py; check_doc_freshness.py", "exit": 0, "why": "doc gates green after review-rubric edit; freshness now reports no page moved"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=898b9f10f", "exit": 0, "why": "scoped static gate green at final tip (docs/freshness/citations/context-map/comments green)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/context_map.py --write; make log-lint", "exit": 0, "why": "context map written last for tracked worklog; log-lint green"}
```

## 1. Where I started, and why there

Created `/private/tmp/wt-docfresh` from base `898b9f10f` on branch `lane/dx-pre-existing-doc-freshness-fix-1` with `git coworktree add`. Read the brief, `AGENTS.md`, `AGENT-SKILLS.md`, HANDOFF §9/§19/§22/§51/§68/§79, SWARM-BOARD, `scripts/check_doc_freshness.py`, `docs/review-rubric.md`, and `docs/README.md` conventions. The freshness sweep named exactly one look-here page: `docs/review-rubric.md` (verified 2026-12-19; `backend/app/curated/` moved 2026-12-20).

## 2. The recon that paid, and the recon that did not

- Paid: `git show 2eb58ee98` showed the only governed-path move since the last verification was `flow/pages/page_parts.py` -> `part_adapter.py` plus a `restate_more` name fallback; the rubric never names those symbols, so no claim was invalidated.
- Paid: running every cited command rather than trusting the page exposed a second stale fact: `harness.py check --fail-on-seam` without `--base` now exits 2 in gate mode; with `--base 898b9f10f` it exits 0.
- Bought nothing: no need to run heavy suites or engine-ab; the page states pointers and review questions, not current measurements.

## 3. Decisions, and what decided them

- Bumped `docs/review-rubric.md` `verified:` to 2026-12-20 only after re-checking every cited path, target, and gate against current code; no prose/design rewrite.
- Added the required `--base <sha>` to both copies of the harness seam-gate command in the rubric (copy edit; AGENTS.md and docs/harness already document the flag).
- Left `governs:` unchanged: the page still governs the same paths; `backend/app/curated/` remains the engine tree even after the internal rename.

## 4. Dead ends, with their price

- None material. The missing `--base` failure was diagnosed in one command; no speculative edits made.

## 5. What I could not find

No other look-here page at this base. Older worklogs named `docs/data-model.md` / `docs/postgres-architecture.md` as pointer-stale in earlier trees; they are not stale at `898b9f10f` (verified 2026-12-18, governed dirs unmoved since).

## 6. Where I waited

Nothing blocked; all probes ran in seconds (lint-imports and naming test under 2s; doc sweeps under 5s).

## 7. What I would delete, and what I would keep

Delete the stale `--base`-less command spellings in the rubric. Keep rule 4 (`legacy_` path naming) left for a gated content decision: the legacy engine was deleted (ADR-0088 amendment 38), so no `legacy_` pipeline folder/module remains in code; changing the naming rule is not a date/copy fix.

## 8. What I would tell the next lane, in three lines

The freshness gate's date-only rule means a same-day rename can stale a page whose claims are untouched; still re-check every pointer and command before bumping `verified:`. `harness.py check --fail-on-seam` requires `--base` in gate mode. Run `context_map.py --write` last after adding the tracked worklog.

## 9. Honest numbers

- Baseline freshness: 1 page to re-read (`docs/review-rubric.md`); after edit: `no page moved — 16 doc(s) verified, 0 expired, 697 unverified, 0 partly expired`.
- Effective gate checks: `lint-imports` 14 kept/0 broken; `test_curated_naming.py` 6 passed; `check_doc_freshness` look-here 1 -> 0.
- Red command proof: `harness.py check --fail-on-seam` exit 2 before; with `--base 898b9f10f` exit 0.
- Final scoped gate: `make verify-static-changed BASE=898b9f10f` green; `make log-lint` 0 red.

## 10. Tools I did not use, and why (an enum, not a feeling)

- make find — not_used (brief named the page and its governed paths; used git/grep directly)
- make explain — not_used (read the freshness script and gate owners directly)
- make cost — not_needed (fast checks only)
- make verdict — not_run (no merge/push; doc-only lane)
- make lanes — not_used (single-file doc edit, no shared-lane conflict)
- make verify-fast / make verify-full — not_run (no product behavior; scoped docs gates are the relevant proof)

## Ambition and reframe

- **Altitude:** the goal beyond the goal is a review rubric that can be trusted the moment a reviewer opens it, not merely a date bump: every pointer and command in the page was actually executed on the current tree, including finding a stale CLI flag.
- **Depth:** compared the last verification commit to the current tip, read the actual governed-path diff, checked all cited paths/targets, and ran every mechanical gate the page points at.
- **Range:** used the repository's existing freshness/doc gates and command-line probes as the outside judge instead of self-certifying the edit.
- **Reframe term:** this was a **certificate-truth stale-command repair** lane — one dated evidence block plus two broken command pointers, not a rubric redesign; the remaining legacy naming rule is reported as gated rather than silently rewritten.
