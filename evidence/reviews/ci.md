# ci — the branch that decides when CI runs at all

**Reviewer** blind (wrote none of it) · **worktree** `/private/tmp/wt-ci` · **subject** `lane/ci-triggers` @ **22c476e8e**
· **base** `cdeefdeb0` · net diff: `.github/workflows/verify.yml | 5 ++++-` · **review-only: no workflow or product file changed.**
Method: read the bytes; where the question is about GitHub's behaviour, asked GitHub read-only (`gh run list|view|api`).
No Actions run was started. Nothing below is inferred from a commit message.

## Verdict: `trustworthy with the stated gap`

The trigger change is real and proven live. The claim that it *fixes the zero-job nightly run* is **false on the
tree**: the phantom still fires on every lane/land/feat push, and one of them is dated after the revert. A reader of
`verify.yml` is told the phantom was the reason for the edit; it is still there.

| CLAIM (unverified) | measured |
|---|---|
| `4f3c3fe83` makes a lane push run the real gate | **true** — 3 verify runs on `lane/ci-triggers` (`49479799631` push, `49480082059` push, `49480095939` PR) |
| …and stops the nightly planning a zero-job run | **false** — `49480079753` (06:32, after the revert) and `49492429772` (07:55, `land/final5`) are both `push`, 0 jobs, `failure` |
| `22c476e8e` reverts the failed experiment | **true** — `nightly.yml` back to `schedule` + `workflow_dispatch` only |
| `verify` runs on `lane/**` and `land/**`, proven twice | **true as a trigger**; `49479799631` was **cancelled** by `concurrency`, so the proof that it *ran* is `49480082059` |
| (brief) nightly is red on every `land/final5` push and that red is a check on #129 | **false** — see §2; that run has **0 check runs** and is absent from `gh pr checks 129` |

## 1. Trigger matrix — event × workflow × runs / plans-zero

```
git grep -n -A6 '^on:' -- .github/workflows/
   audit.yml    schedule (Mon 06:00) + workflow_dispatch
   nightly.yml  schedule (daily 08:17) + workflow_dispatch
   verify.yml   pull_request (unqualified) + push: [main, "lane/**", "land/**"]   <- the change
```

| event | verify | nightly | audit |
|---|---|---|---|
| `push` to `main`/`lane/**`/`land/**` | **6 jobs** (`49480082059`) | **0 jobs, failure, 0 check runs** | not listed → nothing |
| `push` to any other branch (`feat/**`, `docs/**`, …) | **nothing** — not matched | **0 jobs, failure** | not listed → nothing |
| `pull_request` | **6 jobs** (`49493473581`) | nothing | nothing |
| `schedule` | not listed → nothing | **1 job of 8 declared**, failure ×4/4 | 1 job, 4 newest of 8 failure |
| `workflow_dispatch` | not listed → nothing | 8 jobs (**not run — read only**) | 1 job (**not run — read only**) |

**Is a `lane/**` push covered?** Yes, proven: `49480082059` ran `backend, frontend, e2e, security, docker-boot, env-matrix`.

**The zero-job defect, per event:**

- `schedule` — **not zero, but 1 of 8.** `nightly.yml` declares 8 jobs; `origin/main` carries a **60-line, 1-job**
  version (`git show origin/main:.github/workflows/nightly.yml | wc -l` → 60; `awk` over `^jobs:` → `e2e` only).
  The scheduler reads the **default branch**, so all 4 recent schedule runs have `total_count 1`
  (`gh api …/runs/<id>/jobs --jq .total_count` → 1,1,1,1). The 8-job file has never been on `main`. This branch does not
  touch it — but landing #129 would, which is the only path to a real nightly.
- `push` — **still zero.** `4f3c3fe83` added `push: [main]` + `paths:`; `22c476e8e` removed it. Neither state is
  plannable-or-not because **the file has no `push` trigger in either state**: a push cannot *match* it, so the run
  cannot be prevented by editing the `on:` block. `gh run list --workflow nightly.yml --limit 80` → **78 push, 2
  schedule**, split `feat 18 · land 26 · lane 34`: the phantom is **branch-prefix-independent and predates this lane**.
