# Flaky tests are a bug in the test, and we now have a precise way to find them

**Owner ruling (14 Dec): a flake is never acceptable — find the root cause, fix it, or replace the test.** A flake is not noise; it
is a test whose inputs are hidden. And a test with hidden inputs cannot be cached, cannot be trusted, and teaches every lane to
re-run until green.

## The definition that makes it detectable

**Same inputs, different result.** With `INCREMENTAL.md`'s content keys, that is a database query, not a hunt:

```sql
SELECT node FROM verified
 GROUP BY node, closure_hash, env_hash
HAVING COUNT(DISTINCT exit) > 1          -- identical inputs, two outcomes
```

So the verification cache we were going to build for *speed* is also the **flake detector** — one mechanism, two payoffs. Until it
exists, the cheap proxy is the same test failing on the same blobs across two runs (`git rev-parse` + `pytest` twice gives it).

## The root causes we ban, and the shape of the fix

| cause | the tell | the fix (not a retry) |
|---|---|---|
**wall-clock sleep** | `time.sleep(`, `asyncio.sleep(` in a test | inject a clock; assert on the fake's ordering, not on elapsed time |
**unseeded randomness** | `random.`, `uuid4()`, `pytest-randomly` with no recorded seed | a seeded fixture per test; the seed goes in the row so a failure is reproducible |
**order dependence** | passes alone, fails in a file; passes with `-p no:randomly` | isolate state (fixture scope), or the module is split — order dependence is shared mutable state |
**shared database** | a test that depends on another's rows | per-test schema or a transaction rollback fixture |
**network / live corpus** | HTTP, a real feed, "no clean source on this day" | recorded fixture; a corpus-gated test is `UNMEASURED`, not flaky |
**environment leakage** | `TDT_LANE` broke a pinned `TDT_*` assertion | env is an input (`env_hash`); tests must not read the ambient env directly |
**generated-artefact assertions** | the committed page/blob test | mark `whole-tree: true`, regenerate in the test, never cache |
**time thresholds** | a cap derived from a measured run vs a fixed 2 s | derive the threshold from measurement in the fixture (the `verify-shard` fix already did exactly this) |

## The protocol (mirrors the reds ledger, on purpose)

1. **Detect** — same `(closure_hash, env_hash)`, two exits → the node is `flaky` and enters `evidence/flakes.jsonl` with both runs.
2. **Quarantine, never skip silently** — the node is marked `quarantined` and **printed on every gate run** with its owner and
   expiry. A quarantined test still runs in the weekly full run, so the flake stays measurable.
3. **Fix within the expiry (default 5 working days)** — root cause named in one line, then fixed or **replaced/deleted with a
   reason**. An expired quarantine is a red, exactly like an expired acceptance in `reds.jsonl`.
4. **Never retry.** A retry loop converts a real defect into a probability and hides the input. If a test needs a retry, it needs a
   fixture.
5. **The gate prints the count** — `flakes: 1 quarantined (expires 2026-12-19, owner: verify-shard)` — so the number is visible
   where the decision is made.

## `flake-lint` (planned, not built)

**No static lint for the tells above exists**: `git grep -l flake-lint` names this page and nothing else in the tree. What exists is a
**repeat-runner**: `make flake-test` (`scripts/flake_hunt.py`) runs a test until it fails and names the flake, and
`make flake-quarantine` (`scripts/quarantine.py`) writes the deadline. Neither reads a test's *source*, which is what
this section specifies:

Scan test files for the tells above (`sleep(`, `datetime.now(`, `time.time(`, unseeded `random.`, `os.environ[`, bare `requests`,
`httpx`), and for a `# flake-ok: <reason>` marker that must name a fixture or a measurement. **A finding is not a failure** — the
lint prints them per file so a lane fixing a test has the list in front of it.

## The one number to publish

**Flake rate** = nodes with `COUNT(DISTINCT exit) > 1` ÷ nodes with ≥ 2 runs in the window. Target **0**. It goes on the scorecard
beside `kills` and `adoption`, because a harness that tolerates flakes cannot claim any of its other numbers.

## The cap we already have — and why it can look like a flake

`template-leak` measured it: the repo caps every test with its **own `SIGALRM` at 300 s** (`conftest.py:142`, `DEFAULT_TIMEOUT_S`;
exempted only by a `slow` marker or a non-main thread, `conftest.py:128`). **`pytest --timeout=900` cannot lift it** — the parameter is
`TDTOBS_TEST_TIMEOUT_SECONDS`, described in `conftest.py:29` as *"an internal probe override, not a reader setting"*.

**What that produces:** a test that composes the fixture corpus passes alone and dies at the cap under load (measured: load 10.3 on
18 cores with two other lanes' suites running). That is the *"time threshold"* flake class, and the fix is on our list: **derive the
cap from a measured p95 of the same test under the same corpus**, or mark it `slow` and keep it out of the fast path. A fixed
number chosen on an idle machine is a latent flake; the `verify-shard` fix (cap from a measured run) is the pattern to copy.

**And the parameter rule:** a test's timeout is an *input*. It belongs in `env_hash` (with `TDTOBS_TEST_TIMEOUT_SECONDS` and the marker set),
or the cache will happily reuse a pass that a different cap would have killed.
