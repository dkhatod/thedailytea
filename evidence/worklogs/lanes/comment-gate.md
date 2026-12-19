# comment-gate — work log

**Wall clock:** 2026-12-17T01:02:53-05:00 → 2026-12-17T02:05:00-05:00 (~62 min, start stamped late)
**Commands:** 68 recorded here; the receipts in the lake carry the rest   **Guarded seconds:** unknown
**Tip at start:** 8ed86c438 (origin/land/final5)   **Tip at end:** 124f73cb0
**Files touched:** 30 (the diff 8ed86c438..124f73cb0: 22 code, doc or state, 8 pin/receipt/generated tables)

## LOG

```jsonl
{"t": "2026-12-17T01:02:53-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/comment-gate /tmp/wt-cg origin/land/final5", "exit": 0, "why": "worktree from the integration ref the brief named, after a fetch"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py --report", "exit": 0, "why": "measure the baseline before choosing a pin: backend 10202 · scripts 3996 · harness 2390 · evidence 33 · frontend 6234 · other 471 (2.2 s)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_check_comments.py -q", "exit": 0, "why": "19 tests on a scratch tree, 0.39 s"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/sabotage.py --only comments-changed-unmarked", "exit": 0, "why": "1/1 BITE: red names scripts/verify_tally.py:29, the mutation restores byte-identical"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/verify_changed.py --base 8ed86c438", "exit": 1, "why": "static caught my own eight prose comments; then svelte-check, the suite and the pins"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_stamps.py --refresh", "exit": 0, "why": "two refresh passes: 183 s then 189 s; the second read all four walls green"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_audit.py --require-tip", "exit": 1, "why": "70/71 pass, 1 red = the suite receipt (the lander's), 0 of 4 walls stale, tree clean"}
```

## 1. Where I started, and why there

`git coworktree add -b lane/comment-gate /tmp/wt-cg origin/land/final5` after a fetch (3.9 s, shared
blocks). Then `scripts/check_sizes.py` and `scripts/explain_gates.py` read as the wiring template,
because the brief names `check_sizes` as the registration map to follow — and it is: `selftest.toml`
`[[excluded]]`, `explain_gates.GATES`, `reachable_pins.json`, `sabotage_catalogue`, `rederive.py`.

The brief's measured baseline is stale by a day and by its own counting rule: it counted every `#`
comment (18 251 Python), the gate counts **unmarked** ones (pragmas and `# why:` markers excluded),
and it was taken at an earlier tip. Mine, at `8ed86c438`: **backend 10 202 · scripts 3 996 · harness
2 390 · evidence 33 · frontend 6 234 · other 471 = 23 326**. That is the pin this lane commits.

## 2. The recon that paid, and the recon that did not

Paid: `uv run pytest scripts/tests/test_tool_inventory.py scripts/tests/test_explain_targets.py`
named the missing `explain_gates` row in 2.4 s; `scripts/reachable.py --check` named the live pin
303→304 in 1.6 s; `harness/selftest.toml` needed a family row, not an instrument; the two ERA001
findings (`ruff check . --select ERA,TD,FIX`) were tuple-shape legends, deleted in one edit; the
`tip-audit` check count moved 70→71 because `tip_audit.anchors` adds one check per catalogue entry
— found by reading `tip_audit.py` after the page said `70/71`, before a test did.

Did not pay: reading `evidence/projection/census.py` as if its line budget had slack (it sat at
929/929; any row reds `check_sizes --changed`); reading `harness/selftest.toml` by line number
(a test pins `toml_lines[653]`, so the new block went to the end of the file, not the `[[excluded]]`
section); `grep`ing the Makefile for a target name instead of `make explain`.

## 3. Decisions, and what decided them

- **One pin file, six rows** (`scripts/comment_pins.json`): a sweep edits one row, so two sweeps in
  different areas never touch the same bytes; asked by the brief and the answer is the JSON shape.
- **Exit rule, because the brief's two sentences disagree.** "Exit 1 on an unmarked comment" would
  red the tree the ratchet lands on. Resolution: whole tree compares counts against the pins (red
  only above a pin, which at pin 0 is any unmarked comment); `--changed BASE` reds any unmarked
  comment on a line the change added and names `file:line`. Cost to reverse: one branch in `main`.
- **The marker needs the middle dot** `·` (U+00B7): `why: <reason> · <owner or ADR>`. Without a
  separator the owner is guessed from prose, which is the defect the marker exists to stop.
- **`harness.core.proc.run` instead of `subprocess`** in both the script and its test: the brief
  said "stdlib only", the house rule (`test_primitive_duplication.py`) forbids a raw runner under
  `scripts/`. `proc` is in-repo, not a dependency; the brief's premise lost to the gate.
- **`CLASSES` split out of `census.py`** (`evidence/projection/census_classes.py`, 163 lines) when
  the new row pushed it from 929/929 to 933: a real split, not a compressed row; `census.py` fell
  to 780 and its budget went down to 780.
- **The gate's own eight comments deleted** — the changed form reddened on `check_comments.py`
  itself on the first `verify-changed` run. That is the gate working, and the reason the `scripts`
  pin is 3 988 and not 3 996.
