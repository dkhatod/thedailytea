# lane/p7-night-dispatch-pass2 — work log

**Wall clock:** 2026-12-16 ~18:20-19:10 UTC   **Commands:** ~30   **Guarded seconds:** unknown
**Tip at start:** `1a93ba17d` (lane/p7-night-dispatch)   **Tip at end:** see `git log -1`
**Files touched:** `docs/projection-layer-design.md`, `evidence/projection/census.json`,
`scripts/view.py`, `scripts/tip_stamps.json`, `STATE.md`, this work log
**Claim:** close the two blind-review blockers on `lane/p7-night-dispatch` (stale doc rows;
rebase onto the floor tip) and re-derive every pin at the final commit.

## LOG

Representative rows; stamps observed where a clock was read, null otherwise.

```jsonl
{"t": null, "stamp": "none", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_projection_census.py -q  # at 1a93ba17d", "exit": 1, "why": "BLOCKER 1 reproduced: 3 failed, 7 passed (doc rows vs census.json)"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/p7-night-dispatch-pass2 /tmp/wt-p7b lane/p7-night-dispatch", "exit": 0, "why": "worktree; branch off the lane tip"}
{"t": null, "stamp": "none", "cmd": "git rebase origin/land/final5", "exit": 1, "why": "BLOCKER 2 reproduced: conflict in evidence/projection/census.json"}
{"t": null, "stamp": "none", "cmd": "git checkout --ours evidence/projection/census.json && git -c core.editor=true rebase --continue", "exit": 0, "why": "resolved to floor's census; then conflict in tip_stamps.json + view.py on 2a23c5b78"}
{"t": null, "stamp": "none", "cmd": "git rebase --skip  # twice (2a23c5b78 pins/stamps, 1a93ba17d census re-derive)", "exit": 0, "why": "both derived commits superseded by the re-derive at the rebased tree"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py  # at 652a04f1e, dirty", "exit": 0, "why": "census updated: explain map 18327 -> 18321, tip-audit total 59 -> 60, records 20 -> 21"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_projection_census.py scripts/tests/test_view.py -q", "exit": 0, "why": "green after doc + view pin: 44 passed, 1 skipped (walls baseline needs clean 66/66)"}
{"t": null, "stamp": "none", "cmd": "make walls-refresh  # at clean 9c48de741", "exit": 0, "why": "1 of 4 stale (parity; lane moved explain inputs), green 76 passed in 9.0 s"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py  # at clean 0aec226d9", "exit": 0, "why": "census/EXPECTED/reachable unchanged, report --check green, 0 of 4 walls stale"}
{"t": null, "stamp": "none", "cmd": "uv run pytest [owning set] -q", "exit": 0, "why": "192 passed, 1 skipped (projection census, view trio, trial, explain x5, cli imports, verdict_base, workflow/nightly YAML)"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip  # clean 0aec226d9", "exit": 0, "why": "65/66: only suite receipt stale at 5624084ec; walls all ok, 0 stale"}
```

## 1. Brief premises checked against the tree

- **Blocker 1 red-before:** at `1a93ba17d`, `uv run pytest scripts/tests/test_projection_census.py -q`
  → **3 failed, 7 passed** (`test_the_doc_quotes_the_page_tools_and_baselines_the_census_holds`,
  `::test_the_doc_quotes_the_consumer_counts_the_census_holds`,
  `::test_the_doc_restates_the_counts_it_pins`). Doc quoted explain 83 / records 12 / map 18 327 B,
  tip-audit 59 / records 20, sum 267.
- **Root-fix lane not landed:** `lane/projection-doc-derived` points at `9b6d5adb5` (no commits of
  its own), and `scripts/rederive.py` does not write `docs/projection-layer-design.md`; so the doc
  rows were re-quoted here (the rederive-is-green step alone does not fix the doc).
- **Blocker 2:** merge base was `7d95332c6`; rebase onto `origin/land/final5` (`9b6d5adb5`) conflicted
  in `evidence/projection/census.json` (commit `232973b1c`), then `scripts/tip_stamps.json` +
  `scripts/view.py` (commit `2a23c5b78`); the last commit's census conflict (`1a93ba17d`) was
  skipped. No `STATE.md` conflict occurred on this rebase.
- **"4 walls stale" was 1 wall stale on the actual rebased tree:** the floor's certificates at
  `65f751a61`/`155cdb3d3` already cover its own Makefile/selftest moves; this lane's
  `scripts/explain_gates.py` edit stale only `parity` (1 of 40 inputs). `make walls-refresh` re-read
  parity alone (76 passed, 9.0 s).
- **Check count:** 67 checks on a dirty tree, **66 on a clean tree** — the clean tip-audit page is
  the pinned 66-check shape (`test_view.py` skips when the page is not `66/66`).

## 2. Doc rows before -> after (census at the rebased tip, then at this work log)

- §2 explain measured bytes: `378 B default / 18 327 B map / 1 337 B one gate` →
  `378 B default / 18 321 B map / 1 337 B one gate`.
- §6 explain row: 83 / 40 / 11 / 20 / 12 → **85 / 40 / 11 / 20 / 14** (84 / 13 after the
  rebased re-derive, +1 record for this work log).
- §6 tip-audit row: 59 / 25 / 3 / 11 / 20 → **61 / 25 / 3 / 11 / 22** (60 / 21, +1 record for
  this work log).
- §6 consumer sum: `83 + 82 + 59 + 43 = 267 file mentions.` →
  `85 + 82 + 61 + 43 = 271 file mentions.`
- §7 baseline explain: `378 B / 18 327 B` → `378 B / 18 321 B`.
- §8 build sketch: `378 B + --map 18 327 B` → `378 B + --map 18 321 B`.
- `scripts/view.py`: `full_budget_bytes=18327` → `full_budget_bytes=18321`.

## 3. Dead ends and costs

- `timeout` is not on this machine (`/bin/bash: timeout: command not found`) — ran pytest directly
  with the tool's own timeout.
- Rebase `rerere` had a cached "previous resolution" for the census conflict that kept the branch's
  numbers; explicit `git checkout --ours` + re-derive at the rebased tree was the safe path.
- `make land-suite` (~10 min) is required for the 66th check (`suite green at this tree`): the floor
  receipt at `5624084ec` predates every lane edit, so tip-audit is 65/66 until re-run at this tree.

## 4. Three lines for the next lane

- `rederive.py` does not re-quote `docs/projection-layer-design.md`; every tree move that touches a
  consumer or a byte baseline needs the doc edited by hand until `lane/projection-doc-derived` lands.
- Work logs and `STATE.md` are consumer records for the census: any worklog that names a page tool
  moves `records`/`total` and the doc's §6 row and sum must be re-quoted after writing it.
- Run the owning test set, not just `verify-changed`: its impact selection does not include
  `test_projection_census.py` for a doc-only change.

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed
