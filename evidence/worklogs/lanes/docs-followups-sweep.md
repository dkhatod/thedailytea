# docs-followups-sweep — work log

## LOG

```jsonl
{"t": "~22:41", "stamp": "derived", "why": "lane start"}
{"t": "~22:45", "stamp": "derived", "cmd": "uv run python -m harness.scenarios.run", "exit": 0, "why": "verify the 47-vs-49 scenarios count before editing HOWTO-tooling"}
{"t": "~22:47", "stamp": "derived", "cmd": "uv run harness/bin/harness.py scrub", "exit": 1, "why": "verify the 19-vs-4 scrub count before editing composition-engine-operating (6 findings; scrub exits 1 on findings)"}
{"t": "~22:50", "stamp": "derived", "cmd": "uv run python scripts/explain.py --map", "exit": 0, "why": "verify the 59-vs-N target counts before editing TOOLBELT"}
{"t": "~22:53", "stamp": "derived", "cmd": "make help", "exit": 0, "why": "check whether the four-verb static door (item 2) exists on the floor"}
{"t": "~22:57", "stamp": "derived", "cmd": "git branch -a --contains 1c25f8de9", "exit": 0, "why": "find whether the card deletion is landed or branch-local"}
{"t": "~23:06", "stamp": "derived", "cmd": "git commit (bbb1d2ebf)", "exit": 0, "why": "docs truth edits (item 1)"}
{"t": "~23:08", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_harness_docs.py scripts/tests/test_tool_inventory.py scripts/tests/test_check_doc_headings.py scripts/tests/test_explain*.py -q", "exit": 0, "why": "owning doc tests: 89 passed"}
{"t": "~23:09", "stamp": "derived", "cmd": "make verify-changed BASE=c0ca5ef29", "exit": 0, "why": "doc sweeps green; 0 python changed, 7.2 s"}
{"t": "~23:10", "stamp": "derived", "cmd": "uv run python scripts/static_delta.py --base c0ca5ef29", "exit": 0, "why": "PASS, nothing introduced"}
{"t": "~23:10", "stamp": "derived", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base c0ca5ef29", "exit": 0, "why": "no seam touches detected"}
{"t": "~23:20", "stamp": "derived", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census moved: explain consumer 83->85, tip-audit consumer 68->69 (this lane's edits name the tools); sabotage wall re-read at 029e14222 (47/47 BITE, 124.3 s)"}
{"t": "~23:24", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_projection_census.py -q", "exit": 1, "why": "red: §6 of docs/projection-layer-design.md quotes the consumer counts (83/68) the census now holds as 85/69"}
{"t": "~23:27", "stamp": "derived", "cmd": "git commit (b735a558b) + uv run python scripts/rederive.py", "exit": 0, "why": "§6 rows 83->85, 68->69, sum 277->280; every pin matches this tree at the final commit"}
{"t": "~23:28", "stamp": "derived", "cmd": "make verify-changed BASE=c0ca5ef29", "exit": 0, "why": "green: static 13.0 s + tests 123.6 s, 2 declared tests (test_projection_census, test_view), run 20261217T042202-d1676f65e7"}
{"t": "~23:28", "stamp": "derived", "cmd": "make tip-audit ARGS=--require-tip", "exit": 1, "why": "69/70, 0 of 4 walls STALE; the 1 red is the stale suite receipt (lander's, per brief)"}
```

**Wall clock:** 22:41 (worktree reflog 22:41:23) → 23:15 (~34 min)   **Commands:** 20+   **Guarded seconds:** unknown (no guarded run in this lane)
**Tip at start:** c0ca5ef29   **Tip at end:** e540e3c27 (final)   **Files touched:** 9 (5 docs + STATE.md + worklog + census.json + tip_stamps.json)

## 1. Where I started, and why there

Base `c0ca5ef29` (`origin/land/final5`), worktree `/tmp/wt-dfs` (`git coworktree add`). The brief's
first instruction is "confirm the fact on the tree first, then fix — never edit on a stale quote", so
the first hour was measurement, not editing.

