# pr-base-floor-compare-1 — work log

## LOG

```jsonl
{"t": "2026-12-18T23:40:00Z", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "cd /tmp/wt-land78 && make verify-changed BASE=db5085eb3", "exit": 2, "why": "reproduce PR #129: static red after 14.8 s, check_comments 8389 unmarked"}
{"t": null, "stamp": "none", "cmd": "cd /tmp/wt-land78 && uv run python /tmp/wt-pbfc1/scripts/land_floor.py --compare-base db5085eb3 --pr-base db5085eb3", "exit": 0, "why": "derivation on the real tree: 8b4a44baa (the land-77 receipt)"}
{"t": null, "stamp": "none", "cmd": "cd /tmp/wt-pbfc1 && uv run python scripts/land_floor.py --compare-base db5085eb3 --pr-base db5085eb3", "exit": 0, "why": "at this lane's commit: 746ebe584 (the land-78 receipt)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_land_floor.py harness/tests/test_verify_jobs_floor.py harness/tests/test_verify_jobs.py harness/tests/test_verify_jobs_browser.py harness/tests/test_ci_names_the_size_gate.py", "exit": 0, "why": "18 passed; 2 workflow pins red when verify.yml is reverted to 746ebe584"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 746ebe584", "exit": 0, "why": "static_delta PASS: ruff 0, format 0, pyrefly 0, sizes 0 introduced"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py && uv run python scripts/context_map.py --write", "exit": 0, "why": "pins re-derived for a new live module (live 359 -> 360)"}
```

## 1. Where I started, and why there

Brief `pr-base-floor-compare-1`, `origin/land/final5` @ `746ebe584` in `/tmp/wt-pbfc1`, floor
`746ebe584`. Started at `scripts/land_floor.py`'s question: which sha does a PR run's
`make land-check` compare against. Read `.github/workflows/verify.yml` (`COMPARE_BASE`,
`Landing floor`, the seam gate, the shadow row), `scripts/land_check.py`, and the existing pins
`harness/tests/test_verify_jobs.py` + `harness/tests/test_ci_names_the_size_gate.py`.

## 2. The recon that paid, and the recon that did not

Paid: `git log --format='%H %s' --grep='^chore(receipt)'` on this history — it showed **two**
receipt families, `chore(receipt): land-suite green at this tree` (the floor) and
`chore(receipt): walls green at this tree` (`fc47ac0f1`, between the land-77 and land-78 receipts).
A `^chore(receipt)` match, which `scripts/workflow_eval.py` uses for its own question, would take
the walls receipt as the floor; the brief's narrower subject is the right one, and it is pinned.
Paid: reading `harness/tests/test_ci_names_the_size_gate.py` before editing — it pinned the floor
step's executed line as `make land-check BASE="$COMPARE_BASE"`, so the change needed its owner
updated in the same commit rather than a red left behind.
Did not pay: reading `scripts/verdict_base.py` / `scripts/base_refusal.py` for a reusable seam — both
answer a *lane's* base from the claim ledger and are bound to the repo `ROOT` at import, so neither
is a git-fixture-testable owner for a CI derivation.

## 3. Decisions, and what decided them

**The floor is the nearest land-suite receipt that is a strict ancestor of the checked-out head**
(`git log --topo-order --format='%H\t%s' <head>^`, first subject match). The brief's spelling —
the *second* receipt in the list — is the same answer when the head is itself a receipt (746ebe584
-> 8b4a44baa) and the wrong one on a lane branch whose head is a work commit above the receipt
(it would skip the last landed floor). `HEAD^` makes both cases one rule; the fallback (no receipt
ancestor at all, or one receipt with no parent) is the PR base, printed with why.
**One owner, `scripts/land_floor.py`**, called from the floor step with `--compare-base`
(`COMPARE_BASE`) and `--pr-base` (`github.event.pull_request.base.sha`, empty on a push). A push
run returns `COMPARE_BASE` unchanged, so nothing about the push floor moved. `uv run python` in the
step is an argv-position edge, so the module is `live` (reachable 359 -> 360) with no pin row.
**Seam gate and shadow row untouched**: both ask what *this* diff changed.

