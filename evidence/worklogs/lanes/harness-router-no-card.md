# harness-router-no-card — work log

**Wall clock:** 2026-12-16T21:44:00-05:00 → 2026-12-16T22:30:00-05:00 (~46 min)   **Commands:** 16   **Guarded seconds:** ~358 wall s (walls refresh 181.9 s, tip-audit 5 × ~1 s, verify-changed cut at 600 s)
**Tip at start:** 8abaa7ce6   **Tip at end:** 8d1fc6aa4   **Files touched:** 33 (most derived)

## LOG

```jsonl
{"t": "2026-12-16T22:06:11-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/harness-router-no-card /tmp/wt-hrnc origin/land/final5", "exit": 0, "why": "worktree"}
{"t": null, "stamp": "none", "cmd": "make help", "exit": 2, "why": "read"}
{"t": null, "stamp": "none", "cmd": "make help", "exit": 0, "why": "prove"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_tool_inventory.py scripts/tests/test_explain_targets.py scripts/tests/test_explain_provenance.py scripts/tests/test_explain.py scripts/tests/test_static_argv_parity.py scripts/tests/test_reader_floor.py -q", "exit": 0, "why": "owning tests"}
{"t": null, "stamp": "none", "cmd": "uv run python evidence/projection/census.py", "exit": 2, "why": "red"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "pins"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=8abaa7ce6", "exit": null, "why": "killed at 600 s: deletion fallback -> verify-fast, refused by HEAD rule"}
{"t": null, "stamp": "none", "cmd": "make check-sizes-changed BASE=8abaa7ce6", "exit": 0, "why": "gate"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 8abaa7ce6", "exit": 1, "why": "red: ruff E501 in census.py"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 8abaa7ce6", "exit": 0, "why": "green after comment wrap"}
{"t": null, "stamp": "none", "cmd": "make harness-docs", "exit": 0, "why": "gate"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "walls re-read: 4/4 green, 181.9 s"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 1, "why": "63/64, only suite receipt stale"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_view.py scripts/tests/test_projection_census.py -q", "exit": 0, "why": "owning tests"}
```

## 1. Where I started, and why there
Started at `origin/land/final5` = `8abaa7ce6` in `/tmp/wt-hrnc` on `lane/harness-router-no-card`
(the brief said `480625e49` or later; the branch tip is 11 commits later and its last commit is the
land-suite landing). Read `docs/harness/HEAD.md`, the brief, and `git grep` for the card's four
names before editing. The brief premise was correct on every file except that `harness-local/` is
gitignored (the brief's worklog path lands in tracked `evidence/worklogs/lanes/`, so I wrote there
and `make lane-start` created it).

## 2. The recon that paid, and the recon that did not
Paid: `git grep -n -E 'toolbelt_card|TOOLBELT-CARD|make card|make help'` found every call site in
one pass (Makefile 4 × `CARD_CHECK`, selftest/parameter-proofs rows, sabotage catalogue entry,
trial reporter tool list, 5 docs). `uv run python scripts/verify_changed.py --base 8abaa7ce6 --plan`
(1 command) explained why `make verify-changed` could not scope: a deleted module falls back to
verify-fast. `grep` over `Provenance` found `question` had 12 rows and `call` 11, both card-only.
Did not pay: running `make help` while backticks were unescaped in the Makefile recipe caused the
shell to execute `make find TERM=<thing>` and dump 19 KB of explain output (one command, seconds);
`make verify-changed` then spent 600 s on the forbidden fallback before being cut. `make tip-audit`
showed 5 reds (4 stale walls + suite receipt) and cost seconds; the wall refresh was the only way
to separate mine from the unavoidable suite receipt.

## 3. Decisions, and what decided them
- **Delete both `question` and `call` from `Provenance`, not only `question`.** `git grep` showed
  their only readers were `toolbelt_card.py` and its sabotage row; `question` alone would leave a
  dead `call` field and the `question=` rows would be unreachable. Reversal: restore 23 lines.
- **Static six-line `make help` uses the four agent verbs from `MAP.md`** (find, lanes,
  verify-changed, land-gate) plus `make explain ARGS=--map` and `docs/harness/README.md`; evidence
  was `MAP.md` §"The four agent verbs" and the brief's "5–6 line echo". Reversal: one recipe block.
- **Keep `test_first_minute` but remove the card assertions**: new ceiling `MAX_LINES = 6`, local
  `_resolves`, same rc-0/resolving/≥3/pointer facts. Reversal: restore test file from base.
- **Remove the card proof and its `parameter_proofs.toml` row and disable the sabotage card-currency
  entry** because each targeted code that no longer exists; the 42 remaining guards all bit (99.9 s).
- **Re-pin `scripts/view.py`'s census full budget 18 327 → 18 321 B and tip-audit checks 66 → 64**
  because deleting the card shrank the explain map and two manifest rows; the page bytes stayed
  413 B (first line length unchanged), verified by `test_projection_census` + `test_view`.
- **Update `docs/projection-layer-design.md` instead of exempting it**: `test_projection_census`
  pins every count and module row; a census + doc edit is the only honest path (9 failures → 10
  passed).

## 4. Dead ends, with their price
- Believed `make verify-changed BASE=8abaa7ce6` would scope this lane. Price: 600 s killed; the
  plan command printed `deletion: scripts/tests/test_toolbelt_card.py, scripts/toolbelt_card.py is
  gone and no import statement names it... the gate runs the whole suite instead`. Signal: `--plan`.
