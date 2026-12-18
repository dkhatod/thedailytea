# ci-green-workflow — work log

**Wall clock:** ~02:30 → 02:52 (≈22 min; derived — first clock read 02:44, worktree birth 02:33:43)
**Commands:** ≈55 (not wrapped; derived from transcript turns) **Guarded seconds:** unknown
**Tip at start:** `90565a148` **Tip at end:** `ba7e2b904` **Files touched:** 6 tracked (+ this log)

## 1. Where I started, and why there

Read `docs/harness/HEAD.md`, then the brief. Worktree by the house wrapper:
`git coworktree add -b lane/ci-green-workflow /tmp/wt-cgw origin/land/final5` → `90565a148`
(matches the brief's tip). Read `verify.yml` (614 lines), the workflow-parsing tests
(`harness/tests/test_verification_workflow.py` at its 782-line budget,
`harness/tests/test_ci_names_the_size_gate.py`, `scripts/tests/test_static_argv_parity.py`,
`harness/tests/test_nightly_jobs.py` for the ripgrep precedent), and `scripts/verify_stages.py`
to see how the floor's `verify-fast` fallback runs its stages.

## 2. The recon that paid, and the recon that did not

- **Paid:** `make --version` → macOS GNU Make **3.81**, so the banner red cannot be seen locally;
  I downloaded and built **GNU Make 4.3** at `/tmp/make-4.3/make` (~40 s). Reproduced the exact CI
  red: `MAKELEVEL=1 PATH=/tmp/make43bin:$PATH uv run pytest
  scripts/tests/test_tool_inventory.py::test_first_minute harness/tests/test_ops_verdicts.py -q`
  → **5 failed / 35 passed**; with `MAKEFLAGS=--no-print-directory` → **40 passed**. That turned
  the brief's premise into a measurement.
- **Paid:** GNU 4.3's `main.c` (fetched to /tmp) shows `print_directory_flag = 1` when
  `directories != 0 || makelevel > 0`, and `--no-print-directory` must be in the *environment*
  (MAKEFLAGS) to inhibit it; a Makefile assignment cannot suppress the invoking make's own banner
  (flag read before makefiles) — measured: `MAKEFLAGS += --no-print-directory` in a Makefile
  propagated to children but did not stop a `MAKELEVEL=1` make's own banner.
- **Paid:** `scripts/verify_stages.py::stage_env` pops `MAKEFLAGS`/`MFLAGS` for its stages; under
  GNU 4.3 that re-enables the banner inside the floor's `make verify-fast` fallback even when the
  parent make was invoked with `--no-print-directory` (measured with a probe Makefile: scrub →
  `make[1]: Entering directory`). So a workflow flag alone would have left that path red.
- **Paid:** `make tip-audit ARGS=--require-tip` after a first attempt that put
  `MAKEFLAGS += --no-print-directory` in the Makefile showed **4 of 4 walls STALE** (Makefile is
  an input of sabotage, parameter-proofs, scenarios, parity). Reverted the Makefile, moved the
  flag to workflow-level `env: MAKEFLAGS: --no-print-directory`; tip-audit went back to
  **69/70, 1 red (suite receipt)**, 0 of 4 walls stale.
- **Paid:** `harness/tests/test_primitive_duplication.py` pins raw `subprocess` spawns under
  `harness/` at **112**; a `subprocess.run` in the new test made the counter 113 (tip-audit
  `spawn counter` red). Switched to `harness.core.proc.run`; counter back to 112.
- **Paid:** `actions/checkout` README documents `ref: ${{ github.event.pull_request.head.sha }}`
  as the PR-head checkout; combined with `|| github.sha` for push events.
- **Paid:** `uvx zizmor@1.30.1 .github/workflows` → no findings (offline mode; 1 ignored, 31
  suppressed as before) — the new `ref:` and env raise nothing.
- **Bought nothing:** `make find TERM=workflow` (0 concepts); `make explain ARGS=land-check`
  (target catalogue, not CI runners); `make verdict` → exit 2 UNKNOWN (no lake run at base sha);
  `make reds` → **timed out at 120 s** (killed; see §5). Grepping the tree before running the
  five kit commands was the order I actually used — a briefing defect, recorded honestly.

## 3. Decisions, and what decided them

- **Banner fix: workflow-level `MAKEFLAGS: --no-print-directory` + `stage_env` sets it
  unconditionally** (rejected: two `make --no-print-directory` spellings on the floor/suite lines
  — they fix only CI and require editing two tests that pin the bare floor verb; rejected:
  Makefile `MAKEFLAGS += …` — it staled 4 wall certificates and cannot suppress a sub-make's own
  banner anyway). Cost to reverse: one YAML line + one function.
- **PR checkout: option (i), `ref: github.event.pull_request.head.sha || github.sha`** — the
  floor tests the author's committed tree and the committed `evidence/suite_green.json` receipt
  stays valid when the base moves; `land-suite` (push to `land/**`) still checks out the pushed
  merge candidate and re-earns the receipt. Option (ii) (accept `HEAD^2` in
  `land_check.suite_green`) was rejected: it would excuse base changes the receipt never tested.
- **ripgrep: `backend` and `land-suite` only** — the two jobs whose steps run `scripts/tests`
  (backend via `make land-check` owner-tests/fallback; land-suite via full `scripts/tests`).
  `frontend`/`e2e` run Vitest/Playwright, `env-matrix` runs a backend pytest subset —
  `scripts/tests/test_check_search_truth.py` is the only `rg` sheller.
- **`npm ci` moved immediately above the `Landing floor` step** (not above docs-drift/pip-audit):
  smallest ordering change that gives `verify-changed` its node_modules.
- **New tests in `harness/tests/test_verify_jobs.py`** — `test_verification_workflow.py` is at its
  782-line budget; sibling of `test_nightly_jobs.py` ("runner environment" facts).
- **`stage_env` sets `MAKEFLAGS=--no-print-directory` unconditionally** rather than only preserving
  a parent flag: it fixes `make verify-fast` on GNU 4.3 for any caller, and stages are sequential
  anyway.

## 4. Dead ends, with their price

- **Makefile-as-owner of the banner flag:** believed one line at the top fixed everything; cost
  ~3 min (edit, commit amend, tip-audit → 4 walls stale, revert, re-run tip-audit) and would have
  cost `make walls-refresh` (sabotage alone is ~144 s). Signal: tip-audit's `sha` reds naming
  `(Makefile)`.
- **A `subprocess.run` in the new test:** believed a new test file was free; cost one amendment;
  signal: tip-audit `spawn counter: … counts 113 against a pin of 112`.
- **Assuming `make --no-print-directory` propagates everywhere:** false while
  `verify_stages.stage_env` pops MAKEFLAGS; found by reading `verify_stages.py` before writing the
  fix, confirmed with a GNU 4.3 probe.

## 5. What I could not find

`make reds` never returned within 120 s and gave no progress line — I could not tell whether it
waits on the visibility lake lock, reads every receipt, or was just slow. A tool that prints
`reds: waiting on <lock> for N s` or has a `--only` would have answered "is any red mine".
Also unknown: why tip-audit printed **74 checks** when the 4 walls were stale and **70** when
fresh (the four stale wall rows appear to be extra rows rather than the 70); not needed for this
change. Not measured: the actual GitHub PR run (no push allowed) — the head-checkout and
ripgrep-install behaviour is proved by parsing + the Make 4.3 repro, not by a runner.

## 6. Where I waited

`make reds` — 120 s, killed by my harness timeout (never returned). Built GNU Make 4.3 from the
GNU tarball — ~40 s wall. `uv run pytest` groups — ≤ 6 s each. `make verify-changed BASE=90565a148`
— 16.2 s total (static 9.1 s + tests 5.0 s, 36 passed).

## 7. What I would delete, and what I would keep

Delete the belief that a per-call-site `make --no-print-directory` fixes the GNU 4.3 banner: it
must be in the environment (MAKEFLAGS) of the child, and `stage_env` was silently removing it.
Keep `test_ci_names_the_size_gate.py`'s bare-verb pin on the floor step — the workflow-env choice
left it intact, and it is what stops CI re-spelling the floor.

## 8. What I would tell the next lane, in three lines

Build GNU Make 4.3 (`/tmp/make-4.3/make`) before trusting any banner fix — macOS make 3.81 cannot
show the red; the CI red is `MAKELEVEL=1` + no `MAKEFLAGS` → 5 failed/35 passed. Do not edit the
Makefile for a CI-only fix: it is a wall input and stales 4 certificates. Nightly's `scripts-tests`
job runs the full `scripts/tests` with neither ripgrep nor `fetch-depth: 0` — same class of
runner defect, untouched by this lane (brief scoped to verify.yml).

## 9. Honest numbers

- **5 failed / 35 passed** red, **40 passed** green under GNU Make 4.3 — `evidenced` (commands in
  §2, same five test ids).
- **36 passed in 16.2 s**, 3 of 824 files selected — `evidenced` (run
  `20261217T074746-80902d1430`, `make verify-changed BASE=90565a148`).
- **tip-audit 69/70, 1 red (suite receipt), 0 of 4 walls stale** — `evidenced` at `ba7e2b904`.
- **static_delta PASS (0 introduced) · check_sizes 3 changed, 0 over budget/ceiling · seam gate no
  touches · zizmor no findings** — `evidenced` (commands in report).
- ~3 min lost to the Makefile wall-staleness detour, ~1 min to the spawn-counter amend —
  `unevidenced` (no receipt; reconstructed from timestamps), not counted in any total.

## 10. Tools I did not use, and why

- `make find` — `wrong_shape` (ran: no concept matches "workflow").
- `make explain` — `wrong_shape` (ran: target catalogue; does not describe CI runner env).
- `make cost` — `not_needed` (no suite started; targeted pytest peaks ≤ 573 MB per `tests` report).
- `make verdict` — `blocked` (ran: exit 2 UNKNOWN — no lake run at the base sha).
- `make reds` — `blocked` (ran: timed out at 120 s, no output; see §5).
- `make lanes CLAIM=.github/workflows/verify.yml` — `not_known` before the first edit; the batch
  command timed out on `make reds` before it ran. No other lane touched these files in this
  worktree.

## LOG

No block was written while the lane ran; the log above is prose. The opening row is stamped
derived from the commit that first added this log, which is a real anchor and not a
remembered clock; the command row is stamped `none` because the log records no clock for it.

```jsonl
{"t": "2026-12-17T02:49:37-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "make --version", "exit": 0, "why": "macOS GNU Make 3.81, so the banner red cannot be seen locally"}
```
