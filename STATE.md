# Lane `page-plan-wire-1-pass2` — state

**Where.** Branch `lane/page-plan-wire-1-pass2`, worktree `/tmp/wt-ppw1p2`, based on `lane/page-plan-wire-1` (f3baff330)
merged with `origin/land/final5` (ab6df69e9). Page-plan ADR renumbered 0196 → **0197** (land's CONTEXT ADR stays 0196).

**Done in pass2.** Merge resolved by derivation: blind_pins 15 via `impact.blind_files`, sabotage anchor 15→16,
`BLIND_PINNED = 15`, adr index/concepts/census/quote rederived. Leak fixed: `_WIRE_CACHE` keyed
`(user_id, edition_id, frame_id, page_n)` + red-first on-demand test (owner warms, stranger 404; mutation reds with
1293 B). Schema/OpenAPI: `ReaderPage` optional-absent fields optional, router tag de-duplicated, openapi.json +
client.ts regenerated. Identity fixture: `lead.json` page 4 has non-empty `refs` + unique story `d-reading-r2`,
test asserts non-null `mapFramePage` and `seenItemIds` on stored/projected/slice. Reader state merges each slice's
`reading_order` (reordering fixture test).

**Next command.** `gen_schema_doc` golden `render()`/`--check` test; re-measure gzip via `wire_artifacts()` and
update ADR-0197/worklog; then commit worklog/STATE FIRST, rederive + refresh walls at the FINAL commit, re-review.