- Believed editing `docs/projection-layer-design.md` was optional. Price ~15 min of iterative
  census/red-test cycles; signal: `test_the_committed_census_is_what_the_script_prints_now` and
  `test_the_doc_quotes_*` named each drifted number.
- Believed `make tip-audit --require-tip` could be green in-lane. Price: suite receipt
  `evidence/suite_green.json` is read at `197a98ec5` and only `make land-suite` (whole `scripts/tests`,
  ~452 s) re-signs it; HEAD forbids `verify-fast`/`verify-full` in a lane, so it stays the lander's
  row. Walls themselves are green at `aba969499` and re-read after the final doc move.

## 5. What I could not find
No one-command answer to "which tests own a change that deletes a module?" — `verify-changed --plan`
refuses by design and names `make verify-fast`, which a lane may not run. What would have stopped
the search: a scoped-deletion rung that attributes a deleted leaf module to the tests whose imports
or `grep` name it, or a `--plan` flag that lists candidate owners for deletions. Also could not find
a generator that updates `docs/projection-layer-design.md` from `census.json`; every count is
hand-copied and pinned by 8 tests, so a census edit costs ~3 test/derive cycles.

## 6. Where I waited
- `make verify-changed BASE=8abaa7ce6`: 600 s wall until the tool timeout killed the forbidden
  full-suite fallback (no result).
- `uv run python scripts/rederive.py` at the clean tip: 181.9 s measured for the four walls
  (sabotage 99.9 s, parameter-proofs 55.8 s, scenarios 6.3 s, parity 13.0 s), all green.
- `uv run pytest scripts/tests/test_view.py scripts/tests/test_tip_*`: 109.7 s (104 passed, 1 skip
  dirty-tree). `make harness-docs`: 3 s, 38 MB peak.

## 7. What I would delete, and what I would keep
Delete the generated toolbelt card: 326 lines of renderer + its test, 4 Makefile call sites, a
generated block inside the most-read law page, and 23 dataclass fields that only it read — a third
router that duplicated the README's question router. Keep `test_first_minute`: it guards the door
a cold export actually meets (rc 0, resolving commands, line cap), a fact no linter sees.

## 8. What I would tell the next lane, in three lines
1. Any lane that deletes a Python module cannot use `make verify-changed` — run
   `uv run python scripts/verify_changed.py --base <sha> --plan` first, and expect the forbidden
   `make verify-fast` fallback; instead run the owning tests, `static_delta`, `check-sizes-changed`.
2. After touching `docs/projection-layer-design.md` or any census input, run `scripts/rederive.py`
   on a clean tree; if tip-audit says a wall is STALE, `make walls-refresh` re-reads only it
   (~182 s for all four) and commit `scripts/tip_stamps.json`.
3. `make help` escapes its backticks in the Makefile (`\``) or the shell executes the commands it
   prints; `make tip-audit` at the final commit still reds on the lander's suite receipt only.

## 9. Honest numbers
- Deleted: 2 files / 326 lines (`toolbelt_card.py` 202, `test_toolbelt_card.py` 124), 4 `CARD_CHECK`
  call sites incl. the variable, 1 Makefile `card` target + 34 comment lines, 17-line HEAD block,
  23 dataclass fields + 12-question/11-call row lines, 1 non-gate row, 2 selftest/proof rows,
  1 sabotage entry, 1 trial tool row, 5 doc claims. Net diff: 33 files, +207 / −849. — evidenced
- `make help`: 6 lines, rc 0, 5 commands resolve under `make -n`, test `test_first_minute` passes. — evidenced
- `explain`: 110 targets (was 111), 45 gates, 35 with entry, 3 aliases, 72 declared non-gate, 0
  unclassified; `--list` has no `card` row. — evidenced (`uv run python scripts/explain.py`)
- `docs/harness/README.md`: 3 694 B (under the 8 192 B cut); `make harness-docs` 14 under / 12 over
  with TL;DR, exit 0. — evidenced
- `static_delta --base 8abaa7ce6`: new 0, pre-existing 0, PASS (after wrapping one E501). — evidenced
- `check_sizes --changed 8abaa7ce6`: 15 files, 0 over budget, 1 over ceiling (census.py debt,
  named not grown: 926/929). — evidenced
- Walls: sabotage 42/42, parameter-proofs 16/16, scenarios 49 cases, parity 76 passed; all green at
  `aba969499` and tip-audit 63/64 (suite receipt stale, 1 red) at `8d1fc6aa4`. — evidenced
- Cost of not scoping verify-changed: ~10 min of one command's wall time, unevidenced as saved. —
  unevidenced (no receipt: run was killed)

## 10. Tools I did not use, and why
- `make find TERM=…` — not_used: `git grep` over the card names answered the whole inventory in one
  call before any fix.
- `make explain ARGS=…` — not_used while editing; read `scripts/explain_*.py` directly because the
  edit was to their tables; ran `explain.py --list` after the edit to re-derive counts.
- `make cost CMD=…` — not_used: every probe was a test subset or a wall refresh whose measured
  seconds are in `tip_stamps.json`.
- `make verdict` — not_used: nothing red outside this lane; `make reds` showed no red not fixed or
  accepted.
- `make lanes CLAIM=…` — not_used: new worktree on a fresh branch, no sibling lane on these files.
