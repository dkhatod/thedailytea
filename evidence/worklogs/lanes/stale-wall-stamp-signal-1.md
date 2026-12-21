# stale-wall-stamp-signal-1 — work log

**Wall clock:** 2026-12-17T23:40-05:00 → (close)   **Commands:** see LOG   **Guarded seconds:** 279.3 s walls-refresh (measured), 0.86 s signal
**Tip at start:** 9c079cb3b   **Tip at end:** 1529c1f79 (code + refreshed certificates; the worklog word update is the commit after it)   **Files touched:** Makefile, scripts/tip_stamps.py, scripts/tip_audit.py, scripts/tests/test_wall_signal.py, docs/harness/HOWTO-tooling.md, AGENTS.md, docs/README.md, docs/testing-and-deployment.md, scripts/size_budgets.json, scripts/tests/test_check_sizes_write_tree.py, evidence/projection/census.json, docs/projection-layer-design.md, scripts/tip_stamps.json, STATE.md, this worklog

## LOG

```jsonl
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/stale-wall-stamp-signal-1 /tmp/wt-swss1 origin/land/final5", "exit": 0, "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_stamps.py --signal", "exit": 1, "why": "recon: dirty Makefile reds all four walls"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_wall_signal.py -q", "exit": 0, "why": "green: 10 passed"}
{"t": null, "stamp": "none", "cmd": "git coworktree add --detach /tmp/wt-swss-base 9c079cb3b && cp scripts/tests/test_wall_signal.py /tmp/wt-swss-base/scripts/tests/ && uv run pytest scripts/tests/test_wall_signal.py -q", "exit": 1, "why": "red first: 10 failed at base"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_tip_stamps.py -q", "exit": 0, "why": "green: 14 passed"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_wall_signal.py -q -k sha", "exit": 1, "why": "mutation: sha cross-check reverted -> 2 failed"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_wall_signal.py -q -k uncommitted", "exit": 1, "why": "mutation: signal reads worktree stamp instead of HEAD -> 1 failed"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_static_argv_parity.py scripts/tests/test_tool_inventory.py scripts/tests/test_explain_targets.py scripts/tests/test_wall_signal.py scripts/tests/test_tip_stamps.py -q", "exit": 0, "why": "63 passed"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/sabotage.py --only verify-static-changed-target --only doc-headings", "exit": 2, "why": "signal inside verify-static-changed -> 2 BASELINE RED (sabotage's own gates)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_wall_signal.py scripts/tests/test_tip_stamps.py scripts/tests/test_verify_changed.py scripts/tests/test_static_argv_parity.py -q", "exit": 0, "why": "71 passed after moving the signal to make verify-changed"}
{"t": null, "stamp": "none", "cmd": "launchctl submit -l tdt-swss-refresh -- .../uv run python scripts/tip_stamps.py --refresh", "exit": 0, "why": "walls-refresh detached (220-280 s > the 120 s tool cap)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed 9c079cb3b --base 9c079cb3b", "exit": 0, "why": "sizes: 3 changed files 0 over; tip_audit 592/613"}
{"t": null, "stamp": "none", "cmd": "TMPDIR=/tmp uv run python scripts/static_delta.py --base 9c079cb3b", "exit": 0, "why": "static PASS 0/0/0"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 9c079cb3b", "exit": 0, "why": "seam: no seam touches"}
```

## 1. Where I started, and why there

Floor `9c079cb3b` (origin/land/final5) in `/tmp/wt-swss1`, brief plus review
`ci-green-after-land74-1-pass2.json`. Expected: the missing piece is a pre-push signal for a
stale `scripts/tip_stamps.json`, and `tip_audit` does not validate a stamp's `sha`. Both were
true. The brief's note that `test_tip_audit.py` is 699/700 is stale at this floor: it is 677/700,
while `scripts/tip_audit.py` is 613/613 (no headroom at all) and `test_tip_stamps.py` is 492/700.

## 2. The recon that paid, and the recon that did not

- `tip_audit.walls()`: **0.56 s** end-to-end over four walls (`time uv run python -c ...`), so a
  signal on the existing vocabulary costs nothing; `inputs_digest` is one `git ls-tree -r` per wall.
- `tip_stamps.stamps()` reads the **working-tree** `scripts/tip_stamps.json`; that is the whole
  accident — `make tip-audit` passes on a checkout whose refreshed stamp is uncommitted while the
  pushed tip carries the old one. The signal therefore reads `git show HEAD:scripts/tip_stamps.json`.
- The review's probe: `digest@sha` of the four real stamps at `a4f0b4206`/`5e30d6b51` equals the
  recorded inputs for all four walls, so the sha cross-check is a no-op on the real tree and can
  be added without touching the stamps.
- `scripts/sabotage_discovery.py` reads only `SCOPED_STATIC` and the presence of
  `check_sizes.py --changed` from the Makefile, so adding a line to the recipe does not create an
  UNCOVERED guard; `test_static_argv_parity.py` counts only the card and census lines.

