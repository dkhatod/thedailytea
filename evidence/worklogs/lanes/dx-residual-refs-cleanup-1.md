# dx-residual-refs-cleanup-1 — work log

**Wall clock:** 2026-12-20T03:44:18-05:00 → 2026-12-20T03:54:20-05:00   **Commands:** ~38   **Guarded seconds:** ~45 (checks/static)
**Tip at start:** 898b9f10f   **Tip at end:** branch `lane/dx-residual-refs-cleanup-1` tip   **Base:** 898b9f10f
**Files touched:** `Makefile`, `AGENTS.md`, `docs/README.md`, `docs/review-rubric.md`, `docs/art-direction.md`, `docs/composition-engine-decisions.md`, `docs/testing-and-deployment.md`, `docs/user-flows.md`, `docs/adr/0088-amendment-13-one-honest-cut.md`, `backend/app/curated/facts/body.py`, `backend/app/curated/facts/body_chrome.py`, `frontend/src/lib/server/editions.ts`, derived map, this log.

## LOG

```jsonl
{"t": "2026-12-20T03:44:18-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-20T08:47:35Z", "stamp": "observed", "cmd": "uv run python scripts/check_doc_freshness.py; rg targeted stale refs in scratch merge of naming 10d36d562 + legacy ad237e989", "exit": 1, "why": "red-first on combined naming+legacy tree: 4 freshness pages STALE (AGENTS, art-direction, composition-engine-decisions, review-rubric) and 8 stale refs found (Makefile picture.py; body.py/body_chrome facts.breaks; editions.ts legacy comment; user-flows old /edition URL; ADR-0088 am13 facts/breaks.py x3)"}
{"t": "2026-12-20T08:49:21Z", "stamp": "observed", "cmd": "git commit -m 'fix(refs): clear naming and legacy residual comments, docs and dates'", "exit": 0, "why": "cleanup commit d4c8445d7 (11 files + docs/testing-and-deployment date); comments deleted not added, copy edits and front-matter dates only; no behavior"}
{"t": "2026-12-20T08:51:54Z", "stamp": "observed", "cmd": "check_comments --changed; check_doc_freshness/citations/headings; vocab; ruff/format/pyrefly; check_sizes --changed", "exit": 0, "why": "all green at branch tip; 0 unmarked comments added, 0 freshness pages moved, citations/headings/vocab green, 2 changed py files 0 over budget/1 pre-existing ceiling debt"}
{"t": "2026-12-20T08:50:30Z", "stamp": "derived", "cmd": "rerun stale-ref rg + doc freshness + comments --changed on scratch merged naming+legacy+cleanup tree", "exit": 0, "why": "after proof (anchored between red 08:47:35Z and checks 08:51:54Z): rg exit 1 (no stale refs); doc freshness 0 moved; comments 0 added"}
{"t": "2026-12-20T08:53:43Z", "stamp": "observed", "cmd": "make verify-static-changed BASE=898b9f10f", "exit": 0, "why": "green at final content: 20 primitive tests 8.72s, ruff/format/pyrefly 0, headings/freshness/vocab/citations/map green, vulture 0 new, sizes 0 over, import contracts green, comments 0"}
```

## Fixes

1. **Naming residuals.** `Makefile:1330` quoted `critic/rules/picture.py` — updated to the renamed `critic/rules/picture_pixels.py`. Refreshed truthful `verified: 2026-12-20` on the four naming look-here pages after re-reading them: `AGENTS.md`, `docs/review-rubric.md`, `docs/art-direction.md`, `docs/composition-engine-decisions.md`. Also refreshed `docs/README.md` and `docs/testing-and-deployment.md` because this commit's `Makefile` edit moves a path they govern (doc-freshness caught both).
2. **Legacy residuals.** Deleted the stale `facts.breaks` comments (`body.py:565-567`; full explanatory block `body_chrome.py:498-520` per no-comments) and the false `legacy edition never pays` comment in `frontend/src/lib/server/editions.ts:88-90`. Repointed `docs/adr/0088-amendment-13-one-honest-cut.md` (3 places) and removed the false old `/edition/{edition_id}` paragraph from `docs/user-flows.md:273` (post-legacy route is deleted). No product behavior change: AST dump identical for `body.py` and `body_chrome.py`; `editions.ts` diff is 3 comment lines only.
3. **Deferred to lander (confidence: exact rows).** Did not hand-edit derived files. Stale derived rows after naming+legacy: `scripts/size_budgets.json` — `frontend/src/routes/edition/[editionId]/+page.svelte: 5` (line 1246; the row missing from legacy handoff), plus the four legacy rows `facts/breaks.py: 22`, `facts/form.py: 39`, `flow/composition_text.py: 90`, `flow/furniture/cover_inside.py: 99`; `scripts/blind_pins.json` — 2 rows (`composition_text.py`, `cover_inside.py`, lower `pinned` 13->11); `backend/vulture_baseline.txt` — 2 rows (`text_part`, `choose`). Verified on scratch merge: `check_sizes --changed` refuses those 5 rows; `test_blind_inventory.py` reds on the 2 rows; vulture ratchet exits 0 with 2-removed notice.

