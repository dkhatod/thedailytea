# curated-129-routing-placement-1 — work log

**Wall clock:** 2026-12-20T00:17:33-05:00 → 2026-12-20T00:45:00-05:00 (about 28 min)   **Commands:** ~30   **Guarded seconds:** unknown
**Tip at start:** 9b62c56b7   **Tip at end:** (see final commit)   **Files touched:** 5 owned/derived

## LOG

```jsonl
{"t": "2026-12-20T00:17:33-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "uv run pytest tests/test_reader_desk_choices.py tests/test_curated_desk_rules.py -q", "exit": 1, "why": "baseline: 14 passed, episode fact_rules red pre-existing (desk.claim vs desk.kind)"}
{"t": null, "stamp": "none", "cmd": "uv run python /tmp/probe_c129r.py", "exit": 0, "why": "reproduce: hidden technology winner promoted to news, hidden assignment promoted to news, opt-in/stale controls"}
{"t": null, "stamp": "none", "cmd": "git commit -q -m 'wip(lane): red tests for hidden winner strictly to More'", "exit": 0, "why": "red-first commit 337020149: 6 failing tests in test_reader_desk_choices.py"}
{"t": null, "stamp": "none", "cmd": "uv run pytest tests/test_reader_desk_choices.py -q", "exit": 0, "why": "green 19 passed after minimal desks.py fix"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=9b62c56b7", "exit": 1, "why": "size budget red: test_reader_desk_choices.py 260 lines vs budget 130"}
{"t": null, "stamp": "none", "cmd": "uv run pytest tests/test_reader_desk_choices.py tests/test_reader_desk_placement.py -q", "exit": 0, "why": "green 19 passed after manager ruling B split"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/size_pins.py --write", "exit": 0, "why": "derived pin: new >=50 test file moved PINNED_WRITTEN_50"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=9b62c56b7", "exit": 0, "why": "green for 4 files: ruff/format/pyrefly/sizes/comments/import-contracts"}
{"t": null, "stamp": "none", "cmd": "make verify-static-delta BASE=9b62c56b7", "exit": 0, "why": "new 0 pre-existing 0"}
{"t": null, "stamp": "none", "cmd": "uv run pytest tests/test_reader_desk_choices.py tests/test_reader_desk_placement.py tests/test_google_news_topic_desks.py tests/test_curated_stated_topics_and_breadth.py tests/test_curated_new_plugin_desks.py tests/test_curated_desk_records.py tests/test_curated_release_facts.py tests/test_curated_release_page.py -q", "exit": 0, "why": "69 passed routing neighbors"}
{"t": null, "stamp": "none", "cmd": "uv run pytest tests/test_curated_editor.py tests/test_curated_ledger_cost.py tests/test_edition_preview_curated.py tests/test_curated_board_route.py tests/test_topic_desks.py -q", "exit": 0, "why": "88 passed 9 skipped (no TEST_DATABASE_URL) nearest editor neighbors"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=9b62c56b7 --plan (via scripts/verify_changed.py)", "exit": 0, "why": "161 test files selected; wide suite skipped (no TEST_DATABASE_URL, brief asked owning tests)"}
```

## 1. Where I started, and why there
Read the brief, root/backend AGENTS, docs/harness/HEAD.md, owner-decisions-final, roadmap-1 item 2, Astra review, curated-body scout, then editor/desks.py, desks_open.py, contracts/desk_records.py, styles/magazine/desks.json, services/paper_desks.py and the existing desk tests. The brief's premise held: on base, a hidden topical winner (technology hidden, item topic technology + article) returned `("news", desk.hidden)` and a hidden source assignment returned `("news", desk.hidden / desk.fallback)`. First probe reproduced both reds plus the controls (open assignment wins, hidden loser leaves technology, opt-in/stale fallback).

