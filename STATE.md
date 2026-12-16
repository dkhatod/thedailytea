# STATE — lane/lane-id

**Base:** `14b391fd3` (`land/final5` when the worktree was cut). **HEAD:** see `git log -1`.
**Unpushed.**

**Next command:** the chain is proved; nothing is owed on the code.

    make trial-report LANES=lane-id          # 1 session, 17 rows, B6 = 2.5 s (12 of 17 rows carry wait_s)

**What changed.** A receipt row now names its lane without the lane doing anything, says which
source named it, and carries the seconds the capacity queue held the run:

- `lane` ← `MEMGUARD_LANE` (`lane_source: env`), else the branch (`lane/<name>` → the name, any other
  branch → its own name, `lane_source: branch`), else `detached:<short-sha>` (`lane_source:
  detached`), because `HEAD` is not a lane.
- `wait_s` ← timed by `scripts/memguard.sh` between the helper's `capacity=pending` plan and the
  plan that answers admission (whole seconds; `0` when the run never queued, absent when no helper
  ran). `harness/core/*` is out of this lane's scope, so the clock is the shell's, not the queue's.
- `scripts/trial_report.py` joins sessions and `--lanes` on the row's `lane`, accepts
  `detached:<prefix>`, and `C3` prints B1 against the measured B6 with the count of rows that
  predate the field (so B6 is a floor, never a silent zero). `queue_s` joins the JSON totals.

**Measured.** 103 scoped tests pass (receipt lane, memguard, trial report, kit receipts, queue
seconds, capacity, session report, visibility receipts). `check_sizes --changed --base 14b391fd3`
→ 0 over budget, 0 over ceiling. `ruff check .` and `ruff format --check .` clean. `sh -n
scripts/memguard.sh` clean.

**Open questions for the owner.**
1. `harness/core/capacity.py` is at **700/700** lines (unchanged here; nothing left in it): the
   next edit there reddens the size gate. The split it wants is the flock pool (`_pool`, `_take`,
   `_meta_of`, `_marker`, `_position`) into `harness/core/capacity_pool.py`.
2. `wait_s` is whole seconds, so a sub-second queue and "never queued" both read 0; `capacity`
   tells them apart, and the pair is what C3 sums. A millisecond clock would cost a second
   interpreter start on every guarded run, or a field in `harness/core` (out of scope).
3. Nothing in the lake names the *class* of the time a session spends outside a guarded command
   (B2/B3/B4/B5/B7), so C3's "largest class" is still only half checkable; the queue half is now
   closed.
4. `MEMGUARD_CAPACITY_NOWAIT` is read by `capacity_guard.main` as the string `"1"`; any other value
   silently means "wait". Named, not changed (the brief calls it invalid to `Settings`).

## lane/empty-owner — the three measures of "empty"
Next command: `PYTHONPATH=backend uv run python /tmp/eo-recon/r3.py` to print a4 margins and the sheet-share/slack pair.
Open question: whether the orphan's finding is wired into compose (not in this pass: sanctioned files carry classification).
Last thing that worked: `page_holes` refuses p29 (12-01, 0.660 air, slack 637) because `page.desk == ''` — the page is nobody's (cross-desk rundown), so the ladder has no entitled material to offer. The brief's "no body words" gate is not the one that fires.

## lane/empty-owner — landed
Commit `af675924f` moved the law into `app/curated/flow/page_air.py` (row `page.slack_max_share`)
and `8?` added `page_end_hole.unserved` + `tests/test_curated_page_air_owner.py`.
Next command: none pending. Open question for the manager: the plan record itself still says
`air: false, reasons: [], finding: null` for p29 — wiring a `Page.finding` into compose changes
every composed plan and is not in this pass.
Evidence: `harness-local/agent-workflow/evidence/empty-owner/RECON.md` (the who-names-which table).
