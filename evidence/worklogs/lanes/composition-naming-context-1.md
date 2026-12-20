# composition-naming-context-1 — readable composition paths and six context cards

**Wall clock:** 2026-12-20T07:42:00+00:00 → 2026-12-20T08:10:00+00:00   **Commands:** ~70   **Guarded seconds:** ~85 (tests/checks)
**Tip at start:** 898b9f10f   **Tip at end:** final lane commit follows this log   **Files touched:** 277 code/test/doc/derived paths (34 renames) + 6 cards + worklog

## LOG

```jsonl
{"t": "2026-12-20T07:42:00+00:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/composition-naming-context-1 /private/tmp/wt-rename 898b9f10f", "exit": 0, "why": "created isolated lane worktree; read AGENTS.md, AGENT-SKILLS.md, HANDOFF-CURRENT.md §9, SWARM-BOARD.md, reframe/be-ambitious/no-comments"}
{"t": null, "stamp": "none", "cmd": "git mv + AST import/path rewrite for 34 curated modules; update tests/docs/pins", "exit": 0, "why": "mechanical rename stage committed cb464fdb0; no aliases/behavior/deletions; protected files not moved; map published to lander/legacy/test-framework"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_naming.py test_curated_book.py test_curated_compose_plans.py -q", "exit": 0, "why": "42 passed after rename and import repair"}
{"t": null, "stamp": "none", "cmd": "uv add context cards + index/task-map links + context map", "exit": 0, "why": "six docs/agent-context/composition-*.md cards committed 6332d166e; docs/README stayed 6132 B byte-neutral"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py; scripts/context_map.py --write", "exit": 0, "why": "derived pins concepts/inventory/size/test_check_sizes_write_tree updated 7160cb444; report refreshed 29973ec0d; clean-tree stamps sabotage run stopped after time"}
{"t": null, "stamp": "none", "cmd": "uv run ruff check --fix .; wrap 11 docstring lines; repair .facts.picture_sizes -> .facts.renditions and 3 bare aliases", "exit": 0, "why": "static delta introduced 128 -> 0; committed 4938451f0"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_naming.py test_curated_book.py test_curated_compose_plans.py test_curated_picture_renditions.py test_curated_body_cut.py test_curated_large_band.py -q", "exit": 0, "why": "102 passed in 13.70 s"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=898b9f10f; make verify-static-delta BASE=898b9f10f", "exit": 0, "why": "changed green for 276 files; delta PASS 0 introduced; sizes 0 over budget; comments 0"}
{"t": null, "stamp": "none", "cmd": "scripts/context_map.py --check; scripts/concepts.py --check; scripts/check_doc_citations.py; scripts/rederive_docs.py", "exit": 0, "why": "map green, concepts green, citations green, rederive_docs exit 0"}
{"t": null, "stamp": "none", "cmd": "cold-card-check agent (read only docs/agent-context/README.md + composition cards)", "exit": 0, "why": "answered hidden precedence editor/desks.py::desk_for and final counts flow/desk_more_count.py::restated_details in 19 s"}
{"t": null, "stamp": "none", "cmd": "uv run python harness/bin/harness.py check --fail-on-seam --base 898b9f10f; make log-lint", "exit": 0, "why": "seam gate passed for curated; log-lint green after adding LOG and §10"}
```

Lane `lane/composition-naming-context-1`, base `898b9f10f`, branch commits
`cb464fdb0` (mechanical renames), `6332d166e` (cards), `7160cb444` / `29973ec0d`
(derived pins/report), `4938451f0` (import order + attribute-name repair), final worklog commit.

## Reframe + Ambition

Reframe: the problem is not a folder reshuffle; it is that a traceback, import line or context
route names a role without naming the editorial decision that owns it. A reader should reach the
owner of a decision (claim assignment, residual membership, final count reconciliation, pacing,
style negotiation, landing) from the path or one lean card. Ambition used Depth and Altitude:
the outside judge is the mechanical gates (focused suites, verify-static-changed, verify-static-delta,
context map/concepts/citations/comments/sizes) plus one cold agent reading only the new cards and
correctly naming `editor/desks.py::desk_for` for hidden-winner precedence and
`flow/desk_more_count.py::restated_details` for final count reconciliation. Speed skipped.