- **The byte-baseline note became a docstring paragraph** when a one-number edit to its first
  line made the changed form red: 15 comment lines moved into `census.py`'s docstring, and the
  `evidence` pin went 29 → 15. A comment you *edit* is a line you added.
- **Order in `verify-static-changed`**: `check_sizes` before `check_comments`, because the sabotage
  entry `verify-static-changed-target` pads a file with 690 `# sabotage pad` lines and expects the
  size gate's `over budget`; with the comment gate first it reddened for the wrong reason
  (`WRONG REASON` on the wall, measured).

## 4. Dead ends, with their price

- **`--changed HEAD` on an untracked file** looked like it missed seven comments; it had not — the
  file was already committed at the `wip`, so only the edited line was new. One minute.
- **The whole-suite fallback in `verify-changed`** (1 453 s): the new `census_classes.py` had no
  static importer, so impact could not attribute it and ran `verify-fast`. Fixed by declaring the
  edge in `harness/harness.toml [[visibility.data_edges]]` (2 tests: `test_projection_census.py`,
  `test_view.py`). The price of not knowing: one suite run.
- **Three walls red at the first `walls-refresh`** (189 s): `doc-citation-symbol` BASELINE RED (two
  citations still said `census.py::CLASSES`), `verify-static-changed-target` WRONG REASON (above),
  and parity red on an undescribed `# pyrefly: ignore[missing-import]` under `evidence/`. Fixed,
  then a second refresh (189 s) read all four green.
- **`tip-audit` suite receipt**: left red on purpose — the brief says the lander runs `land-suite`.

## 5. What I could not find

Nothing printed the set of pins a new `scripts/*.py` gate owes; `scripts/rederive.py` derives census
/ EXPECTED / reachable / report / stamps, but the `explain_gates` row, the `selftest.toml` family
row, the `explain_provenance` row, the `pyrefly_suppressions` row and the `harness.toml` data edge
each surface only as one test red at a time. A `make what-does-a-new-script-owe <path>` over the
five registries' own readers would have saved three reds and the fallback run.

## 6. Where I waited

`make sabotage` 120–127 s ×2 (the first two refreshes) · `make parameter-proofs` 50–70 s ×2 ·
`verify-changed` selected 33 files, 217 s once (the first run's 1 453 s was the fallback) ·
`pytest scripts/tests/test_projection_census.py scripts/tests/test_view.py` 77 s.

## 7. What I would delete, and what I would keep

Delete: the 690 `# sabotage pad` comment lines the size wall writes (a comment gate ordered before
the size gate turns a size bite into a comment bite — the wall row should pad with code).
Keep: `check_comments.py`'s pragma allow-list as regexes in the docstring — every other document
points at it instead of keeping a second copy.

## 8. What I would tell the next lane, in three lines

1. **The sweep plan, in order, at the pins this lane lands:** `backend` (10 201) → `scripts` (3 988) → `harness` (2 389) →
   `evidence`/`other` (486) → `frontend` (6 234, **paused by owner**; the gate covers it anyway).
   Each sweep deletes comments in its area and runs
   `uv run python scripts/check_comments.py --write --area <area>`; `--write` refuses a raise, and
   the other five rows are not touched. A sweep that deletes a comment an honest constraint needs
   keeps it and writes `# why: <reason> · <owner or ADR>` (frontend `// why: ...`).
2. Before touching `evidence/projection/census.py`, know it is at its budget: put the `CLASSES` row
   in `census_classes.py`; after any new `scripts/*.py`, run `uv run python scripts/rederive.py`
   twice (commit, derive, commit) and read `tip_audit.py`'s check count before a test reads it.
3. `verify-static-changed` reds on the *branch's* added lines, not the working tree: a comment you
   committed an hour ago still counts. Delete it or mark it.

## 9. Honest numbers

- `evidenced`: baseline counts (`check_comments.py --report`, 2.2 s); 19 owning tests (0.39 s);
  5 mutation red-proofs (each red, script restored byte-identical by `cmp`); sabotage
  `comments-changed-unmarked` BITE (0.3 s) and the full wall 48/48 (125.5 s); `tip-audit`
  70/71 at `df5e81f6a`; `static_delta --base 1084f1eaa` 0 new / 0 pre-existing; `check_sizes
  --changed 8ed86c438` 0 over budget, 1 named debt (`census.py` 780 over the 700 ceiling, budget
  lowered 929→780); `walls-refresh` 183 s + 189 s.
- `unevidenced`: the 1 453 s fallback would have been ~217 s had the data edge been declared first
  (it was 217 s on the selected run); a frontend sweep's wall-clock is unmeasured (paused).

## 10. Tools I did not use, and why

- `make find` — not_used (the brief named the files: `check_sizes.py`, `explain_gates.py`).
- `make explain` — not_used for lookup (`make explain ARGS=check-comments` was run to verify the new
  row renders).
- `make cost` — not_run (no pytest selection was close to the machine's cap).
- `make verdict` / `make reds` — not_run (base reds were named by the base's own merge message:
  `lint-imports flow->styles`).
- `make lanes CLAIM=` — not_used (single-lane worktree off `origin/land/final5`).
- `make land-suite` — not_run by rule: the suite receipt red is the lander's.