**Two of the four items did not hold on this tree.** The brief's read-first list points at
`harness-local/agent-workflow/reviews/*.json`. Items 2 and 3 come from `harness-router-no-card`
followups 2 and 3, and both describe the state **after** the toolbelt card is deleted. On the floor
the card is still here: `docs/harness/HEAD.md:102-116` carries the `TOOLBELT-CARD` block,
`scripts/toolbelt_card.py` + `scripts/tests/test_toolbelt_card.py` exist, `make help` prints the card
(12 rows) plus one pointer, `toolbelt_card.MAX_LINES = 15` (not 6), `FLOOR_ROWS = {"rows": 12}`. The
deletion is the unlanded branch `lane/harness-router-no-card` (tip `95ad0ddf0`, reviewed 0 blockers;
`git merge-base --is-ancestor lane/harness-router-no-card origin/land/final5` → NO; `git
branch -a --contains 1c25f8de9` → only that branch). So:

- **Item 2** (pin the four verbs in `test_first_minute`, `MAX_LINES = 6`) is about that branch's
  static six-line `help` recipe. On the floor the door is the card, the card names `make find` and
  `make lanes CLAIM=` but **not** `make verify-changed` or `make land-gate` (`make help` output), so
  pinning all four by name would red; and `scripts/tests/test_tool_inventory.py` is one of the files
  that branch rewrites — the brief's own skip rule for an unlanded branch. Skipped, reported.
- **Item 3** (markers `TOOLBELT-CARD:begin` / `toolbelt_card` in no tracked file outside
  `STATE.md`/`evidence/worklogs/`) would red **on this floor**: the markers are here by design until
  that branch lands. Skipped, reported; the one-test shape to add after it lands is in §8.

## 2. The recon that paid, and the recon that did not

Paid (each changed an edit or prevented one):

- `uv run python -m harness.scenarios.run` → `scenarios: 49 cases · 5.4 s` (then 6.4 / 6.6 s warm via
  `make scenarios`) — confirms HOWTO-tooling's 47 is stale on both the count and the timing.
- `uv run harness/bin/harness.py scrub` → **6** findings, not the review's 4: three new worklogs
  landed since (`land-suite-parallel.md` ×2, `arm-b1.md`), all home-path in `evidence/worklogs/` +
  `scripts/tests/test_arm_trace.py`.
- `uv run harness/bin/harness.py check --fail-on-seam --base origin/main` → exits 1 at `uv run
  lint-imports` (domain `schema`, *the curated flow pours with the typesetter only* —
  `app.curated.flow` imports `app.curated.styles`). The composition page's claim "the seam check
  … pass" is false at this tip too, not only the "19 findings".
- `uv run pytest harness/tests -q` → 1 failed, 1087 passed, 1 skipped (250.2 s). The failure is
  pre-existing at the floor: `test_product_facts.py::test_the_product_fact_count_only_falls`,
  `harness/bin/tdt_test_visibility` 99 occurrences vs pin 96. So "the 169 harness tests pass" was
  stale on count **and** on verdict.
- `uv run python scripts/explain.py --map` → last line `45 gates catalogued; 111 make targets · 35
  with an entry · 3 alias · 73 declared non-gate · 0 unclassified` at `c0ca5ef29` (review said 110 —
  one target landed in the meantime).
- `git log -S'59 targets' -- docs/harness/TOOLBELT.md` → the table came in with `688f938f4`
  (14 Dec 13:17); `evidence/worklogs/lanes/harness-audit.md:8` names the base `1084f1eaa` and the
  same 59 / 23 / 1 / 35 numbers → that is the snapshot's sha.
- `wc -l scripts/explain_gates.py` = 935 and `scripts/size_budgets.json:1573` = 935 → the "948-line
  budget" quoted on the same HOWTO-tooling line is stale too.
- `git diff --name-only origin/land/final5...<branch> -- <my files>` over every
  `curated-prune-*`/`telemetry-*`/`legacy-composer-s2*` branch: two touch
  `docs/composition-engine-operating.md` — `legacy-composer-s2-backend` at line 159 and
  `legacy-composer-s2-backend-pass2` at line 156 (the same editorial hunk), both disjoint from my
  edit at 220-222 — no conflict. `verify-full-nightly*` changes the paragraph *above* my
  hunk in the same file and HOWTO-tooling lines 99/128 (my edits at 104-107) — disjoint lines.
  `docs-truth-pass3` (in the land queue) edits **exactly** MAP.md 6-10 → left MAP.md alone.

Did not pay (with the price):

- `git for-each-ref` / `git branch -a` listings to hunt the card deletion: ~90 s and `ctx_search`
  round-trips; `git log --all --diff-filter=D -- scripts/toolbelt_card.py` answered it in one line.
