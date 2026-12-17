# docs-followups-sweep-pass2 — work log

Lane `lane/docs-followups-sweep-pass2` off `lane/docs-followups-sweep` @ `e540e3c27` (the lane branch
is **not** in `origin/land/final5`: `git branch -a --contains e540e3c27` names only that branch, so
the base is the lane branch, not the floor). Worktree `/tmp/wt-dfs2`
(`git coworktree add -b lane/docs-followups-sweep-pass2 /tmp/wt-dfs2 lane/docs-followups-sweep`).
Reviewed: `reviews/docs-followups-sweep.json` — 1 blocker + 4 followups. This pass closes the
**blocker** and followups **1** (TOOLBELT locator/date) and **2** (worklog truths); followup 3
(trial-merge conflicts, 4 derived/state files) is the lander's, and the two skipped items of the
previous brief premise the unlanded `lane/harness-router-no-card`.

## LOG

```jsonl
{"t": "~00:02", "stamp": "derived", "why": "lane start"}
{"t": "~00:04", "stamp": "derived", "cmd": "uv run harness/bin/harness.py scrub", "exit": 1, "why": "reproduce the blocker: 7 findings, the 7th is this lane's own worklog line 177"}
{"t": "~00:08", "stamp": "derived", "cmd": "make explain ARGS=--map", "exit": 0, "why": "locate the census line: line 80 of 93, last line is the NOT YET AUDITED row"}
{"t": "~00:09", "stamp": "derived", "cmd": "git diff --name-only c0ca5ef29..e540e3c27", "exit": 0, "why": "Files touched on the previous lane: 9 paths, not 11"}
{"t": "~00:10", "stamp": "derived", "cmd": "git diff --name-only origin/land/final5...lane/legacy-composer-s2-backend -- docs/composition-engine-operating.md", "exit": 0, "why": "two upstream branches touch the page, at lines 159 and 156"}
{"t": "00:12", "stamp": "observed", "cmd": "git commit (75879ec47)", "exit": 0, "why": "the blocker and followups 1-2: home path out, LOG exit 0 -> 1, TOOLBELT locator and date"}
{"t": "~00:13", "stamp": "derived", "cmd": "uv run harness/bin/harness.py scrub", "exit": 1, "why": "6 findings, the same six lines that exist unchanged at c0ca5ef29"}
{"t": "~00:13", "stamp": "derived", "cmd": "make harness-docs", "exit": 0, "why": "26 old paths stay deleted · 14 pages under the 8192 B read cut · 12 over with a TL;DR"}
{"t": "~00:15", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_harness_docs.py scripts/tests/test_check_doc_headings.py scripts/tests/test_projection_census.py scripts/tests/test_view.py -q", "exit": 0, "why": "73 passed, 1 skipped (test_view declines on a dirty tree), 144.4 s"}
{"t": "~00:16", "stamp": "derived", "cmd": "uv run python scripts/static_delta.py --base e540e3c27", "exit": 0, "why": "PASS: new 0, pre-existing 0"}
{"t": "~00:16", "stamp": "derived", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base e540e3c27", "exit": 0, "why": "no seam touches detected"}
{"t": "~00:16", "stamp": "derived", "cmd": "uv run python scripts/check_sizes.py --changed e540e3c27", "exit": 0, "why": "vacuous green: no .py or .svelte in the diff"}
{"t": "~00:17", "stamp": "derived", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "every pin matches this tree; census unchanged, 95 in the universe"}
{"t": "~00:18", "stamp": "derived", "cmd": "make verify-changed BASE=e540e3c27", "exit": 0, "why": "0 python changed, static stage 16.5 s"}
{"t": "~00:20", "stamp": "derived", "cmd": "harness/devx/worklog_lint.py", "exit": 1, "why": "both lane logs of this sweep are clean; 26 other tracked logs red, pre-existing"}
```