## Reframe + Ambition

Reframe: these are not code defects; they are stale claims left by two authorized structural moves (naming renames, legacy deletions) plus dates that the moves invalidated. Fixed at the owners (Makefile comment, two stale comments, two user-facing docs, five front-matter dates), not by editing derived pins. Altitude: a reader or lane following any residual pointer finds only live paths; Depth: verified on the real combined naming+legacy tree, not just on the base (base 898b9f10f does not contain either move — red proof and after proof ran on a scratch merge, and the cleanup commit cherry-picks with one expected conflict in `editions.ts` resolved to legacy's `planUrlFor(editionId)`). Range skipped; narrow cleanup with one right answer. Outside judge: rg red->exit 1, doc-freshness 4 STALE->0, check_comments 0 added, AST equality, verify-static-changed at final tip.

## TDD / mechanical proof

- **Red** (combined naming+legacy scratch tree): targeted rg found 8 hits (Makefile `critic/rules/picture.py`; `facts.breaks` in body.py:567 and body_chrome.py:515; `legacy edition never pays` editions.ts:88; `/edition/{edition_id}` user-flows.md:273; `facts/breaks.py` ADR-0088 am13:26,80,143); `check_doc_freshness.py` printed 4 STALE pages (AGENTS.md, docs/art-direction.md, docs/composition-engine-decisions.md, docs/review-rubric.md).
- **Green** (same combined tree + cleanup commit): same targeted rg exit 1 (zero hits); doc-freshness 0 STALE/no page moved; check_comments --changed 0; doc citations green. AST compare `ast.dump(ast.parse(base))` == `ast.dump(ast.parse(tip))` for `body.py` and `body_chrome.py`; `editions.ts` diff removes only the 3-line comment.

## Gated docs

No design/contract change; copy edits only (path repoints, stale paragraph deletion, verified-date refreshes), so no ADR was drafted. Seam guidance emitted for these paths: `[gated] Doc change. Verify the source-of-truth rule: one owner per fact.` (docs/) and `[gated] Interaction sequence. Verify the sequence still matches the code.` (docs/user-flows.md); curated comment deletions touch `[gated] The curated engine's contracts (ADR-0088). A shape change → raise the schema version and amend the ADR.` with no shape change. Human/lander review remains the gate.

## Checks (branch tip unless noted)

- `check_comments.py --changed 898b9f10f`: 0 unmarked comments added.
- `check_doc_freshness.py`: no page moved — 16 verified, 0 expired, 697 unverified.
- `check_doc_citations.py`: every pointer names code that is there (docs/adr 291, docs/harness 0).
- `check_doc_headings.py`: exit 0; `scripts/vocab.py`: 0 reds.
- `ruff check` + `ruff format --check` on the 2 changed py files: green; `pyrefly`: 0 errors.
- `check_sizes.py --changed 898b9f10f --base 898b9f10f`: 2 changed files, 0 over budget, 1 pre-existing ceiling debt (body.py).
- `make verify-static-changed BASE=898b9f10f`: green at final tip after worklog/context-map commit.
- Scratch merge proof: `rg` zero stale refs; freshness 0 STALE; citations green; comments 0 added; expected lander stale-derived rows listed above.
- Limits: base 898b9f10f predates naming+legacy, so the branch tip still contains `facts/breaks.py` etc.; full proof requires lander applying cleanup after naming+legacy (cherry-pick conflict only in editions.ts). No full suite/verify-fast/Playwright; no derived edits; docs changes await review under gated triggers. The legacy branch's double blank line at `frontend/src/lib/server/editions.test.ts:79` is not in base and remains on legacy.

## 10. Tools I did not use, and why (an enum, not a feeling)

- make find — not_used (review JSON named exact files/lines)
- make explain — not_used (read target sources directly)
- make cost — not_needed (focused checks under 60s)
- make verdict — not_run (no merge/push)
- make lanes — not_used (private worktree)
- make verify-fast / verify-full — not_run (comments/docs/front-matter only; focused static gates + verify-static-changed)

## 11. Friction

reframe: base 898b9f10f has neither naming nor legacy move, so residual stale refs/doc freshness only exist on the combined tree; verifying required a scratch merge and the cleanup commit conflicts in editions.ts until lander resolves. Small fix: lane briefs for cross-branch residuals should say "stack on combined lanes X+Y, verify on merge tree" or provide an integration base.