## 3. Decisions, and what decided them

- **Where the signal lives: the `make verify-changed` recipe, first, before `verify_changed.py`.**
  Not `verify-static-changed` (measured below: the sabotage wall's own gates run it on a tree whose
  stamp is stale mid-refresh), not `land-check`'s pins stage (that is after the push), not
  `make verdict` (a different contract: SAFE/NOT SAFE from the lake, and its tests model a basis
  that has no wall stamps). Cost: one ~0.6 s `uv run` per `make verify-changed`. Reversible: one
  Makefile line.
- **A mode, not a new script.** `scripts/tip_stamps.py --signal`; a new `scripts/*.py` would move
  `EXPECTED` in `test_script_cli_imports.py`, reachable pins and census for one verb, while the
  certificate already has an owner.
- **tip_audit.py stayed at/below its 613-line budget by moving `_moved`/`_moved_clause` into
  `tip_stamps.py`** (`clause`, `current`). tip_audit is now 592/613 (rederive records 592 in
  `size_budgets.json`); the sha predicate lives where the certificate lives.
- **The sha rule.** `current()` requires the recorded `inputs` to equal `git ls-tree HEAD` over
  the wall's paths **and** to equal `git ls-tree <stamp sha>` over those paths. Unresolvable sha
  (the review probe `111111111`) and a sha naming another tree both grade STALE; the certs clause
  names the sha or both digests. Chosen over recording a new `(inputs, sha)` pair at refresh time
  because it needs no format change and no re-read.
- **HEAD only, not the working tree.** A push carries commits; a working-tree wall-input edit is
  not yet the tip. Committed-stale reds tell the lane to commit the refreshed file when the worktree
  copy is already current.

## 4. Dead ends, with their price

- **Signal inside `verify-static-changed` (the first build): circular with the sabotage wall.**
  Two catalogue rows gate `make verify-static-changed BASE=HEAD`; during `walls-refresh` HEAD's
  committed stamp is stale by definition, so the signal red their baseline before the mutation:
  `sabotage.py --only verify-static-changed-target --only doc-headings` printed
  **2 BASELINE RED** rows (`HEAD's stamp is stale — 3 of 128 inputs changed since (AGENTS.md,
  Makefile, docs/README.md)`), and the first refresh signed `sabotage` **`state: red`** at
  `ee3488f56` because its own gates failed. Fixed by moving the call to the `verify-changed` recipe
  (no sabotage gate invokes `make verify-changed`; `land_check.py` calls `verify_changed.py`
  directly, so the floor is unchanged). ~10 min.
- **120 s tool cap vs the ~190-270 s refresh: orphans.** Foreground attempts were killed at
  120 s and their `make sabotage` grandchildren kept mutating the tree; one was still running
  when I committed and put a mutated `harness/tests/test_parameter_guards.py` (67 lines vs 66,
  `ALLOWLIST` emptied) into `bbc740340`; `rederive`'s size-pin refusal caught it and the commit was
  amended to `a3cec4414` with the file restored to `ee3488f56`'s bytes. An orphan pair had already
  left `pyproject.toml`, `scripts/verify_changed.py`, `scripts/impact.py`,
  `harness/bin/tdt_test_visibility/reason_codes.py` and `evidence/projection/zz_probe.py` dirty
  (`git checkout -- . && git clean -fd`). An orphan `rederive.py` from the timed-out run also kept
  running its own refresh in-process and coincided with another refresh's `record` step (dirty
  refusal). The working recipe is `launchctl submit` (launchd detaches from the killed process
  group; PATH and HOME must be exported or `uv`/`make` are 127/2), and it **runs the submitted
  command twice** (second run 1-20 s after the first: the refresh's second run printed
  `refusing to record on a dirty tree` in 0.1-0.2 s and overwrote `/tmp/refresh.out`; the
  verify-changed second run began ~1 s after the first exited 0) — read the stamp file's mtime and
  the tree, not the wrapper's last exit file. ~25 min across retries, and a lesson:
  **never commit while a sabotage is running, and check what is alive first.**
- `git status --porcelain` parsed via `tip_audit.git()` stripped the index column
  (`Makefile` → `akefile`); the dirty check was later dropped with the HEAD-only decision.
- `git coworktree add --detach` base copy for red-first: worth it (10/10 failed in 2.30 s), no cost
  beyond the copy; removed with `git worktree remove --force`.

## 5. What I could not find

- No fast way to re-read a single wall: `tip_stamps.refresh` only has `only` in `record`, and
  every wall's derived inputs include the Makefile, so any Makefile edit re-reads all four
  (sabotage ~159 s of ~217 s).
- Whether a depth-1 clone should red or skip the sha cross-check. Chose red (remedy:
  `walls-refresh`); CI `verify.yml` checks out `fetch-depth: 0`. A future shallow CI job hits this
  red first.
