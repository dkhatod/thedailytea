# nightly-phantom — work log

**Wall clock:** 2026-12-15T03:32:50-05:00 → 2026-12-15T03:41:00-05:00   **Commands:** ~48   **Guarded seconds:** all under 2 s (one 43-test pytest, 0.6 s; peak 76 MB)
**Tip at start:** 4b98efb9e   **Tip at end:** 4b98efb9e +2   **Files touched:** 3 (1 workflow, 1 test, this log)

## LOG

```jsonl
{"t": "2026-12-15T03:32:50-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~03:33", "stamp": "observed", "cmd": "git worktree list --porcelain", "exit": 0, "why": "74 worktrees; land/final5 already held by /tmp/wt-l4, so a NEW branch from it"}
{"t": "~03:33", "stamp": "observed", "cmd": "git coworktree add -b lane/nightly-phantom /tmp/wt-np land/final5", "exit": 0, "why": "lane at 4b98efb9e, harness-local shared"}
{"t": "~03:34", "stamp": "observed", "cmd": "make lane-start LANE=nightly-phantom && git commit", "exit": 0, "why": "stub 67b851ec4 before the first probe"}
{"t": "~03:35", "stamp": "observed", "cmd": "gh api repos/.../actions/workflows --jq '.workflows[]'", "exit": 0, "why": "LEAD 1+5 REFUTED: 402975943 state=active; one workflow named nightly, one path"}
{"t": "~03:35", "stamp": "observed", "cmd": "gh api repos/.../actions/runs/49492429772", "exit": 0, "why": "the run object: name = the PATH not `nightly`, run_started_at == updated_at, run_attempt 1"}
{"t": "~03:36", "stamp": "observed", "cmd": "gh api .../runs/49492429772/jobs --jq .total_count", "exit": 0, "why": "LEAD 2: 0 jobs"}
{"t": "~03:36", "stamp": "observed", "cmd": "gh api .../check-suites/133785694987/check-runs", "exit": 0, "why": "LEAD 2: 0 check-runs in the run's OWN suite (the 6 on the commit are verify.yml's)"}
{"t": "~03:37", "stamp": "observed", "cmd": "gh run view 49492429772", "exit": 0, "why": "GitHub's own words: 'This run likely failed because of a workflow file issue'"}
{"t": "~03:37", "stamp": "observed", "cmd": "curl the run HTML page (1 request)", "exit": 0, "why": "THE CAUSE, quoted verbatim: Line 528, Col 33: Unrecognized named-value: 'runner' ... runner.temp"}
{"t": "~03:38", "stamp": "observed", "cmd": "yaml.safe_load with a duplicate-key loader, 49db40b0c", "exit": 0, "why": "LEAD 6 REFUTED: name=nightly, 8 jobs, on={schedule,workflow_dispatch}, no duplicate key, parses clean"}
{"t": "~03:38", "stamp": "observed", "cmd": "git rev-parse 4b98efb9e:... vs gh api contents?ref=land/final5", "exit": 0, "why": "LEAD 4 REFUTED: cd7ebd19e93 both sides — GitHub's bytes are git's bytes"}
{"t": "~03:38", "stamp": "observed", "cmd": "git show --stat for 5 phantom shas", "exit": 0, "why": "none of them touches nightly.yml, so no file-change validation event explains the run"}
{"t": "~03:39", "stamp": "observed", "cmd": "gh api workflows/402975943/runs?per_page=100 pages 1+2", "exit": 0, "why": "144 runs: 101 name==path 0.0s push=failure, 43 name=='nightly' ~380s schedule"}
{"t": "~03:39", "stamp": "observed", "cmd": "git log -S'SCHEMATHESIS_COOKIE_FILE: ${{ runner.temp }}'", "exit": 0, "why": "CORROBORATION: 682d87b6a 20:57:27Z; earliest phantom 20:57:31Z, head_sha 682d87b6a"}
{"t": "~03:39", "stamp": "observed", "cmd": "pytest harness/tests/test_workflow_contexts_are_valid.py (RED, before the fix)", "exit": 1, "why": "named nightly.yml:528 jobs.schemathesis.env uses `runner`; verify.yml+audit.yml green"}
{"t": "~03:40", "stamp": "observed", "cmd": "edit nightly.yml: job env -> step env on mint + fuzz", "exit": 0, "why": "default_cookie_header() returns '' when the var is unset, so deleting the line would run the fuzz unauthenticated"}
{"t": "~03:40", "stamp": "observed", "cmd": "pytest the new file + test_verification_workflow.py", "exit": 0, "why": "GREEN: 43 passed (4 + 39 neighbour, incl. the schemathesis ordering test)"}
{"t": "~03:41", "stamp": "observed", "cmd": "ruff check/format + check_sizes --changed land/final5", "exit": 0, "why": "clean; 0 over budget, 0 over ceiling"}
```