- `grep -rn` over the whole tree for `TOOLBELT-CARD` (5.2 KB output → cut): `git grep` (tracked
  only) was the right shape and 5× smaller.
- `sed -n` dumps of review JSONs (19 KB): the four followups I needed are ~3 KB; extract with a
  small python slice instead.

## 3. Decisions, and what decided them

- **Do item 1 as measured edits; skip items 2 and 3 with evidence.** Fork: edit on the review's
  quoted branch state vs edit the floor. Evidence: `make help` output, `git merge-base --is-ancestor`,
  `toolbelt_card.py` present. Cost to reverse: zero (nothing was edited for those items).
- **Leave `docs/harness/MAP.md`'s dated snapshot at `9ee33fc8d`.** Fork: leave the explicitly
  dated quote vs re-date to today's 111. Evidence: the brief allows leaving the dated quote;
  `lane/docs-truth-pass3` (unlanded, land queue) rewrites those exact lines at `7d95332c6` (109
  targets) — any edit here guarantees a conflict and is immediately superseded. Reported today's
  number instead (111 targets / 192 target-and-`.PHONY` lines).
- **TOOLBELT.md: label the table a snapshot and name the live command** rather than swapping 59 for
  111 inside a "tonight" heading: the table's other rows (85 runs, 6 duplicate pairs, 12 false
  premises) are that one night's census and cannot be re-derived. The live number is a sentence that
  says which command prints it.
- **composition-engine-operating.md: write what is true at `c0ca5ef29`** (lint-imports seam,
  scrub 6, harness tests 1 failed / 1087 passed / 1 skipped / 6.83 s collect) instead of only
  swapping 19 → 4: the review's "the seam check passes" was itself stale, and a sentence that says
  "the seam check passes" while the first `verify-docs` step fails would send the next lane hunting
  the wrong red.
- **Re-derive at the final commit, twice.** `scripts/rederive.py` at `029e14222` moved
  `evidence/projection/census.json` (explain consumer 83 → 85: docs 11 → 12, records 12 → 13;
  tip-audit 68 → 69: records 29 → 30) because the edited pages and this work log name the two
  tools, and re-read the sabotage wall (`47/47 BITE`, 124.3 s, inputs hash moved). That census
  move red-ed `test_projection_census.py::test_the_doc_quotes_the_consumer_counts_the_census_holds`:
  §6 of `docs/projection-layer-design.md` quotes the five consumer counts and the sum, so the
  same commit pair carries 85 + 82 + 69 + 44 = 280. Confirmed unchanged at `b735a558b`.
- **ADR-0034: a blockquote under the header table, not an edit to Decision item 5.** ADRs here
  annotate in place (`docs/adr/0074` lines 3-9, `0003:77`); the annotation points at
  `docs/testing-and-deployment.md` §1 and says explicitly it does not rewrite the 23 Nov record.
  Note: on this floor `docs/testing-and-deployment.md` §1 still says "Run `make verify-full` on the
  final combined revision" — the page sentence is fixed by the unlanded `verify-full-nightly`
  branch; the pointer is to the page that owns the question.

## 4. Dead ends, with their price

- Believed "re-inserting the TOOLBELT-CARD block passes 15 tests" meant the block had been deleted
  on the floor. Wrong: the deletion is branch-local. ~6 min, signal: `grep -c TOOLBELT-CARD
  docs/harness/HEAD.md` in the worktree = 2 lines (the markers are there) while the shared checkout
  on `lane/capacity-acceptance` shows 0 (that is *that* branch's uncommitted/modified HEAD.md — the
  first HEAD.md I read was the shared checkout's, not the floor's: run every check in the worktree).
- Believed the composition page's "seam check passes" would hold and only the scrub number was
  stale. Wrong: `check --fail-on-seam --base origin/main` exits 1 on `lint-imports`. ~4 min
  (one 240 s-budgeted hopeful run).
- Believed `check_sizes.py --changed <base>` would print a per-file table for doc edits. It prints
  `size: green (vacuous: nothing changed, so nothing was checked)` because no changed path is in a
  size scope: the message's "nothing changed" is about the scoped set, not the diff. ~1 min.

## 5. What I could not find