**Wall clock:** 00:02 → 00:52 (~50 min)   **Commands:** 30+   **Guarded seconds:** 205.7 s (the
sabotage wall re-read by `rederive.py`; receipt above, not a hand-run)
**Tip at start:** e540e3c27   **Tip at end:** the commit that carries this work log (its parent is
`03825968f`, where every check in §11 was run; the commit adds worklog text only)   **Files touched:**
6 tracked-in-diff (2 docs pushed to a third — `docs/projection-layer-design.md` §6 moved with the
census — plus worklog, `STATE.md`, `evidence/projection/census.json`, `scripts/tip_stamps.json`)

## 1. Where I started, and why there

At the review's blocker sentence, re-measured before editing: `uv run harness/bin/harness.py scrub` at
`e540e3c27` printed **7** findings, the 7th at
`evidence/worklogs/lanes/docs-followups-sweep.md:177` — the previous lane's own §8 line quoting a
home path. The doc sentence it contradicts is
`docs/composition-engine-operating.md:220-226`, which claims 6, measured at `c0ca5ef29`. Both halves
of the blocker were true: the count and the `"exit": 0` LOG row.

## 2. The recon that paid, and the recon that did not

Paid (each decided an edit):

- `uv run harness/bin/harness.py scrub` before and after: 7 findings → **6** findings, exit 1, the
  same six lines (same file, same line number, same text) that exist at `c0ca5ef29`:
  `arm-b1.md:23`, `land-suite-parallel.md:37`, `land-suite-parallel.md:91`, `scripts-roles.md:4`,
  `test-value-queue.md:111`, `scripts/tests/test_arm_trace.py:75`. Verified at the base one by one
  with `git show c0ca5ef29:<file> | sed -n '<line>p'` — so the doc sentence's *content* stands and
  only its "measured at" sha is older than the tip.
- `make explain ARGS=--map` → **93** lines, the census line is **line 80**
  (`# 45 gates catalogued; 111 make targets · 35 with an entry · 3 alias · 73 declared non-gate · 0
  unclassified`), the last line is `#   law-check` under `# NOT YET AUDITED (1)`. The quoted
  numbers are right at this tip; the locator was not. The direct
  `uv run python scripts/explain.py --map` prints 92 lines (no make echo), so a line number in a doc
  would drift with the invocation — the edit names the `# NN gates catalogued; …` line instead and
  puts no line number in the tracked page.
- `git show -s --format='%ad' 1084f1eaa 688f938f4` → both **14 Dec 2026** (11:47 and 13:17), so the
  snapshot's "15 December 2026" label was a day late; `git log -S` confirmed the table came in with
  `688f938f4` and the base is `1084f1eaa`.
- `git diff --name-only c0ca5ef29..e540e3c27` → **9** paths (5 docs + `STATE.md` + worklog +
  `census.json` + `tip_stamps.json`), not the header's 11.
- `git diff --name-only origin/land/final5...lane/legacy-composer-s2-backend -- docs/composition-engine-operating.md`
  → the branch **does** touch the page (hunk `@@ -159 +159 @@`); only its `-pass2` twin was named in
  the worklog's §2. Both hunks are one editorial region, disjoint from the 220-222 edit.

Did not pay:

- `make log-lint ARGS=--summary` → "measured nothing: no §10 rows in any log" (exit 2, the summary
  reads a corpus no log has rows for); the plain `harness/devx/worklog_lint.py` answered in 1 s.
  Price: one wasted 1 s call, no fix (out of scope).