## Rename map (old -> new, why)

Mechanical stage only; no behavior edits, no aliases/compat shims, no deletions. Renamed files
keep their existing functions and tests; imports, docs citations, concepts, inventory and size
budget keys follow the new path.

| old | new | why |
|---|---|---|
| flow/errors.py | flow/placement_errors.py | states the flow's placement refusal, not generic errors |
| flow/desks.py | flow/desk_format.py | answers desk format/label/start-page, distinct from editor claim resolver |
| flow/lead.py | flow/lead_section.py | the lead section pour, not editor lead eligibility |
| flow/sections.py | flow/edition_sections.py | builds the edition's reading-order sections |
| flow/pages/pages.py | flow/pages/column_pour.py | states the column/page pour decision |
| flow/settle/board.py | flow/settle/pack_board.py | exact band packing of a board, distinct from contracts/board.py |
| flow/pictures.py | flow/item_pictures.py | an item's offered pictures, distinct from facts/pictures.py |
| flow/form_marks.py | flow/compile_form_marks.py | compiles a form direction into page marks |
| flow/furniture/words.py | flow/furniture/page_words.py | the words furniture pages print |
| flow/band.py | flow/page_end_band.py | the page-end More band |
| flow/blocks.py | flow/block_parts.py | renders measured block parts |
| flow/findings.py | flow/layout_findings.py | the layout findings a section chose |
| flow/glyphs.py | flow/glyph_findings.py | glyph substitution findings |
| flow/marks.py | flow/marks_width.py | the marks-row width helper |
| flow/sheet.py | flow/contact_sheet.py | the wall's contact sheet |
| flow/returned.py | flow/returned_pairings.py | pairing items returned from a feature |
| flow/driver.py | flow/section_pour.py | drives sections through the pour |
| flow/form_method.py | flow/form_material.py | rules a routed form reads from material |
| flow/furniture/page.py | flow/furniture/page_build.py | shared furniture page build helpers |
| flow/row.py | flow/makeup_row.py | one side-by-side make-up row |
| flow/pieces.py | flow/column_items.py | measured column items the pour places |
| facts/band.py | facts/band_shape.py | extreme-aspect strip rule |
| facts/renditions.py | facts/picture_sizes.py | sizes one picture is offered at |
| facts/shapes.py | facts/shape_facts.py | reads declared plugin shape facts |
| facts/types.py | facts/adapter_types.py | types an adapter is handed/returns |
| contracts/titles.py | contracts/title_key.py | the shared title-key rule |
| critic/art/base.py | critic/art/art_finding.py | art-judge finding vocabulary |
| critic/rules/base.py | critic/rules/rule_finding.py | rule finding context vocabulary |
| critic/cover.py | critic/cover_reading.py | cover reading |
| critic/form.py | critic/form_reading.py | form reading |
| critic/rules/ledger.py | critic/rules/printed_ledger.py | printed-figure ledger rule |
| critic/rules/picture.py | critic/rules/picture_pixels.py | pixel guard for pictures |
| probes/rhythm.py | probes/rhythm_report.py | rhythm report over review bundles |
| probes/variety.py | probes/variety_report.py | variety report over the corpus |

Protected integration files `flow/book.py`, `flow/desk_forms.py`, `flow/deskflow.py`,
`flow/band_rows.py` were not moved; only their imports/internal path prose changed. Remaining
alias modules `facts/breaks.py`, `facts/form.py`, `editor/eligibility.py` were left in place
for `legacy-deep-load-1`; naming ratchet lowered to `{breaks: 2, eligibility: 2, form: 2}`.

## Context cards (new files under docs/agent-context/)

