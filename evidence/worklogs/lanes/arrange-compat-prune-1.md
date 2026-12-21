# arrange-compat-prune-1 — work log

**Wall clock:** 2026-12-20T20:39:39-05:00 → 2026-12-20T20:54:12-05:00 (~15 min)   **Commands:** ~25   **Guarded seconds:** unknown
**Tip at start:** 8d4259bc2   **Tip at end:** see `git log -1`   **Files touched:** `backend/app/curated/flow/settle/arrange.py`, `backend/app/curated/flow/settle/arrange_compat.py` (deleted), `backend/app/curated/flow/settle/__init__.py`, `backend/app/curated/flow/candidate_walk.py`, `backend/app/curated/flow/deskflow.py`, `backend/tests/test_curated_crown.py`, `backend/tests/test_curated_cast_live.py`, `backend/tests/test_curated_one_kind.py`, `backend/tests/test_curated_walk_templates.py`, `backend/tests/test_curated_sequence.py`, `backend/tests/compose_cache.py`, `backend/tests/test_corpus_compose_cache_guard.py`, `docs/adr/0088-amendment-16-one-judge-of-the-editions-shape.md`, this worklog

**Reframe + Ambition.** Reframe: `arrange_compat` was not a feature boundary; it was a second owner for names whose bodies had already moved to `candidate_walk` and `template_offers`, kept alive by tests patching the shim's private names. Altitude: one owner per search helper, no alias layer; Depth: tracked-consumer sweep, a red-first absence guard, and focused same-input tests before/after; Range skipped (no new API or external seam). Brief's base `8d4259bc2e29fe5ddd0e833fe85e73fab207c53c` matched `/private/tmp/wt-land79`; branched from it in `/private/tmp/wt-arrangecompat`.

## LOG

```jsonl
{"t": "2026-12-20T20:39:39-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "read brief, AGENT-SKILLS, finalized plan, bloat eval, backend/AGENTS.md, arrange.py, arrange_compat.py, candidate_walk.py, template_offers.py, crown tests and compose_cache guard", "exit": 0, "why": "recon: only tracked consumers are arrange.py, settle/__init__.py, and named tests; zero external importers"}
{"t": null, "stamp": "none", "cmd": "pytest focused fast baseline: test_curated_walk_templates.py test_curated_walk_reuse.py test_curated_one_kind.py test_curated_budget.py test_corpus_compose_cache_guard.py test_curated_cast.py crown::test_the_crown_is_kept... -q -n0", "exit": 0, "why": "before: 27 passed, 2 xfailed (A3 limit preserved)"}
{"t": null, "stamp": "none", "cmd": "pytest backend/tests/test_curated_walk_templates.py::test_settle_arrange_keeps_no_compatibility_surface -q -n0 (red)", "exit": 1, "why": "TDD red: arrange_compat module spec still exists and settle.arrange still exposes old aliases"}
{"t": null, "stamp": "none", "cmd": "delete arrange_compat.py; migrate settle/arrange.py imports from candidate_walk/template_offers/arrangement_offer; migrate crown/cast/one-kind tests and cache guard to candidate_walk.crowns/rank/crown_pins; update ADR citation to flow/candidate_walk.py::rank", "exit": 0, "why": "green implementation; zero remain live consumers"}
{"t": null, "stamp": "none", "cmd": "pytest focused fast green: walk_templates, walk_reuse, one_kind, budget, compose_cache_guard, cast, crown::test_the_crown_is_kept..., sequence -q -n0", "exit": 0, "why": "after: 32 passed, 2 xfailed; absence guard green; equal arrangements preserved on focused controls"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=8d4259bc2e29fe5ddd0e833fe85e73fab207c53c", "exit": 0, "why": "green: ruff, format, pyrefly 0 errors, sizes 0 over budget, comments 0 added, import contracts, doc citations, context-map"}
{"t": "2026-12-20T20:54:12-05:00", "stamp": "observed", "cmd": "pytest backend/tests/test_curated_crown.py backend/tests/test_curated_cast_live.py -q -n0", "exit": 0, "why": "full crown + live-cast files: 4 passed, 2 skipped in 292.79 s; skips are the existing documented live-day cast-drift guards"}
{"t": null, "stamp": "none", "cmd": "make lanes CLAIM=... LANE=arrange-compat-prune-1; make friction OBS=...", "exit": 0, "why": "lane claims released/reassigned for test files; friction filed"}
```

## Root cause and change

`arrange_compat.py` was split out of `arrange.py` when `arrange.py` sat at its recorded budget; it retained old explicit-axis callback wrappers and aliases after the search bodies moved to `candidate_walk` and template offers to `template_offers`. Tests still patched/called `settle.arrange._search_crowned`, `_rank`, `_candidate_compose`, `_crown_pins`, `_stated_a_crown`, `templates_for`, and `CROWNED_CAST`, so the compatibility surface kept a dead owner alive. The change deletes `arrange_compat.py` (156 lines), removes its aliases from `settle/arrange.py` and `settle/__init__.py`, imports `ComposeAt`/`Judge`/`Rank`/`Score` from `candidate_walk`, calls `template_offers.templates_for` directly for budget and crown desks, and migrates tests/cache guards to canonical owner names (`candidate_walk.crowns`, `rank`, `crown_pins`, `templates_for`, `page_templates.CROWNED_CAST`). Product orchestration behavior is unchanged; the only public-surface change is removing the shim and stale aliases. ADR 0088 amendment 16's citation now names `flow/candidate_walk.py::rank`.

## Reusable lesson

A size-budget compatibility module becomes a permanent second API when tests patch its private names. Delete the shim only after moving patch targets to the canonical owner; scan tracked imports, `__all__`, test comments/docstrings, cache-guard allowlist prose, and doc citations together. The red-first absence guard names exactly the removed surface so reintroduction fails at the owner, not in a distant behavior test.

## Friction

`make lanes` refused a second claim while this lane held 5 code paths, despite its docstring allowing multiple claims per change; I had to release production claims before claiming tests, losing the overlap guard between phases. Smallest fix: allow additive claim batches per lane or state one live 5-path cap and support union. Filed via `make friction`.

## Limits / checks

- Removed-name grep outside this worklog/provenance: zero live consumers; guard test in `test_curated_walk_templates.py` intentionally names the removed surface to assert absence, and historical ADR 0088 amendment 05 prose still names `_search_crowned` (not edited: historical/gated docs).
- Focused fast tests: 32 passed, 2 xfailed; full private-corpus crown/cast_live files: 4 passed, 2 skipped in 292.79 s (skips are existing live-day cast-drift guards).
- `make verify-static-changed` green at pre-commit working tree; lane-finish run pending final commit.
- No push/merge main, no peer-root contact, no OptMem, headless only.

## 10. Tools I did not use, and why

- `make find` — not_needed: brief and plan named files; `git grep` found all live consumers.
- `make explain` — not_needed: Makefile targets and check scripts inspected directly.
- `make cost` — not_run: focused checks stayed local; full corpus crown test intentionally bounded.
- `make verdict` — not_run: lane is local; no merge/landing.
- `make lanes` — used for claims/release; `make friction` used for the claim-cap obstacle.