- `pull_request` — correct: not listed, no run.
- `workflow_dispatch` — cannot be tested here; read only. Both files list it, so a manual run would plan jobs.

**The same-repo counterexample to the branch's own explanation.** `22c476e8e` concludes "GitHub cannot plan the file
at these refs". `audit.yml` has the *identical* trigger shape (49 lines) and **8 runs, all `schedule`, zero push
phantoms**. The split is file size, not trigger: every ref carrying the large `nightly.yml` (feat `1084f1eaa` 789 lines,
lane `e524f2117` 806, land `49db40b0c` 806) produces a 0-job push failure; the 60-line file at `main` produces none.
So the cause is **still an open hypothesis** — the cheapest test that would settle it is a `workflow_dispatch` of
nightly from a lane ref (one click, not run here): a "workflow file issue" there proves the file is unplannable
regardless of event, and moves the fix out of `on:` for good.

## 2. Does the gate that runs actually gate? — **no job can block a PR**

`make -n verdict` → `uv run python scripts/verdict.py` — **no suite**, a question about existing reds. `verify` is the
only workflow that runs suites. Per job (`verify.yml`, 6 jobs, **no `needs:` anywhere**):

| job | red blocks a PR? | what could swallow it |
|---|---|---|
| `backend` | **no** — main unprotected | none found; the deferral is safe (below) |
| `frontend` | **no** | none found |
| `e2e`, `security`, `docker-boot`, `env-matrix` | **no** | none found |

`gh api repos/dkhatod/thedailytea/branches/main/protection` → **404 `Branch not protected`**;
`gh api …/rulesets` → one, `"name":"main protection","enforcement":"disabled"`. So every check is **advisory**, and
"would a red block a PR" is *no* for all six. Live proof: PR #129 is `mergeable: MERGEABLE` with `backend FAILURE`
(head `49db40b0c`).

**The swallowed-red list.** I looked for the five shapes and found the deferral machinery *correct*:

- `|| ci_fast_rc=$?` (`backend`) and `|| ci_frontend_rc=$?` (`frontend`) capture, then a `Test gate verdict (observed rc)`
  step under `if: always()` re-raises — and **missing is not green**: an unset rc exits 2 with
  `::error title=visibility gate did not run::`. That is the opposite of a swallow.
- 6 × `continue-on-error: true` are all non-verdict (`ingest`, shadow selection, `error-budget --strict`, PR comment);
  the gate reads only `CI_BACKEND_*_RC` / `CI_FRONTEND_RC`. Disclosed in the file.
- `timeout 240 make docs-drift || { …; exit "$status"; }` — rc propagated.
- `docker compose … logs || true` — `if: failure()`, cosmetic.
- **Two `if:`s are false for the event this branch just added.** On `push`, `Record selector shadow selection`
  (`if: always() && github.event_name == 'pull_request'`) and `Post visibility PR comment`
  (`if: ${{ !cancelled() && … }}`) are skipped. Both are warn-only by design, so nothing reds — correct, but it means
  *a lane push collects no selector shadow data and posts no comment*: two measurements the lane's author may believe ran.
- **The one real swallow shape here is structural, not a keyword**: with no `needs:` and no required checks, a job that
  is *never created* is indistinguishable from one that passed. `docker-boot` showed `pending 0s` for three minutes on
  #129 before resolving — a check with no red and no green is invisible in the only place anybody looks.

## 3. Can the revert regress? — **yes, silently; nothing pins the trigger set**

`git grep -n 'branches' -- harness/tests scripts harness/bin` → **zero** hits about a workflow branch filter.
`git grep -n 'lane/\*\*\|land/\*\*' -- harness/tests scripts harness/bin Makefile` → **NONE**. So:
`22c476e8e` removed 12 lines from `nightly.yml` and **no test fails if they come back**; the same is true of this
branch's `verify.yml` edit. The shape that was reverted (a second trigger added for a cost that was never measured) is
the cheapest thing in the repo to re-add, and the suite cannot see it. The measured cost claim in the revert —
"a nightly on every main push … 8 jobs (e2e, coverage, drills, schemathesis, vulture, guards, deps, lake-gc)" — is
**not the run that would have been produced**: the scheduled nightly plans **1** job (§1). The decision was right, its
arithmetic was 8×.