- composition-facts-contracts.md
- composition-assignment.md
- composition-coverage.md
- composition-pages-pacing.md
- composition-style-negotiation.md
- composition-landing.md

Each follows the TEMPLATE fields: question it answers, entry point, consumes/produces, never owns,
targeted verification, verified ref. `docs/agent-context/README.md` adds the card index;
`docs/README.md` row "Change a composition stage" links the cards while staying byte-neutral
(6132 B, no always-read or T1/T2/T3 growth). Context-map purpose/entrypoint metadata was not
extended because no existing seam owns it; proposal: add card fields to the frontmatter/map
schema only with a future owner.

## Verification (at final code commit 4938451f0)

- Focused tests: `uv run pytest backend/tests/test_curated_naming.py test_curated_book.py test_curated_compose_plans.py test_curated_picture_renditions.py test_curated_body_cut.py test_curated_large_band.py -q` -> 102 passed.
- `uv run lint-imports` -> 14 contracts kept, 0 broken.
- `make verify-static-changed BASE=898b9f10f` -> green for 276 files.
- `make verify-static-delta BASE=898b9f10f` -> PASS, 0 introduced/pre-existing.
- `make check-sizes-changed BASE=898b9f10f` -> 276 changed files, 0 over budget, 7 named-debt over ceiling.
- `scripts/check_comments.py --changed 898b9f10f` -> 0 unmarked comments added.
- `scripts/check_doc_citations.py` -> green (docs/adr 291, docs/harness 0 whole paths).
- `scripts/context_map.py --check` -> green; `scripts/concepts.py --check` -> green; `scripts/rederive_docs.py` -> exit 0.
- `scripts/rederive.py`: size pins, concepts, scripts inventory, census, quotes, reachable pins green; report refreshed (29973ec0d); stamps/sabotage stage stopped on the clean-tree rerun (land-holder refreshes walls at merge).
- Cold agent card test: reading only docs/agent-context/README.md + composition cards, it answered `editor/desks.py::desk_for` (hidden precedence) and `flow/desk_more_count.py::restated_details` (final counts) in 19 s.

## T1 floor delta (debt, no raise)

Base 898b9f10f T1 minimal routed set = 76547 B; final = 76596 B (+49 B from longer renamed
path citations in docs/composition-engine.md and docs/composition-engine-decisions.md).
Recorded floor remains 73820 B; `context_budget.py --check` is red on the pre-existing T1 floor
(73820 -> 76596) and unchanged on always-read/L3/T2/T3. Always-read stack stays 13431 B.

## 10. Tools I did not use, and why (an enum, not a feeling)

- make verdict — not_run (no merge/push; lander owns fresh-clone verification)
- make verify-fast / make verify-full — not_run (wide suites belong to lander; focused owning batch run)
- make where — not_used (context_map --check and direct path reads)
- make concepts --families — not_used (duplicate stems measured by test_curated_naming)
- make engine-ab — not_used (no behavior change; parity covered by tests)
- make lanes — not_used (single isolated worktree)

## Risks / follow-ups

- `legacy-deep-load-1` deletes `facts/breaks.py`, `facts/form.py`, `editor/eligibility.py`;
  reconcile `backend/tests/test_curated_naming.py` duplicate-stem pins to empty/synthetic then.
- Lander (`land-79-lander-r4`) has the frozen old->new map; reapply to reconciled protected files
  (book/desk_forms/deskflow/band_rows only need import-path updates).
- Context cards intentionally use the new card fields rather than the existing CONTEXT.md
  heading set; `TEMPLATE.md` remains the owner of CONTEXT.md shape.
- Friction: a path-map edit plus relative-import repair exposed that importing renamed modules
  via `from package import module` and attribute names (e.g. `facts.renditions`) are not covered
  by import-linter or AST import rewrite alone; smallest fix is a rename-map helper that resolves
  every relative/absolute/bare module reference and asserts no field-name collisions before writing.
