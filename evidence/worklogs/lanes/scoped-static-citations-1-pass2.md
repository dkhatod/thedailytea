# lane/scoped-static-citations-1-pass2 — the trial-merge blocker clear on final5

**Next command:** nothing owed on the code. The tip is `merge origin/land/final5 @ 682f0295c`
on `lane/scoped-static-citations-1`; `check_doc_citations.py` exits 0, both `verify-static-changed`
arms are green, the four walls were re-read at the tip (0 of 4 STALE), and `tip-audit --require-tip`
leaves only the lander's suite receipt red (78/79).

**The integration branch moved while this lane ran.** `origin/land/final5` was `682f0295c` when the
merge was made and the brief/review measured there; it is `d07086b32` now (191 commits on, 4 lanes
landed by hand + a 2104-passed land-suite receipt at 19:06). The lane merges `682f0295c` as the brief
names; the citation stays valid at the newer tip (the `trial-report` row is at 558 and the note at
565 in `scripts/explain_provenance_rows.py` on both). `BASE=origin/land/final5` now compares against
other lanes' work (52 python files), so the floor sha is spelled out in every receipt below.

## Where I started

Worktree `/tmp/wt-ssc1p2`, branch `lane/scoped-static-citations-1-pass2` off the pass1 tip
`70a19e03f`, then `git merge origin/land/final5` @ `682f0295c`. Premises checked before editing:
- **The blocker reproduced first.** `uv run python scripts/check_doc_citations.py` exited 1 on the
  merged tree with exactly two findings: `docs/harness/HOWTO-tooling.md:42` and `:178` cite
  `scripts/explain_provenance.py:569` — `range past the file`. final5's `explain_provenance.py` is a
  15-line re-export; the rows moved to `scripts/explain_provenance_rows.py` (683 lines), the
  `trial-report` row at 557–568 with its note at 565.
- **The four merge conflicts are all derived files** (`docs/projection-layer-design.md`,
  `evidence/projection/census.json`, `scripts/tip_stamps.json`, `scripts/view.py`): git's rerere
  resolved each to final5's side, `scripts/rederive.py` rewrote them (census 96 in universe,
  projection quotes → `full_budget_bytes=19840`, EXPECTED 184 and reachable unchanged, report green).
  Nothing hand-written was discarded.
- `docs/harness/HOWTO-tooling.md` holds the page **twice** (this is F3 of the review): copy A
  (lines 1–141) carries the truth-updated body (49 cases / 6.4 s, 935-line budget), copy B (142–391)
  the stale body **plus** the sections A lacks and repeats of them. I re-pointed the citation in both
  copies and did **not** reconcile the duplicate — see "What I would delete".

## The fix

`docs/harness/HOWTO-tooling.md` lines 42–43 and 179–180 (both copies): the paragraph now reads
"(`STATE.md:31` pointed at the `trial-report` row, now `scripts/explain_provenance_rows.py:565`; the
sweep said `range past the file`) — the old arrow form would have said a line inside a 683-line file
was past the file. Then `check_doc_citations.py`: **exit 0** —
"every pointer names code that is there (docs/adr/`283, docs/harness/`0 whole paths)".

## Followups