## 4. Input provenance

This branch adds and changes **no test**. The one it cites is `harness/tests/test_verification_workflow.py`:

| artefact | input, and who produced it | can it see the change? |
|---|---|---|
| 39 passes (`4f3c3fe83` claims 39 in 7.78 s) | **I ran it**: `39 passed in 0.61 s`, rc 0, memguard peak 77 MB / 2000 MB — real test, real tree | **No.** It reads `run:` blocks and the *presence* of `cron:`/`workflow_dispatch:`; `"on:"` and `branches` appear **nowhere** in the file. It is evidence that the e2e selector assertions still hold, **not evidence for this change** |
| the "no verify run after 17:33" fact | `gh run list`, production GitHub, run by hand | yes — but written into a commit message, pinned by nothing |
| "8 jobs would be bought" | `nightly.yml` at the branch ref (real bytes) | **not measured** — the only executing config (`main`) plans 1 |
| provenance verdict | **fabricated — no test on this tree reads the `on:` block, so the diff this branch ships is unguarded** | |

## 5. The deliberate lie

`nightly.yml` lists `workflow_dispatch` (l.31) with the comment *"a red nightly can be re-run after the fix instead of
waiting a day"*, and `nightly-lake-gc` carries `if: github.event_name == 'schedule'` (l.783). On the **one event a
human uses to re-run after a fix**, that job is skipped and the run reports **success having done nothing**. Nothing
reds. Disclosed in prose above the job ("scheduled runs only"), invisible in the run list.

The lie this branch *ships* is smaller and worse for a reader: the new comment in `verify.yml` explains the edit by
"the only CI signal on a lane push was a zero-job `nightly` run that GitHub could not plan". After the edit a lane push
gets **both** — verify *and* the same zero-job nightly (`49480079753`). A reader of the file concludes the phantom red
on lane branches was addressed. It was not, and the only instrument that says so is the run list.

## 6. The single change that most reduces the chance this gate lies

**Enable the `main protection` ruleset and require `backend, frontend, e2e, security, docker-boot, env-matrix`.** Today
this branch buys *visibility* and calls it a gate: it makes a lane push run the real suite and lets that suite's red
merge. Cost: one ruleset edit, reversible in one API call, no new file. Safe to do now — the phantom nightly has **0
check runs**, so it cannot be required and cannot deadlock a PR.

*Second, cheaply:* a 6-line test that asserts `verify.yml`'s `push.branches` set and `nightly.yml`'s absence of `push`,
which is the only thing that stops §3 recurring. Named, not built — outside this review's mandate.

## Commands run (child rc)

`git worktree list` · `git log/diff/show cdeefdeb0..HEAD -- .github/` 0 · `git grep -n -A6 '^on:'` 0 ·
`git show <sha>:.github/workflows/nightly.yml` 0 (×5) · `gh run list --workflow nightly.yml --limit 80` 0 ·
`gh run list --workflow verify.yml --limit 15` 0 · `gh run list --workflow audit.yml --limit 50` 0 ·
`gh run view 49480082059/49493473581/49469677413` 0 · `gh api …/runs/<id>/jobs` 0 · `gh api …/runs/<id>` 0 ·
`gh api …/workflows` 0 · `gh api …/branches/main/protection` → **404** · `gh api …/rulesets` 0 ·
`gh pr checks 129` 0 · `gh pr view 129 --json headRefOid,statusCheckRollup` 0 · `gh pr view 128 --json` 1 (hint on stdout) ·
`gh pr list --head lane/ci-triggers` 0 · `make -n verdict` 0 · `git grep 'branches' -- harness/tests scripts harness/bin` 0 ·
`pytest harness/tests/test_verification_workflow.py -q` **39 passed, 0.61 s, memguard 2000 MB / 300 s, peak 77 MB** 0.

**Only read, not run:** `workflow_dispatch` for either file; any Actions run; `make verdict` itself (dry-run only);
`make verify-static`, `verify-fast`, `verify-full`.
