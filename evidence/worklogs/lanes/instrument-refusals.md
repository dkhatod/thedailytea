# Lane instrument-refusals — instrument says NOT MEASURED when its dependency is absent

## LOG

```
# first move (routed): make lane-start LANE=instrument-refusals
$ make lanes CLAIM="harness/core/selftest.py harness/bin/tdt_test_visibility/ harness/tests/" LANE=instrument-refusals
[error] a claim covers at most 5 paths of code, and 126 were given (121 over)
# claim narrowed to the six files this lane edits (below)

$ command -v rg            -> (this lane's shell PATH) /Users/dkat/.pi/agent/bin/rg
$ PATH=/usr/bin:/bin:/opt/homebrew/bin command -v rg -> absent   # the honest machine state
$ PATH=/usr/bin:/bin:/opt/homebrew/bin make selftest
```

## State

- next command: reproduce P0-1 red with a PATH that has no `rg`
  (`PATH=/usr/bin:/bin:/opt/homebrew/bin make selftest`), then P0-2 red
  (`TDT_COVERAGE_NIGHTLY=1` + `schemathesis_settings`).
- open question: which rc should a `NOT MEASURED` row carry — the page's
  existing `exit 1` (a finding, like a timeout) or a new one? Chose **1**:
  `exit_code()` returns 2 only for a dirty tree, and a check that did not run
  is not green.
- last thing that worked: `make lane-start` + worktree at /tmp/wt-ref.
