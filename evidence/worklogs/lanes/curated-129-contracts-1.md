# curated-129-contracts-1 — work log

**Wall clock:** 2026-12-20T00:18:27-05:00 → 2026-12-20T00:20:51-05:00   **Commands:** counted in LOG
**Tip at start:** 9b62c56b7   **Tip at end:** d961a0875 (derived stamp commit follows)   **Files touched:** 23 (docs/ADRs + linked docs + worklog/STATE + generated index/map + heading allows)

## LOG

```jsonl
{"t": "2026-12-20T00:18:27-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git status --short; git log --oneline -5", "exit": 0, "why": "read base state and branch"}
{"t": null, "stamp": "none", "cmd": "read brief, AGENT-SKILLS, owner-decisions-final, doc-map-1, roadmap-1, review-1/2, HEAD/REVIEW, harness.toml, reframe/be-ambitious", "exit": 0, "why": "load governing contracts before edits"}
{"t": null, "stamp": "none", "cmd": "read cited ADRs 0101/0088 am10/am11/am19/0110/0138/0092/0100/0102 and linked docs", "exit": 0, "why": "read at source before amending"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_doc_citations.py; check_doc_freshness.py; check_doc_headings.py --base 9b62c56b7; adr_index.py --check; context_map.py --check; harness_docs.py", "exit": 0, "why": "baseline docs gates green"}
{"t": null, "stamp": "none", "cmd": "message sibling curated-129-routing and manager; confirm semantics/baseline scope", "exit": 0, "why": "coordinate precedence wording and lane scope"}
{"t": null, "stamp": "none", "cmd": "write 0101-amendment-01 and 0102-amendment-01; amend source clauses; sync linked docs", "exit": 0, "why": "record owner final ballot in docs/ADRs only"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/adr_index.py --write", "exit": 0, "why": "regenerate ADR index via owner: 243 ADRs"}
{"t": "2026-12-20T00:18:52-05:00", "stamp": "observed", "cmd": "make lane-start LANE=curated-129-contracts-1", "exit": 0, "why": "worklog skeleton and opening row"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "dirty tree: pins unchanged, report/stamps skipped"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_doc_citations.py; check_doc_freshness.py; check_doc_headings.py --base 9b62c56b7; adr_index.py --check; concepts.py --check --worktree; context_map.py --check; harness_docs.py; vocab.py; make log-lint; git diff --check", "exit": 0, "why": "all docs gates green after heading allow rows (2 decision(s) recorded)"}
{"t": null, "stamp": "none", "cmd": "git commit d961a0875", "exit": 0, "why": "docs/ADR amendments, linked docs, generated ADR index/context map, worklog, STATE, heading allows"}
{"t": "2026-12-20T00:20:51-05:00", "stamp": "observed", "cmd": "make verify-changed BASE=9b62c56b7", "exit": 2, "why": "wall-signal RED: parameter-proofs and scenarios stamps stale (19 and 2 inputs changed by these docs); next run rederive clean + commit stamps"}
```

## 1. Where I started, and why there
Started from the brief and `HANDOFF-CURRENT.md`/owner ballot, then read `doc-map-1.md` line references at preview b3e8f25b0 before touching any ADR. The premise held: the owner ballot settles residual More, strict hidden winners and Option A, while doc-map §4 owns the linked-doc synchronisation. No product code was read for edits; only enough code was read to quote current generated errors and template/fallback semantics for `style-authoring.md`.

## 2. The recon that paid, and the recon that did not
Paid: reading each ADR at source (0101, 0088 am10/am11/am19, 0110, 0138, 0092, 0100, 0102) and the linked docs; checking the actual generated format refusal and `STYLE_PARTS`/template fallback in code; reading the routing sibling's precedence message. Did not pay much: trying to batch shell gates in one wrapper command was refused by the permission layer; individual `pi.bash` calls were fast. No dead-end product probes.

## 3. Decisions, and what decided them
- Two linked amendments, not new ADR numbers: `0101-amendment-01` for coverage/routing/body and `0102-amendment-01` for pacing Option A (doc-map recommendation; preserves historical record and links superseded clauses at source).
- Keep original ADR bodies and headings intact; add labelled supersession/clarification notes that link forward. Striking only the re-ratifying sentence in 0088 am19 as doc-map asks.
- Do not freeze 12 frames/expected sets here: manager confirmed baseline references only (base 9b62c56b7, preview b3e8f25b0); proof obligations are recorded for coverage/acceptance lanes.
- Style authoring: use actual 7-format generated refusal and current DeskRecord fields; add format twin + one parameter rule and empty/fallback template semantics; no route-format equality/empty placeholders.
- Generated outputs via their owners: `adr_index.py --write`; worklog before `rederive.py`; context map last after tracked inputs.

## 4. Dead ends, with their price
- Initial batched shell wrapper refused by permission rules (one call, seconds); switched to parallel individual tool calls.
- First 0101 edit accidentally changed the section heading apostrophe to curly, caught by `check_doc_headings.py`; fixed to exact original heading before commit.

## 5. What I could not find
No blocking unknown. Unresolved for integration: exact final wording of the new amendments against the implementation lanes' final code and reviewer changes; line drift in doc-map references is expected and must be rechecked at integration. No verification of product code behavior was performed in this docs-only lane.

## 6. Where I waited
Waited briefly for the routing sibling/manager reply (message round-trip, under a minute); no long machine waits. Doc gates ran in a few seconds each.

## 7. What I would delete, and what I would keep
Delete: stale `harness-local/agent-workflow/evidence/sections-records/probe/` reference in `style-authoring.md` (replaced by real owning tests). Keep: historical ADR text and old reason-decoding examples; the measured `more.row.title_max_lines` cap.

## 8. What I would tell the next lane, in three lines
Read amendment 01s at the top of the linked-doc chain before editing product behavior; do not reintroduce terminal More caps or hidden-winner promotion as reasons. Run `check_doc_headings.py` after any ADR edit (curly apostrophes count as a removed heading). Write the worklog before `rederive.py` and `context_map.py --write` last after staging new tracked files.

## 9. Honest numbers
No speed claims; changed: 2 new ADRs, 8 amended ADR files, 8 linked docs, generated ADR index and context map (check final status); no product code. Unevidenced estimates: none.

## 10. Tools I did not use, and why
none needed: the brief and manager reply answered scope and baseline; docs gates and the existing scripts were the right instruments. Did not run product tests (docs-only lane); did not merge/push.
