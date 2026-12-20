# dx-engine-ab-identity-1 — work log

**Base:** 898b9f10f · **Branch:** lane/dx-engine-ab-identity-1 · **Worktree:** /private/tmp/wt-engabid

**Reframe + Ambition.** The page number was doing two jobs: locating a sheet and identifying an editorial unit; once a page insertion shifts numbers, exact pairing turns one insertion into every later page failing. Identity matching separates editorial identity from folio navigation: role, desk, section, feature (or block item ids when a page has no feature), then ordinal, with content fingerprints resolving same-identity multi-page groups. Altitude: visual A/B comparison should fail on what changed editorially, not on where a page landed. Depth: real plan fixture and cached real live-2026-11-16 output shifted +2 (28/28 page_moved, 0 changed). Range skipped: no cross-field need; one classifier with pure tests. Outside judge: the red-first classifier tests plus the real-plan shift sample and the static/comment/size gates.

## What changed

- `scripts/probes/engine_ab_identity.py` — pure editorial identity classifier: identity parts (role, desk, section, features or block item ids), ordinal within identity group, normalized page content (folio/contents page numbers masked), exact-content alignment before changing pairs, ambiguity refusal with one-sided evidence, moved/added/removed/changed rows with both side page numbers.
- `scripts/probes/engine_ab_index.py` — imports identity row type/classifier; `classify_identity` wrapper; `KINDS` adds `page_moved` and `page_ambiguous`; `Pair.changed` excludes moved diagnostic; `Pair.moved`; `pairs_for(..., match='identity'|'exact')`; page-specific spaces; pixel findings skip moved/ambiguous and use each side's page number; verdict names shift diagnostics.
- `scripts/probes/engine_ab_page.py` / `.html` — moved rows styled separately; each side's own page number in links and labels; ambiguous rows one-sided with unique anchors; counts list identity rows.
- `scripts/probes/engine_ab.py` — `--match identity|exact` (default identity; all existing flags kept); changes.json records `a_n`, `b_n`, `identity`, `match`; render-only round-trips them; README notes renumbered count.
- `scripts/tests/test_engine_ab_identity.py` — 14 red-first tests: shifted/folio, pure shift passes identical, added/removed, ambiguous duplicate identity preserving both sides, content alignment across intra-identity insertion, unique changed page, all identity components + blocks, repeated identical content, real plan fixture shift, index sheets each side, ambiguous one-sided index, render_saved roundtrip, pairs_for default identity, exact mode preserved.
- `scripts/tests/test_engine_ab.py` — taxonomy test covers the two added kinds (5 lines).

## Usage

```bash
make engine-ab ARGS="--day live-2026-11-16 --pin 1"                  # identity matching (default)
make engine-ab ARGS="--day live-2026-11-16 --pin 1 --match exact"    # prior page-number pairing
make engine-ab ARGS="--render-only"                                  # rebuild from changes.json
```

**Doc suggestion (not edited — docs/ is gated and needs human review):** in `docs/composition-engine-operating.md` §`engine_ab.py`, add one sentence/flag row: `--match identity` (default) pairs pages by role, desk, section, feature (or block item ids), and ordinal, reporting renumbered pages as diagnostic `page_moved` and refusing ambiguous duplicate identities; `--match exact` preserves page-number pairing.

## Checks

- Red-first: 12 new tests failed before implementation (`classify_identity`/fields/flag missing).
- Targeted: `uv run pytest scripts/tests/test_engine_ab_identity.py scripts/tests/test_engine_ab.py scripts/tests/test_engine_ab_space.py scripts/tests/test_engine_ab_evidence_dir.py -q` → **44 passed** (5.30 s).
- Real sample (read-only `/private/tmp/vis-main` cached live-2026-11-16 a4, 28 pages, +2 shift with folio renumbering): **28 page_moved, 0 changed/false failures**.
- `make verify-static-changed BASE=898b9f10f` → green: 6 changed Python files; ruff/format/pyrefly 0 errors; sizes 0 over budget (engine_ab.py 675/700, test_engine_ab.py 693/700); comments 0 unmarked added; docs/context checks green.
- New module keeps index under 700 (engine_ab_index.py 556; new identity module 275).

## Limits / risks

- Conservative ambiguity: same identity group with multiple pages and no exact content match refuses pairing (one-sided `page_ambiguous` rows), so changed multi-page More/colophon/exhibit groups can surface as ambiguous rather than guessed.
- Page-number normalization masks folio number lines and pure-digit lines on contents pages; other printed references to page numbers are still ordinary content changes.
- Ordinal is computed within each paper's identity group; exact-content matching handles unchanged shifts, but changed equal-count same-identity groups are refused, not paired by guessed ordinal.
- No product behavior, no docs edit (gated), no merge/push.

## Friction

Docs gate blocked adding the one-line usage note to `docs/composition-engine-operating.md`; reported as a doc suggestion instead → reviewer/manager has to relocate or approve the one sentence.