- `uv run pytest … test_view.py` on a **dirty** tree: `test_view` skips itself ("tree is dirty or a
  wall certificate is stale"), so the first run proves nothing about views. Price: 144 s spent, one
  re-run needed on the clean tip.

## 3. The edits, each with its evidence

- **Blocker, half one:** `evidence/worklogs/lanes/docs-followups-sweep.md:177` reworded to "the home
  directory's source checkout" — no literal path, meaning kept, and the worklog line numbers around
  it unchanged.
- **Blocker, half two:** the LOG row for `uv run harness/bin/harness.py scrub` `"exit": 0` → **1**
  (scrub exits 1 whenever findings are present, measured above), with the reason string naming 6
  findings.
- **Followup 1:** `docs/harness/TOOLBELT.md:12-17` — "its last line printed" → "that command prints
  the gate table, and its `# NN gates catalogued; …` census line read …"; the snapshot date 15 → **14
  December 2026**. The numbers 111/35/3/73/0 and the sha `c0ca5ef29` stay.
- **Followup 2:** the worklog header — `Tip at end: b735a558b` → **`e540e3c27`**, `Files touched: 11`
  → **9** (5 docs + STATE.md + worklog + census.json + tip_stamps.json); §2 now names **both**
  `legacy-composer-s2-backend` (line 159) and `-pass2` (line 156).

## 4. The doc sentence at the final tip

`docs/composition-engine-operating.md:220-226` is **left as written**: re-measured at the final
commit, `scrub` prints the same six findings, all in `evidence/worklogs/lanes/` and
`scripts/tests/test_arm_trace.py` — so "prints 6 home-path findings" is true at the final tip as
well as at `c0ca5ef29`. This pass adds no home path anywhere: its own work log names the home
directory in words, and `grep -n` over the two files it edits finds none.

## 5. One trap for the next lane

`evidence/projection/census.py::consumers` runs `git grep -l -E <needle>` over the **tracked** tree
and buckets every hit: a file under `evidence/` is a **record** consumer. So a new lane worklog that
names a page tool's needle moves that tool's record count, `evidence/projection/census.json`, the
`docs/projection-layer-design.md` §6 rows and the pinned sum — and `test_projection_census` goes red
until the §6 table is re-quoted. This pass's own work log is such a consumer **twice** — it logs the
`tip-audit` target and quotes the direct `scripts/explain.py` invocation — so explain's records moved
13 → **14** (85 → **86**) and tip-audit's 30 → **31** (69 → **70**), sum 280 → **282**; the census and
§6 moved with them in `563d83d8e`, the commit after the worklog's. `STATE.md` sits in the **docs**
bucket (a root `*.md` outside `evidence/`), so a rewrite of it that dropped `explain_gates.py` or
`tip-audit` would quietly shrink those legs — this pass kept both. Re-derive **after** the worklog is
committed, never before.

## 6. Where I waited

- `uv run pytest scripts/tests/…` (4 files): 144.4 s, the longest single step; run beside
  `make harness-docs` (4 s) and the static trio. Re-run at the clean tip: 136.3 s.
- `make verify-changed BASE=e540e3c27`: 16.5 s on the first pass (0 python changed — the static
  stage is the answer), **162.9 s** at the final tip once `census.json` selected 2 declared tests.
- `uv run python scripts/rederive.py` at the clean tip: 205.7 s — the sabotage wall was the one wall
  whose inputs moved, so it re-read all 47 guards.
- `make harness-docs` waited on nothing; the memguard receipt read exit 0, peak 40 MB of 2048 MB.

## 7. What I could not find

- No mechanical guard for "the worklog header's tip equals the branch tip" or "Files touched equals
  `git diff --name-only`" — both were wrong in a merged lane's log and only a reviewer caught them.
  `harness/devx/worklog_lint.py` checks shape (LOG block, §10 rows), not facts. Not built: a lint
  that reads `git` at HEAD is a new rule with its own owner.
- The worklog's "Wall clock … → 23:15 (~34 min)" line is not flagged by the review and I did not
  re-open it: it reads as when the header was written, and the last commit is 23:27 (12 min later).
  Left as written; flagged here rather than silently "fixed" to a number I did not measure.

## 8. What I would tell the next lane, in three lines

1. `scrub` counts *tracked* files: a worklog you commit is scanned the moment it is in the index, and
   the six findings the doc sentence names are pre-existing — do not "fix" them in a docs lane.
2. A new file under `evidence/` that names one of the four page tools adds a **record consumer**;
   run `uv run python scripts/rederive.py` after the worklog commit and quote the moved §6 rows.
   `STATE.md` is a **docs** consumer — keep the needles it already names if you rewrite it.
3. `test_view` skips itself on a dirty tree — run it on the clean tip or it proves nothing.

## 9. Honest numbers

- Blocked finding removed: 7 → **6** scrub findings (exit 1 both sides), **evidenced** (command in
  §2, at `e540e3c27` and at the tip).
- Wrong quotes corrected: 4 (**exit 0→1**, **tip sha**, **files touched 11→9**, **TOOLBELT locator +
  date**), **evidenced** by the commands in §2.
- Skipped: the whole 4-file lander conflict (followup 3) — not mine, **unevidenced** cost (a re-derive
  plus a fresh suite receipt at the rebased floor).

## 11. Final checks, measured at `03825968f` (tree clean)

- `uv run harness/bin/harness.py scrub` → **6 finding(s)**, exit **1**: `arm-b1.md:23`,
  `land-suite-parallel.md:37`, `land-suite-parallel.md:91`, `scripts-roles.md:4`,
  `test-value-queue.md:111`, `scripts/tests/test_arm_trace.py:75` — the six the composition page
  names at `c0ca5ef29`, unchanged.
- `make harness-docs` → exit 0: 26 old paths stay deleted · 14 pages under the 8192 B read cut · 12
  over with a TL;DR.
- Owning doc tests (`test_harness_docs`, `test_check_doc_headings`, `test_projection_census`,
  `test_view`) → **73 passed, 1 skipped**, 136.3 s. The skip is `test_view.py:123` — the walls page
  is red on the stale suite receipt, so there is no clean baseline to compare (the lander's red).
  `test_projection_census` alone: 10 passed, 5.0 s.
- `make verify-changed BASE=e540e3c27` → **green**: static 13.2 s + tests 147.0 s = 162.9 s, 1
  changed file selected by declaration (`evidence/projection/census.json`), 2 declared tests
  (`test_projection_census`, `test_view`).
- `uv run python scripts/static_delta.py --base e540e3c27` → PASS (new 0, pre-existing 0);
  `check_sizes --changed e540e3c27` → green, vacuous (no `.py`/`.svelte`); seam `--base e540e3c27` →
  no seam touches detected.
- `uv run python scripts/rederive.py` → every pin matches this tree; census 95 in the universe;
  consumers explain **86** (records 14) and tip-audit **70** (records 31); walls: sabotage re-read at
  `563d83d8e` (**47/47 BITE**, 205.7 s), parameter-proofs / scenarios / parity kept at `34bae5cbd`.
- `make tip-audit ARGS=--require-tip` → **69/70**, 1 red, **0 of 4 walls STALE**, tree clean. The red
  is `evidence/suite_green.json` stale at `612400df7a68` — the lander's; `make land-suite` is
  forbidden in a lane by the brief.
- `harness/devx/worklog_lint.py` → both logs of this sweep clean (the other 26 tracked logs red, §10
  34 red, both pre-existing).

## 10. Tools I did not use, and why

- `make find` — `not_needed` (the brief named the files; `git grep` answered faster).
- `make explain ARGS=<gate>` — `not_used` (read `make explain ARGS=--map` for the census line).
- `make cost` — `not_run` (no heavy command; the longest was a 144 s pytest run).
- `make verdict` — `not_run` (doc-only diff; `verify-changed` printed "no python changed").
- `make reds` — `not_run` (the brief's checks named `verify-changed`, `static_delta`,
  `harness-docs`, the walls audit).
- `make lanes CLAIM=…` — `not_used` (single-lane worktree).
- `make land-suite` — `not_run` (the brief forbids it: the suite receipt is the lander's).