1. **HOWTO-tooling duplicate (F3) — NOT reconciled, followup recorded.** The brief at
   `harness-local/agent-workflow/briefs/howto-tooling-duplicate-1.md` carries the measured cut (keep
   A 1–141, fold B's unique tail, drop the doubled Where/rederive/What-to-do, ~201 lines) and the
   gates to run. Left for the page owner: the two `rederive.py` blocks disagree (41 lines with the
   `CI calls them` + `land-train` paragraphs vs 29), the `CI calls them` paragraph is glued to the
   previous one by a botched merge, and `evidence/docs-dupes-baseline.json` lists the page. Checked
   safe: the citation population is `docs/ 2098` against a floor of `1740`, and this page holds only
   2 counted citations, so a delete cannot breach the floor.
2. **The two base-red fixtures are dynamic on final5 — confirmed, nothing to fix.**
   `scripts/tests/test_projection_quotes.py` derives the budget (`_explain_map_bytes()`,
   `base['explain map']`), `scripts/tests/test_land_train_derived_docs.py:46` reads it out of
   `view.py` with a regex; on the merged tree `uv run pytest` both files: **21 passed in 41.4 s**.
3. **The verify-changed selection hole — fixed by a declared edge.**
   `scripts/view.py` has 3 importers (`test_view.py`, `test_view_claims.py`,
   `test_view_failures.py`) and **no** import edge to the two tests that read its
   `full_budget_bytes=` literal as text. Added `[[visibility.data_edges]]` for
   `scripts/view.py` in `harness/harness.toml` naming both, with the why; `impact.py
   scripts/view.py` now prints the declared edge and `declared_edge_problems` is empty. Selection
   measured: lane-diff (`BASE=ab6df69e9`, row ported into `/tmp/wt-ssc1`) **31 → 33** files, both
   now in the `run:` line; merged tree `BASE=682f0295c` **35** files (`verify-changed` green:
   575 passed / 1 skipped), both selected (`scripts/tests/test_land_train_derived_docs.py`,
   `scripts/tests/test_projection_quotes.py`) and printed as `declared (2 changed file(s), 4
   declared test(s))`.
   Pinned by three assertions in `test_blind_inventory.py::test_the_checkout_declares_valid_edges...`.
   Note (pre-existing, not fixed): `impact.py` still lists a declared test on its "cap hit — NOT
   selected" line when it also reaches the change through >4 import edges (`test_land_train_derived_docs.py`
   appears on both lines); the `run:` line is right.
4. **Census premise (F4) — wording only, in the review brief, not a tracked doc; nothing changed.**
   At `70a19e03f` the sabotage wall's census is `paths 37 / universe 5`; on the merged tree it is
   `paths 38 / universe 5` (final5 added a tool) and `scripts/check_doc_citations.py` is still in
   `path_list`. The 37→36 / 5→4 drop in the pass1 worklog is the **reverted** dead-end and the
   worklog says so.

## What I would delete, and what I would keep

Delete the stale second copy of `docs/harness/HOWTO-tooling.md` (B, lines 142–391) — recipe in
`howto-tooling-duplicate-1`; the page owner's call, out of scope here. Keep: the `scripts/view.py`
data edge + its pin (an import graph cannot see a regex read, and the census budget will move again).

## 10. Tools I did not use, and why