## 4. Dead ends, with their price

- Putting the pin in `harness/tests/test_verify_jobs.py`: that file is at its recorded budget
  (151/151) and `static_delta` redded on it (`sizes: 1 introduced`); ~4 minutes to move it to a new
  sibling `harness/tests/test_verify_jobs_floor.py`. Not a ceiling raise.
- Writing the derivation as a workflow one-liner: a `sed -n 2p` on `git log --grep` is one pipe but
  untestable on a real git fixture without copying the shell, so the tested helper won.
- Running the landed-base gate with the worktree's default env: `/tmp/wt-land78/.env` has
  `TEST_DATABASE_URL` commented out, so 34 DB tests skipped and verify-changed refused exit 2
  NOT MEASURED — 11m23s for the land-check of which ~11 min were the tests that had to be thrown
  away. The DB is the prerequisites' price (`LANDING.md`), not a base question.
- Running the 262-file land-78 selection here at all: two attempts, 9m41s (4000 MB cap killed at
  4305 MB) + 103 s (SIGTERM at 66 s, `Error 143`), both NOT MEASURED. `make land-check`'s
  `owner-tests` stage is that same run: six of its seven stages answer the base question in 25 s
  total, the seventh is the machine's.
- The 4000 MB memguard cap on a 262-file selection: the cap is a *guess* when the lake holds no
  recorded peak for those files (`cap 4000 MB guessed`), and 2923 tests on 2 workers peaked at
  4305 MB — 9m41s to a NOT MEASURED. `MEM=` is a `?=` variable and reaches `tests_cmd` through the
  environment, so `MEM=6000` is the one-word fix; a lane cannot change the guess.