## 1. Where I started, and why there

The brief's first lead — workflow `state` — was the cheapest falsifier, so it went first,
with the name-collision check because both are one API call. Both refuted in the same
response: `402975943 | active | nightly | .github/workflows/nightly.yml`, one file, one name.

## 2. The recon that paid, and the recon that did not

Paid: the **run object compared to a working run**. `name` was the file path for 101 runs and
`nightly` for 43. `name == path` means GitHub never read the `name:` field, so it never parsed
the file — that one field predicted the cause before I had any error text.

Did not pay: reasoning about triggers. Every ref declares only `schedule` +
`workflow_dispatch`, so no push trigger exists to mismatch; the run is not an event firing,
it is GitHub reporting a broken file. The brief's guard idea (declared `on:` vs observed
events) would have been green on all 101 phantoms.

## 3. Decisions, and what decided them

- **Keep the cookie in `runner.temp`, moved to step level** rather than deleting the line.
  `default_cookie_header()` returns `""` when `SCHEMATHESIS_COOKIE_FILE` is unset; only
  `mint()` has a default write path. Deleting the one line would have made the file valid
  AND silently run the contract fuzz unauthenticated — a green job proving less.
- **A new test file, not a block in `test_verification_workflow.py`** (973 lines, already
  over the ~700 Python ceiling). One responsibility: context scope validity.
- **`runner`/`steps` only** as the forbidden set. Every other context is legal in *some*
  job-level block, so a wider table would be a false-positive machine on a valid file.
- **Parametrize over every file in the directory**, not `*.yml`: a `.yaml` workflow the glob
  skipped would be the same absence-as-fact this file exists to catch.

## 4. Dead ends, with their price

- **Disabled workflow** (lead 1): 1 call, refuted.
- **Name collision** (lead 5): free, same call, refuted.
- **File at the pushed commit differs** (lead 4): the sha comparison proved bytes identical;
  then `git show --stat` on five phantom shas proved *none of them touches the file*, which
  killed the "validation fires on file change" story I had been building. ~4 commands.
- **YAML duplicate `on:` / job-level `if` that can never be true** (lead 6): a duplicate-key
  loader over the real bytes, refuted. The file parses; PyYAML was never the issue and could
  never have been — this is a *semantic* context rule, which is why it survived every local
  check for two days.
- **A local GitHub-accurate linter**: `actionlint` and `yamllint` are not installed and
  installing one is a dependency decision I would not make in a read-only lane.

## 5. What I could not find

The exact phrase of the validator's rule in GitHub's docs for *why* the run exists at all on
a push. The observable is unambiguous (101 runs, eight branches, every push, from the second
the invalid byte landed) but "GitHub re-validates branch workflows on push and reports the
failure as a run" is my description of that behaviour, not a quoted rule.

## 6. Where I waited

Nowhere. Every fork was settled by a command, and the two that were not — where the cookie
should live, whether to add a runtime 0-job detector — are named in §7 and in the report
rather than decided.

## 7. What I would delete, and what I would keep

Delete: nothing from the tree. The `# SCHEMATHESIS_COOKIE_FILE is named per step` comment is
the one durable sentence preventing a re-collapse to job level.

Keep for the manager: a *runtime* complement (fail when any workflow run has 0 jobs) is the
only thing that catches this class whatever its cause, but a new CI job with `actions: read`
is a scope change, so it is proposed, not built.

## 8. What I would tell the next lane, in three lines

A red run with `total_count: 0` jobs and a `name` that is the workflow's **path** is not an
event: it is GitHub refusing to plan the file. `runner` and `steps` exist only inside a step,
and one use in a job-level `env:` costs every run on that branch. Compose the trigger question
only after the file's validity question, or you will chase an event that never fired.

## 10. Tools I did not use, and why

- `make find` — `not_used`: recon was checked directly (`git grep -l -i nightly` over
  `harness-local/agent-workflow/`, no hits) before any fact was derived from the API.
- `make explain` — `not_used`: no harness target changed. The guard is a pytest file inside
  `harness/tests` that `verify-fast` already collects, so there is no census row to prove.
- `make cost` — `not_used`: the heaviest measured command was 43 tests in 0.6 s at a 76 MB
  peak, and every shell call carried `alarm shift` under `memguard.sh`.
- `make verdict` — `not_used`: the classification came from GitHub's own annotation and the
  run-object census, never from which tests ran.
- `make lanes` — `not_used`: the brief named `git worktree list --porcelain` as the read, and it
  printed 74 worktrees; `land/final5` was already held by `/tmp/wt-l4`, so this lane branched
  from it instead of checking it out.