- `make find` — `not_used`: the brief named every file; they were read directly.
- `make explain` — `not_used`: `scripts/explain_provenance_rows.py` was read as a file.
- `make cost` — `not_used`: wall times came from the tools' own seconds lines and the sabotage log.
- `make verdict` — `not_used`: not a merge gate for a lane; `verify-changed` is the gate.
- `make lanes` — `not_used`: no shared-file claim needed (`harness/harness.toml` and `Makefile` are
  the lander's cluster; the row is additive).

## LOG

The opening row is the clock of the first move (the worktree was made at 18:41); the rows below carry
`derived` clocks read from the session and the commands' own exit lines.

```jsonl
{"t": "2026-12-17T18:41:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~18:43", "stamp": "derived", "cmd": "git merge origin/land/final5 (682f0295c)", "exit": 0, "why": "4 derived conflicts, rerere resolved each to final5's side"}
{"t": "~18:43", "stamp": "derived", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census 96 in universe; projection quotes -> full_budget_bytes=19840; EXPECTED 184, reachable unchanged; report green; 4/4 walls stale"}
{"t": "~18:45", "stamp": "derived", "cmd": "uv run python scripts/check_doc_citations.py", "exit": 1, "why": "the blocker reproduced: HOWTO-tooling.md:42 and :178 -> scripts/explain_provenance.py:569, range past the file"}
{"t": "~18:48", "stamp": "derived", "cmd": "uv run python scripts/check_doc_citations.py (after the re-point)", "exit": 0, "why": "every pointer names code that is there (docs/adr/ 283, docs/harness/ 0 whole paths)"}
{"t": "~18:50", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_projection_quotes.py scripts/tests/test_land_train_derived_docs.py -q", "exit": 0, "why": "21 passed in 41.4 s — followup 2 confirmed dynamic on final5"}
{"t": "~18:52", "stamp": "derived", "cmd": "uv run python scripts/impact.py scripts/view.py", "exit": 0, "why": "fan-in 3 (the three test_view*.py) and neither census-budget reader: the selection hole"}
{"t": "~18:54", "stamp": "derived", "cmd": "uv run python scripts/impact.py --base ab6df69e9 (row ported into /tmp/wt-ssc1)", "exit": 0, "why": "31 -> 33 selected files, both declared tests in the run line"}
{"t": "~18:55", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_blind_inventory.py scripts/tests/test_impact_base.py -q", "exit": 0, "why": "31 passed in 27.0 s with the new pin"}
{"t": "~18:57", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_static_changed.py scripts/tests/test_check_doc_citations.py -q", "exit": 0, "why": "28 passed (14 + 14) in 9.0 s"}
{"t": "~18:58", "stamp": "derived", "cmd": "uv run python scripts/sabotage.py --only verify-static-citation-sweep", "exit": 0, "why": "BITE red 4.92 s / green 5.39 s; 56 guards at this tree"}
{"t": "~19:00", "stamp": "derived", "cmd": "make verify-static-changed BASE=HEAD", "exit": 0, "why": "0-python arm: the three doc sweeps green, 0 python file(s) selected"}
{"t": "~19:01", "stamp": "derived", "cmd": "make verify-static-changed BASE=origin/land/final5", "exit": 0, "why": "python arm: green for 5 file(s); the census sweep ran in both arms"}
{"t": "~19:02", "stamp": "derived", "cmd": "make verify-static-delta BASE=origin/land/final5", "exit": 0, "why": "static_delta: PASS — 0 introduced ruff/format/pyrefly/sizes"}
{"t": "~19:03", "stamp": "derived", "cmd": "make check-sizes", "exit": 0, "why": "2156 files, 1672 budgets, 0 over budget, 31 over ceiling (recorded debt)"}
{"t": "~19:04", "stamp": "derived", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base origin/land/final5", "exit": 0, "why": "no seam touches detected"}
{"t": "~19:06", "stamp": "derived", "cmd": "uv run python scripts/rederive.py (after the work-log record commit)", "exit": 0, "why": "census moved only by the record (122->123 total, records 71->72); view.py budget stayed 19840"}
{"t": "~19:12", "stamp": "derived", "cmd": "make sabotage (via rederive walls-refresh at a82d2e9de)", "exit": 0, "why": "56/56 guards bit (56 BITE), 135.8 s, green"}
{"t": "~19:12", "stamp": "derived", "cmd": "make parameter-proofs / make scenarios / parity trio (via rederive)", "exit": 0, "why": "17/17 proofs 47.3 s · 49 cases 5.2 s · 76 passed 8.5 s · all recorded at a82d2e9de"}
{"t": "~19:13", "stamp": "derived", "cmd": "git commit scripts/tip_stamps.json", "exit": 0, "why": "the four stamps read at a82d2e9de; rederive: every pin matches this tree"}
{"t": "~19:20", "stamp": "derived", "cmd": "make verify-changed BASE=682f0295c", "exit": 0, "why": "selected 35 of 868 test file(s) (2 declared edges, 4 declared tests), 575 passed / 1 skipped, static 17.1 s + tests 223.6 s"}
{"t": "~19:22", "stamp": "derived", "cmd": "uv run python scripts/tip_audit.py --require-tip", "exit": 1, "why": "78/79, 0 of 4 walls STALE at 96f3fdcfd; the one red is the lander's suite receipt"}
{"t": "~19:24", "stamp": "derived", "cmd": "make log-lint", "exit": 1, "why": "113 tracked logs, 21 red pre-existing; this lane's own log is not named (§10 rows and ## LOG both pass)"}
```