- Trusting the brief's "713 commits since `main`": measured with `git rev-list --count
  db5085eb3..746ebe584` it is **4 086** (974 first-parent) and the brief's number is not
  reproducible by any count I tried (total, first-parent, merges, by path). Corrected in the
  workflow comment, `LANDING.md` and both test docstrings; each edit to `LANDING.md` is a
  `parameter-proofs` wall input, so the refresh cost 70.4 s twice (~3 min with the wall's own
  176.8 s read).

## 5. What I could not find

No existing owner for "the last landed floor" — `scripts/workflow_eval.py::RECEIPT_RE` is the only
receipt pattern in code and it is broader (walls receipts) and answers a different question
(batch sizes). No make target was added: the brief needs none.

## 6. Where I waited

`make land-check BASE=8b4a44baa` in `/tmp/wt-land78` (the land-78 delta's owner-tests selection)
— the only long run; every other command was under 16 s.

## 7. What I would delete, and what I would keep

The `--compare-base` flag name: `COMPARE_BASE` is the workflow's own word and the seam's base, so
the flag that says "what the workflow already has" should keep it. Keep `--pr-base`'s empty-on-push
contract: it is the one bit that tells a push run from a PR run without reading GitHub's event name.

## 8. What I would tell the next lane, in three lines

A floor is a land-suite receipt subject, not any `chore(receipt)` — `fc47ac0f1` (walls) is not a
floor and sits inside the land-78 range. `HEAD^` is the whole derivation: strict ancestor makes a
receipt head and a work-commit head one rule. `test_verify_jobs.py` is full at 151 — new workflow
pins go in a sibling file, not a budget raise.

## 9. Honest numbers

- `verify-changed --base db5085eb3` at `746ebe584`: static red after **14.8 s**, **8389** unmarked
  comments (brief measured 13.8 s / 8389) (evidenced).
- `scripts/land_floor.py` at `746ebe584` -> `8b4a44baa`; at this lane's commit -> `746ebe584`
  (evidenced).
- Owning tests: 18 passed in 1.5 s; 2 red with `verify.yml` reverted to `746ebe584` (evidenced).
- `static_delta --base 746ebe584`: 0 introduced, 4 checks (evidenced).
- `check_comments --changed 746ebe584`: 0 unmarked (evidenced).
- `make verify-changed BASE=746ebe584` in this lane: **green**, 17 passed, 0 failed, 0 skipped ·
  static 17.8 s + tests 65.8 s = **86.8 s** · **selected 5 of 885** test file(s) (880 not selected,
  none reached) · shadow selection 85 nodeids (evidenced).
- `tip-audit --require-tip` at this tree: **96/97 checks, 1 red** — `evidence/suite_green.json`
  read at `f3dab3b70fdc`, stale because the tree moved: the lander re-earns it (`make land-suite`
  is forbidden in a lane); 4 of 4 walls current (evidenced).
- `make walls-refresh`: parameter-proofs **green in 176.8 s** (17/17), scenarios **green in 8.9 s**
  (49 cases) (evidenced).
- `make land-check BASE=8b4a44baa` at `746ebe584` (`/tmp/wt-land78`): **6 of 7 steps green**, 1 red —
  and the red is the environment, not the base: `owner-tests · exit 2 · NOT MEASURED: skipped tests
  name a missing required environment: backend/tests/test_connections_db.py (34 tests) — no
  TEST_DATABASE_URL`. Green: wall-signal 1.1 s, parity trio 77 passed 9.6 s, sizes 63 changed files
  0 over budget/ceiling 1.7 s, static delta 0 introduced 6.8 s, pins byte-identical, tip-audit
  **97/97** 6.5 s. Wall total **11m23s** (evidenced).
- Selection at that base (`make impact-base BASE=8b4a44baa`): `changed 64`, `closure 320 file(s)`,
  **`tests 262 selected of 883 test file(s)`** — a scoped selection, not the whole-suite fallback
  (the fallback prints its NOT-ATTRIBUTED line and no count) (evidenced).
- `make verify-changed BASE=8b4a44baa` at `746ebe584` with a scratch migrated DB
  (`dailytea_test_pbfc1`, `scripts/migrate.py`): `verify-static-changed: green for 64 file(s)
  against 8b4a44baa` in **14.2 s**, 262 of 883 selected, shadow selection 2967 nodeids — then the
  **tests stage was killed by the 4000 MB memguard cap** (peak 4305 MB, 549 s, `cap 4000 MB guessed:
  no recorded peak for 262 of 262 file(s)`, exit 137) → `exit 2 NOT MEASURED: selected test file(s)
  produced no test result`. Static 14.2 s + tests 551.5 s = 572.4 s, wall 9m41s (evidenced).
- Same command with `MEM=6000 TIMEOUT=1200` (static 19.4 s, 262 of 883 selected, 253 of 2923 tests
  done at 60 s on 2 workers): the `make tests` child got **SIGTERM at 66.6 s** (`Error 143`, exit
  -15, 0 passed / 0 failed) — no failure line in the log, and the memguard kills with -9/-6, so the
  terminator is outside this worktree (two lanes were sharing the machine). Wall 103 s. The
  262-file land-78 selection is **not runnable to a verdict on this machine**; land-suite in CI owns
  it, and nothing in it failed before the kill (evidenced).
- Independent review at `a3aed8a5e` on `746ebe584` with `verify-changed --base 8b4a44baa`:
  static green **13.6 s** (0 unmarked comments), selection **262 of 883 test file(s)** (**2923
  tests**), tests stage **603.1 s / Error 124 / exit 2 NOT MEASURED** while a concurrent
  verify-changed run held CPU. The selected tests were not seen finish green here; that gap is
  recorded again in `pr-base-floor-compare-1-pass2.md` §5 and CI's `land-suite` owns the proof.
- Effort: ~35 minutes of lane work to the first commit, ~20 more for the land-check proof
  (evidenced for the timings above, unevidenced for the effort split).

## 10. Tools I did not use, and why (an enum, not a feeling)

- make find — not_used (the brief named the files; the only open question was a receipt pattern, answered by `git log`)
- make explain — not_used (no red gate to explain) + note: static_delta named its own sizes row
- make cost — not_used (longest command 1200 s-capped land-check, which is the owner's own cap)
- make verdict — not_used (no suite-wide run started in this lane)
- make lanes CLAIM — not_used (single-lane worktree, no overlapping edit)

Not lane-tool rows: OptMem skipped per the brief; `make land-suite` / `make verify-fast` forbidden
in a lane; no merge or push.
