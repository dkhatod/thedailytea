# STATE — lane/curated-129-routing-placement-1 (routing → placement obligation, roadmap #129 item 2)

- Owned: backend/app/curated/editor/desks.py, backend/tests/test_reader_desk_choices.py (kept 130/130), new backend/tests/test_reader_desk_placement.py (147 lines, manager ruling B), derived pin scripts/tests/test_check_sizes_write_tree.py (PINNED_WRITTEN_50), worklog + this STATE. Base 9b62c56b7; branch lane/curated-129-routing-placement-1.
- Behavior: explicit open source assignment wins (desk.stated); explicit reader-hidden source assignment -> More (fallback row) with desk.hidden {desk, into}; otherwise compare open vs reader-hidden claims before visibility: hidden winner -> More only (never next open claim), hidden loser leaves open winner eligible; stale/never-opened opt-in unchanged.
- Checks: read-first red commit 337020149 (6 failed in test_reader_desk_choices.py); after fix+split test_reader_desk_choices.py + test_reader_desk_placement.py 19 passed; routing neighbors 69 passed; editor neighbors 88 passed 9 skipped (no TEST_DATABASE_URL); mutation 1 bites 4 tests, mutation 2 bites 1; make verify-static-changed BASE=9b62c56b7 green 4 files; make verify-static-delta BASE=9b62c56b7 PASS new 0; size_pins --check green; verify-changed --plan selects 161 files (wide suite not run: no TEST_DATABASE_URL, brief asked owning tests).
- Pre-existing red at base: test_curated_desk_rules.py::test_fact_rules[episode-5-watching-desk.kind] (desk.claim vs desk.kind) — untouched by this lane.
- Next command: git commit (owned + derived + worklog + STATE); then message manager report <=3000 chars and contracts lane completion. Open question: none for routing; More/coverage lane (item 3) needs cases: hidden technology article -> more, hidden youtube video -> more, stated hidden -> more, open stated news + hidden technology -> news.

## Pass 2 (lane/curated-129-routing-placement-1-pass2, base 98d500bc6)

- Blocker: genuine exclusion/mute negative control. Red test added in backend/tests/test_reader_desk_placement.py: excluded/muted items are in the desk_items pool and desk_for inputs, expected no desk/More; red on base (TypeError: desk_items got unexpected keyword 'excluded').
- Next command: implement exclusion/mute inputs in backend/app/curated/editor/desks.py (split rung helpers if size needs), run owning tests, mutations, static checks, rederive/context-map last; update worklog/STATE/report.