## 2. The recon that paid, and the recon that did not
Paid: reading desks.py + open_desks + _outranks + claims; the probe of all nine routing cases before touching code; discovering the More desk is the style's fallback row (id "more", fallback=True) so hidden winner destination is that row from style data. Did not pay: first attempt at an inline python -c probe failed on shell newline escaping (one command, then wrote /tmp probe file); none else wasted.

## 3. Decisions, and what decided them
- Hidden winner: compare applicable claims before visibility (open rows vs reader-hidden rows), hidden winner lands on the style's fallback desk ("more"), reason desk.hidden {desk: hidden winner, into: more}; never next open claim. Reverse cost: one branch.
- Explicit assignment precedence: stated in open desk ids -> desk.stated; stated in reader-hidden ids -> More with desk.hidden; stale/never-opened opt-in falls through as before. Reverse cost: two lines.
- Exclusions/mutes stay upstream (out of pool); hide keeps item in More membership; negative control via desk_items(pool) union.
- Manager ruling B on size budget: do not raise test_reader_desk_choices.py 130->130+; moved new tests to new file backend/tests/test_reader_desk_placement.py (147 lines), kept test_reader_desk_choices.py at 130 with the renamed/tightened existing compatibility test. Derived pin scripts/tests/test_check_sizes_write_tree.py PINNED_WRITTEN_50 updated by scripts/size_pins.py --write; no size_budgets raise.

## 4. Dead ends, with their price
- Tried to keep all new tests in test_reader_desk_choices.py: verify-static-changed red at sizes (260/130). Cost ~2 min + manager question; fixed by split per ruling B.
- First split edit used a non-unique anchor (`item = _topic_story("technology")` 7 hits) and failed; redone with test-scoped anchor and removal of 3 stray blank lines. Cost ~1 min.
- First new-file import had unused load_style and ruff isort split; fixed in one edit. Cost ~1 min.

## 5. What I could not find
No answer from the test-visibility lake for "which tests import desks.py" without running the plan; verify_changed --plan printed 161 files (import closure), so a lane-level true scoped run is effectively the wide suite. A tool should print the attribution edge per changed file (it prints the set, not why desks.py reaches e.g. test_edition_api.py). Also no live DB run: TEST_DATABASE_URL unset, 9 preview tests skipped.

## 6. Where I waited
Waited for manager ruling on the size-budget conflict (messaged main; reply B came while mutation proof/static checks ran). No other >=30s waits; all pytest runs <5 s; static checks ~20 s; verify_changed --plan ~5 s.

## 7. What I would delete, and what I would keep
Delete: the old comment in desk_for that said a hidden desk's story "prints on the desk that claims it next" (removed; contradiction is now in the docstring). Keep: the fallback row lookup from style data (no hardcoded "more") and _hidden_placement structured params {desk, into}.

## 8. What I would tell the next lane, in three lines
The routing fix is done and green; More lane (coverage) should treat desk == "more" membership (desk_items/plan.desks more) as the residual home for hidden winners and must not re-promote them.
test_reader_desk_choices.py is exactly at its 130-line budget; put any new reader-desk tests in test_reader_desk_placement.py or ask before growing.
A new >=50-line test file requires scripts/size_pins.py --write (PINNED_WRITTEN_50 in scripts/tests/test_check_sizes_write_tree.py).

## 9. Honest numbers
- 6 new red-first tests failed at commit 337020149; 4 failed under mutation 1 (hidden-winner promotion), 1 under mutation 2 (hidden-assignment precedence) — evidenced (outputs in transcript/commit).
- Owning tests 19 passed in 0.10-0.16 s; routing neighbors 69 passed in 1.18 s; editor neighbors 88 passed 9 skipped in 4.81 s — evidenced.
- static-changed green 4 files, static-delta PASS new 0 — evidenced.
- Estimated saved: no benchmark; unevidenced.

## 10. Tools I did not use, and why
make lanes — not_needed (worktree lane, no shared checkout claim made).
make cost — not_used (runs are seconds, no re-run priced).
make verdict — not_run (no merge; branch-only evidence).
make search — not_used (direct grep/find on a known 200-line file).