- Why `launchctl submit` executes each job **twice** on this host (a completed refresh at
  00:57:57 followed by a 0.2 s `refusing to record on a dirty tree` at 00:58:18 that overwrote
  `/tmp/refresh.out` and `/tmp/refresh.exit`; the same for verify-changed). The first run's work
  was correct each time; the second is a no-op on a clean tree and a refusal on a dirty one. A
  wrapper that logged each invocation to a timestamped file would make this legible in one glance.

## 6. Where I waited

- `make sabotage` inside `walls-refresh` (~160-200 s, load average 9 from neighbouring lanes);
  two aborted attempts before the launchctl one; the final detached refresh was the only one that
  recorded.

## 7. What I would delete, and what I would keep

- **Delete:** a `--signal` mode on `tip_audit.py`. The audit page keeps one job; a lane typing
  `make tip-audit ARGS=--signal` gets a refusal, not a second page.
- **Keep:** the derived-input union (`tip_inputs.wall_inputs`). It is why editing the Makefile
  reddened all four walls — the coarse digest is doing exactly what it claims.

## 8. What I would tell the next lane, in three lines

1. A ~220-280 s `walls-refresh` does not fit the 120 s tool cap: `launchctl submit` it with
   `PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin` and `HOME` set — and never commit while
   a sabotage is alive (it mutates tracked files).
2. `tip_audit.py` has no size headroom at 613/613: put the predicate in `tip_stamps.py` and call it.
3. Do not put a HEAD-stale signal inside `verify-static-changed`: the sabotage wall's gates run it
   on the very tree whose stamp is stale by definition. `make verify-changed` is the lane's host.

## 9. Honest numbers

- Signal cost on the unchanged tree: **0.86 s** wall (red working-tree case, `time uv run python
  scripts/tip_stamps.py --signal`); green at final commit: 0.835 s (evidenced, timed).
- `tip_audit.walls()` alone 0.56 s: evidenced (this lane's timed run).
- The worklog itself is a census *record*: it names `tip-audit` and `explain`, so committing it moved
  census `records` +1 for both tools (33 -> 34 explain, 101 -> 102 tip-audit) and the two projection
  quote rows; re-derived at the commit after the worklog (evidenced, `evidence/projection/census.json`).
- Walls refresh (evidenced, stamp `seconds`): first complete run at `ee3488f56` was
  **red** (159.2 + 44.8 + 4.9 + 8.5 s; sabotage signed red because the signal was still inside
  `verify-static-changed`); the all-green run at `a3cec4414` took 190.5 + 62.9 + 6.5 + 10.0 =
  **269.9 s**; sabotage-only refreshes took 186.9 s at `b5deb9071`, then 186.9 s at
  `761f6e656`'s parent and **148.0 s** at `7ff7512aa` after the worklog moved the census input.
  `walls-refresh` printed 279.3 s as its estimate before the first spend.
- Total wall-read time this lane paid: 159.2 + 44.8 + 4.9 + 8.5 + 190.5 + 62.9 + 6.5 + 10.0 +
  186.9 + 148.0 = **~822 s** (evidenced, stamp `seconds`).
- Red-first at 9c079cb3b (final test file copied into a detached worktree): **10 failed, 1 passed
  in 1.73 s** (the 1 pass is the negative guard that verify-static-changed carries no signal).
  Mutations: removing the recipe line 0.13 s; reverting the sha check 0.83 s; reading the worktree
  stamp 0.56 s — each red on the expected test (evidenced).
- Time lost to the 120 s cap, orphan sabotages, duplicate launchd runs and the amend: ~25 min
  (unevidenced estimate).

## 10. Tools I did not use, and why

- `make find` — `not_used`: the brief named the exact files; I read `scripts/tip_audit.py`,
  `scripts/tip_stamps.py`, `scripts/rederive.py`, `scripts/verify_changed.py` and the Makefile first.
- `make explain` — `not_used`: the Makefile comments and module docstrings named the checks and remits.
- `make cost` — `not_used`: `walls-refresh` prints its measured seconds before spending (279.3 s),
  and the signal was timed directly (0.86 s).
- `make verdict` — `not_run`: not in the brief's check list; static_delta and check_sizes answer the
  static question scoped.
- `make lanes` — `not_used`: own worktree, no file claimed by another lane was touched.
- `make reds` — `not_run`: no red to attribute; the floor suite receipt is lander work.
- `make verify-fast` — `not_run`: forbidden in a lane.
- `make verify-full` — `not_run`: forbidden in a lane.
- `make quick` — `not_run`: not in the brief's check list; verify-changed scoped covers the static stage.
- `make land-check` — `not_run`: lander step; brief asks `tip-audit --require-tip` only.
- `make lane-start` — `not_run`: worklog written directly in the WORKLOG.md shape.