**Where the four-verb door is supposed to be owned on this floor.** `docs/harness/MAP.md` §"The
four agent verbs" names `make find`, `make lanes CLAIM=`, `make verify-changed`, `make land-gate`,
and HEAD.md's TL;DR tells every lane to run `make verify-changed`; the first-minute door (`make
help`, i.e. the card) names none of the last two. Nothing on the floor says whether the card is
meant to carry them or whether that is the unlanded branch's job. What a tool would have had to
print: a line in `make explain ARGS=--map` or the review verdict naming *which half of the
four-verb contract the floor's door carries* — then item 2 would have had a green floor shape.

**Which `verify-docs` steps were green when the composition paragraph was written.** The sentence
pinned "19" and "169" with no sha and no command, and both are now wrong, so the only honest form
was to re-measure the whole list. A single line `verify-docs: measured at <sha> by <cmd>` printed by
the page's owner would make this class of edit a one-token change instead of a 5-minute re-run of
`harness/tests` (250 s).

## 6. Where I waited

- `uv run pytest harness/tests -q`: 250 s (1089 tests, 1 pre-existing failure). Ran in the background
  while I read files.
- `make scenarios` twice: ~11 s (6.4 s + 6.6 s warm).

## 7. What I would delete, and what I would keep

**Delete:** the undated literals in tracked docs that no rederiver owns — "19 findings", "169
harness tests", "47 cases", "59 targets" — in favour of a sentence that names the command and lets
it print. Every one of them was wrong on the tree within a day of being written (measured: all four
except `169`, which is 1089).

**Keep (even though it looks redundant):** `docs/harness/MAP.md`'s "Today at `9ee33fc8d`" date
stamp. It is the only reason the 108/189 numbers are a labelled snapshot instead of silent drift —
the fix is the label's word "Today", not the numbers, and it is already being re-dated by
`docs-truth-pass3`.

## 8. What I would tell the next lane, in three lines

1. Run every check in the worktree, never the shared checkout: the first `docs/harness/HEAD.md` I
   read was the home directory's source checkout (branch `lane/capacity-acceptance`, card block
   absent) and it inverted item 3's premise.
2. Items 2 and 3 of this brief belong to `lane/harness-router-no-card` (unlanded at `c0ca5ef29`).
   When it lands, add: `test_first_minute` asserts the four MAP.md verb commands by name
   (`make find`, `make lanes CLAIM=`, `make verify-changed BASE=`, `make land-gate`) alongside the
   `make explain ARGS=--map` pointer and `MAX_LINES`; and a marker-absence test —
   `git grep -n -E 'TOOLBELT-CARD:begin|toolbelt_card'` must name only `STATE.md` and
   `evidence/worklogs/`, red-first by re-inserting one line of the old block.
3. `docs/harness/TOOLBELT.md` is 9.6 KB (over the 8 KB read cut, has a TL;DR) and its "measured
   load" table is one night's census — do not re-date it by swapping numbers; the sentence under the
   heading says which command prints today's.

## 9. Honest numbers

- Saved by verifying before editing: ~2 wrong doc edits avoided (`47 → 49` would have been right on
  the count and still stale on the timing 2.1 s vs 6.4 s; `19 → 4` would have been wrong twice over)
  — **evidenced** (measured runs in §2).
- Cost of the two skipped items: the review followups stay open — **unevidenced** (no lane-time
  estimate; the red-first shapes are written in §8).
- Cost of re-measuring `harness/tests`: 250 s wall clock, run in background — **evidenced** (`/tmp`
  log, 1 failed / 1087 passed / 1 skipped).

## 10. Tools I did not use, and why

- `make find` — `not_needed` (the brief named the files; `git grep` answered faster).
- `make explain ARGS=<gate>` — `not_used` (read `make explain ARGS=--map` and the review JSONs).
- `make cost` — `not_run` (no heavy command; `pytest harness/tests` ran in background with `alarm`).
- `make verdict` — `not_run` (doc-only diff; `verify-changed` answered and printed "no python
  changed").
- `make reds` — `not_run` (the brief's checks name `verify-changed`, `static_delta`, `harness-docs`,
  `tip-audit`).
- `make lanes CLAIM=…` — `not_used` (single-lane worktree; no shared-file claim needed).
- `make lane-start LANE=docs-followups-sweep` — `not_run` (lane was dispatched without it; `## LOG`
  written by hand with `stamp: "derived"` rows — the times are from the worktree's git reflog).
- `make card` / `CARD_WRITE=1 make card` — `not_used` (the card row count 11 → 12 is a doc quote, not
  a re-render).
