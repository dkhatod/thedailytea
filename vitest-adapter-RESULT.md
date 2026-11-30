# Vitest evidence adapter — implementation result (TASK-DK0429, resume)

Next action: independent re-review of the three closed NO-GO findings; this
report claims `ADAPTER_ACCEPTED` readiness, not acceptance itself. No gate,
PR, tracked edit or commit was made.

## Findings closed

1. **Real reporter name mismatch (P0).** The built-in JSON reporter space-joins
   `fullName` and omits `location`; collection uses ` > `. `vitest.py` now
   derives the match name from `ancestorTitles + title` with ` > `, ignores
   JSON location, and detects duplicate JSON identities. A captured real-shape
   fixture (`fixtures/real-shape/`, from the independent NO-GO evidence, with
   `<ROOT>` rebound and the private hostname replaced) is exercised end to end
   through `observe run`/`show`. It produces `green`, `passed=2`, `not_run=0`.
2. **Bound unhandled errors (P2).** `unhandled_error` is a red reason when the
   native reports are otherwise bound and consistent; any other issue still
   returns `unknown`. The unhandled count now contributes to `counts.failed`
   and the structured first failure stays `UNHANDLED_ERROR` with no body.
3. **Version binding (P2).** Vitest and Vite versions are read from installed
   `node_modules` (`frontend/node_modules` first, then cwd), Node from `node
   --version` or an explicit `TDT_VITEST_NODE_VERSION` fixture override. They
   are folded into the run's `binding_id`, recorded in `manifest`/summary as
   `runner_versions` plus a `versions_digest`, compared at execute against the
   discovery run, and rechecked by `show`. Drift is `unknown`; discovery reuse
   is refused. No new dependency was added.

## Change size

- `vitest.py` 590 lines, `vtsummary.py` 389; `options.py` 79.
- `cli.py` 679, `summary.py` 625 (both under the 700-line ceiling);
  `common.py` and `observe` are unchanged.
- Dev-only `evidence/vitest-visibility/`: `test_adapter.py` 308 (14 cases),
  `test_falsifiers.py` 262 (15 cases), `fixtures/` 617 lines including the
  captured real-shape files and `raw/` logs. No Playwright fixture was edited.

## Red / green evidence

RED after adding the four new tests, before implementation, under the same
2000 MB / 180 s guard: **6 failed, 23 passed** (`raw/red-resume2.log`). The
failures were the P0 real-shape case, the bound-unhandled verdict and the four
version assertions. An earlier red run
(`raw/red-resume.log`) showed version drift masked by `candidate_hash`; the
fixture now keeps version files gitignored so the version finding stands alone.

GREEN on the final revision, all from repo root with `env -u TMPDIR`, absolute
`TDT_OBSERVER="$PWD/harness-local/test-visibility/observe"` and
`harness-local/agent-workflow/memguard.sh 2000 180`:

| Suite | Result | Peak | Log |
|---|---|---|---|
| Vitest fixtures, `-p no:randomly` | 29 passed, rc 0, 12.91 s | 46 MB | `raw/final-29-fixtures.log` |
| Observer + Playwright regressions (39) | 39 passed, rc 0, 26.05 s | 46 MB | `raw/final-39-regressions-resume.log` |
| Exact frozen Playwright suite (22) | 22 passed, rc 0, 54.89 s | 46 MB | `raw/final-22-frozen-resume.log` |

No guard kill. The known nested `child setpgid` notices may appear in the 22/39
runs; both returned 0.

## Real built-in execute (dev-only, final revision)

Temporary git repo `/tmp/vt-accept-fix-4RlrCn` with one committed two-test
`describe` file and a symlinked installed `node_modules`. Both commands ran
from that repo with `env -u TMPDIR`, the observer's absolute path and the
guard inside the observed command:

```sh
observe run vt-real-discovery --runner vitest --vitest-mode discovery -- \
  memguard.sh 1500 120 sh -c 'cd <fixture> && <vitest> list --json="$TDT_RUN_DIR/native/vitest-list.json"'
observe run vt-real-execute --runner vitest --vitest-mode execute \
  --input discovery=<pinned discovery run>/native/vitest-list.json -- \
  memguard.sh 2500 300 sh -c 'cd <fixture> && <vitest> run --reporter=json --reporter=junit \
    --outputFile.json="$TDT_RUN_DIR/native/vitest.json" \
    --outputFile.junit="$TDT_RUN_DIR/native/vitest.junit.xml"'
```

Discovery: rc 0, `indeterminate` (`raw/final-real-discovery.log`). Execute:
rc 0, child exit 0, `green`, `passed=2`, `not_run=0`, `unknown=0`, `issues=[]`,
versions `vitest 5.0.3 / vite 8.3.4 / node v26.13.1`, guard peak 2 MB, no kill
(`raw/final-real-execute.log`, `raw/final-real-evidence/guard-stdout.log`).
`observe show current --json` still returns `green` with `summary_md.status=ok`
(`raw/final-real-show.json`). Native reports, manifest, summary and text are in
`raw/final-real-evidence/`. An earlier attempt was correctly refused as
`vitest discovery candidate drift` because a log file landed untracked in the
fixture; logs were moved outside and the run repeated
(`raw/real-execute-blocked-candidate.log`). This is a setup finding, not an
adapter result.

## Final SHA-256

```text
1efeb8416a553a63c20cffb3be29b0bff8f7dcd7bad0c013511c23c3bd46cea8  options.py
cb4696d3e9a50411f48955d843fdfb6ca976c0e347f30418a22fa76dedeb66d4  common.py
92238cd205dc06c2ce960ee9b9741ca6ebea9d88bde103d651b5743b3817c2cb  cli.py
741f92fbb3f5c7fc472eaf0a82d15e296f25a72d9c9a1472db303c1469119aae  summary.py
8e53fc01c405f06955147a70df0043f7b00cc3e373661a29412ac83027c07e23  vitest.py
d0ef79a5044a82260490115d8635c9204e1d850f39ac09bdc2a99ee0540fda25  vtsummary.py
fbe12a45fd0b096aa15ff33f81c75bb4539aef0922ea413a127668f0477b119c  test_adapter.py
c25e4f508cc90edc514153028175e526ada32a0b7414601cdb11899123d464fe  test_falsifiers.py
513f01a6fbc70388f3f44bac901652ccd67d3061895c671af6f3fc38b2655142  vitest_fixtures.py
7c66ffc429ca7099960fd8a6823f77c4a186aacfc5f33753196d8798dcfd22a2  vitest_harness.py
```

`observe` is unchanged (`368ed10d…`).

## Not proved

No full frontend suite, real candidate, browser, DB, OpenAPI, Docker, visual
verdict, gate or PR. Only one real two-passing-`describe` execute was
repeated; real skip/todo, hook error, unhandled error, retry and interruption
shapes remain synthetic. The adapter does not clear `svelte-check`,
Playwright, drift or harness lanes. `make verify-fast`, `verify-full`,
`check-sizes` and CI were not run. Ruff on the two new modules leaves the
retained `native.py` pattern `S314` for `xml.etree.ElementTree`; dev-only tests
retain style warnings. No custom reporter, cache or dependency was added.

## Viewed / feedback

Viewed the NO-GO review and RESULT, its captured native reports, the contract,
all owned modules, both test files, fixtures and raw logs. Manager questions
on retry/orphan verdicts remained unanswered; conservative defaults stand.
Keeping mutable logs outside a hashed fixture repo avoids a false candidate
drift. The absolute observer path remains required in delegated test commands.
