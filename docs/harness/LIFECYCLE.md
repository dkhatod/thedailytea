# Lifecycles: how long work takes, and whether what landed stayed green

**TL;DR:** `make life` derives four event types from records that already exist and prints one page
— lead time, change-failure, wip age — where a missing end is `NOT MEASURED`, never `0`, and a
derived row is labelled `backfilled` and kept out of every total. A run covers a landing only while
its sha is reachable, so `make land-gate ARGS="--sha <merge>"` is how `covered_by_gate` rises. Both
are declared non-gates in `make explain`; the life tests are three files, one per behaviour.

`make life` prints one page over `<shared checkout>/.cache/tdt-visibility/events.jsonl`. It exists
because the other instruments answer different questions: `make reds` says *what is broken*,
`make scorecard` says *what the harness costs and whether anyone uses it*, and the work logs say
*why*. None of them can answer the owner's two: **how long a lane takes** and **whether a landing
stayed green**. Both need a lifecycle, so the log holds exactly four event types and nothing else.

```json
{"type":"lane.claimed","lane":"scorecard","ts":"2026-12-14T20:08:13Z","sha":"3796715a","paths":["…"],"cwd":"…"}
{"type":"lane.green","lane":"scorecard","ts":"…","sha":"…","base":null,"run":"…","stage":"verify-fast"}
{"type":"landing.merged","lane":"scorecard","ts":"…","merge_sha":"…","branch":"lane/scorecard","commits":9}
{"type":"test.regressed","lane":"x","node":"harness/tests/test_life.py::test_the_four_types_come_from_the_four_sources","ts":"…","sha":"…","introduced_by":null}
```

Every row also carries `schema`, `evidence` (`primary`/`inferred`), `backfilled` and `missing[]`.
An absent field is `null` **and** named in `missing`; nothing is filled in with a plausible value.

## Where each row comes from (no new instrumentation)

| row | source | why it is the owner of that fact |
|---|---|---|
| `lane.claimed` | the claim ledger, `<git-common-dir>/tea-lanes/*.json` (`make lanes CLAIM=…`) | written at claim time, and the only record of when a lane started |
| `lane.green` | the lake: the first run on the lane's **branch** whose scoped gate passed | the run wrote it when it happened; the branch, not the worktree path, is what survives |
| `landing.merged` | `git log --merges`, lane from the `land(lane/x): … — N commits` convention | the merge commit is the landing; the convention is what makes it a *lane's* landing |
| `test.regressed` | the lake's `passed` → `failed` flip for one `nodeid` | the node id is the lake's own, so the row names a real test |

Append-only: a correction is a new row, never an edit. Re-deriving the same sources writes
nothing, so the printed cut **cannot move on a rerun** — that is what makes a number reproducible:

```
cut sha256 11a9a37a5f5caf328b229fe741f26889b308f03fdb20df38b3bd7ccd1e07a9ca · 15678 B · schema 1
```

## The three rules the page keeps

1. **A missing end is `NOT MEASURED (… excluded: k)`, never 0.** A lane with no `lane.green` has an
   unknown lead time; `0.00 h` would claim it landed the moment it claimed, and every later
   aggregate would inherit that lie. The exclusion count is part of the number, in the same line:
   a p50 over 2 of 8 lanes and a p50 over 8 are different facts.
2. **`backfilled` rows are quarantined.** A row is `backfilled: true` when the deriver *inferred*
   it: a merge whose lane came from a branch name (`Merge branch 'lane/x'`, a PR URL) instead of
   the land convention, or a claim reconstructed from a branch's first commit. Those rows stay in
   the file and are excluded from every total, with the count on the page (the claims register's
   rule, applied to events).
3. **p95 only at n ≥ 5.** Three lanes have no distribution; the page prints `n<5, not reported`
   rather than a number dressed as a quantile.

## Change-failure counts *covered* landings, and says how they were covered

The denominator is landings with a primary row **and** a later gate run whose sha contains the
merge (`git merge-base --is-ancestor`) **and whose sha a ref actually reaches**. Anything else is
`unknown`, not green, so `0 regressions / 0 covered landings` prints `NOT MEASURED`; with coverage
it prints `1 regressions / 1 covered landings = 100%` and names the top three nodes with their sha
and the one landing between the green run and the red one. Two candidate merges are not an
attribution: `introduced_by` is `null` and `missing[]` says so. A red whose node was never observed
green is a **first red**, counted and excluded — it is not a regression.

Reachability is part of coverage because ancestry is not: `merge-base --is-ancestor` answers for a
commit that no ref reaches, so an unreachable object "covers" every landing below it — and then
`git gc` deletes the object and the coverage with it, leaving a quoted rate behind. One git call
decides it per sha, `git rev-list -n 1 <sha> --not --all` (prints the sha when no ref reaches it,
prints nothing when one does, exits 128 when the object is gone), and a sha that fails it covers
nothing whatever its ancestry.

The line carries four numbers, because a rate needs its floor:

```
Change-failure  0 regressions / 15 covered landings = 0%  (covered_by_gate 6 · covered_by_lake 9
                · unknown 0 · observed red 1 · 15 landings in 30 d, first reds excluded 6)
```

- `covered_by_gate` — a gate run recorded **at** the merge sha: somebody measured exactly the tree
  that landed.
- `covered_by_lake` — a later run whose history contains the merge: a superset, and the weaker fact.
- `unknown` — no reachable run of either kind. `vanished` landings (coverage that existed and named
  a sha no ref reaches) get their own line: `N landing(s) had coverage only from a sha no ref
  reaches, so git gc deletes it: unknown, not green`.
- `observed red` — covered landings where **no** run containing the landing ever passed. Coverage is
  an observation, not a pass; without this count `0 regressions / N covered` over red runs reads
  like a healthy tree.

Where a landing has both a run at its sha and a later one above it, the stronger evidence wins
regardless of wall-clock order: a passed run outranks a failed one, and a direct run outranks an
ancestor.

### What this page printed when the rule arrived (2026-12-14)

Measured, so the next reader can tell drift from design. Before: `0 regressions / 9 covered
landings = 0%`, all 9 covered by **one pair of unreachable shas** on branch `lane/proof`
(`e598a72fd…`, `2f7e90833…`, commits titled *"one empty commit, standing for work worth landing"*).
After six `land_gate.py` runs at the queue3 and queue4 merge commits: `0 regressions / 15 covered
landings = 0% (covered_by_gate 6 · covered_by_lake 9 · unknown 0 · observed red 1)`, and in a
scratch clone where `git gc --prune=now` deleted both proof shas the line and the cut
(`sha256 23916b6b…`, 24 771 B) were **identical** — while the ancestry-only code on the same input
fell to `NOT MEASURED`. The one `observed red` is `514c5eba6` (harness-audit), whose tree
introduces a size failure in `scripts/explain_targets.py`; it is reported red and left red.

## What it cannot see

- **A pruned claim is gone.** The ledger keeps a lane's current claim and prunes at TTL, so a lane
  that landed an hour ago may have no `lane.claimed`. That gap is what the partial-lifecycle line
  reports (`32 of 32 lane(s) have a missing end`), not a reason to invent a start time.
- **The lake is gate runs, not landings.** Its 15 gate runs over 2 days cannot cover 5 landings
  that nobody ran afterwards; the page says `0 of 5 attributed landings` rather than `0%`.
- **An unreachable run covers nothing, so it cannot be cited.** A run whose sha no ref reaches is
  refused: the coverage would not survive `git gc`. The price is real — a run recorded on a
  throwaway branch disappears from the denominator — and it is the price of a number that keeps its
  meaning tomorrow. To give a landing durable coverage, run the gate at the merge sha itself
  (`scripts/land_gate.py`), which is a commit on a ref by construction.
- **A landing covered by ancestry was covered by a superset.** `covered_by_lake` means a later run
  contained the merge; the run also contained everything landed after it, so it says less about
  that one landing than `covered_by_gate` does. The split is on the line for that reason.
- **Unattributed merges are never assigned.** 55 of tonight's 79 merges in 30 days carry no lane
  name; a merge is not matched to a lane by path overlap.
- **`wip` reads this clone's branches only**, and "landed" means "an ancestor of the integration
  ref" (`origin/land/queue`); a branch on another machine is not counted as wip here.

## Use it, then check it

```
make life                      # derive, append what is new, print the page and its cut
make life ARGS=--json          # the same facts as one object, for a trend line
make life ARGS=--no-append     # render what the file already holds, write nothing
uv run pytest harness/tests/test_life.py harness/tests/test_life_page.py \
                harness/tests/test_life_coverage.py -q   # 28 tests, one file per behaviour
```

Exit 0 means the page was produced; **2 means it measured nothing** (no log, or no lake and no git
answer) and says which. It is a declared non-gate in `make explain`: the answer is in the page, and
a missing end is a reading, not a failure — making it red would teach a lane to hide the lane it
lost.

**No `git` on the host is that second case, and it used to be a traceback.** `proc.run` caught only
`TimeoutExpired`, so every reader here raised `FileNotFoundError` out of `subprocess` — an absence
that is invisible on the machine that has the tool (LAW-QUEUE 47). Now `proc.Ran.missing` (127, the
shell's own convention, and no shell is used here) carries an absence as data, `Ran.unavailable`
adds 126 (found, not executable) to the same answer, and `proc.run`'s one `except OSError` keeps
no host's errno on the path to a caller as a traceback. The page refuses
first with `life: NOT MEASURED (no git)` and exit 2 — because every event on it is read from git, and
a page of zeros is a measurement of nothing. The same guard covers a **ledger file that is `null`**:
`read_claims` skips a row that is not an object, as `read_events` already did 250 lines away, instead
of passing `None` into `claim_rows`.

## Giving a landing coverage that lasts

```
make land-gate ARGS="--sha 965ad0f4d"                  # base defaults to the landing's parent
make land-gate ARGS="--sha 965ad0f4d --base 1084f1eaa --json"
make land-gate ARGS="--sha 965ad0f4d --keep"           # leave the checkout to re-read
uv run python scripts/land_gate.py --sha 965ad0f4d     # the same, without make
```

It opens a detached worktree at the merge commit and runs that tree's own integration gate there --
`explain` (the catalogue's census), `check_sizes --changed`, `static_delta --base` -- under
`observe run land-gate`, which records the run row. The sha is the merge commit, so the coverage is
`covered_by_gate` and survives any prune. It **refuses** a sha no ref reaches rather than gate the
wrong tree: refusing is a red row, and a red row is honest. A landing whose tree will not open, or
whose gate is red, is reported that way and stays red -- a size budget is never re-recorded to turn
the row green.

`make land-gate` exits 0 when every gate is green, 1 when one is red (and names which), 2 when
the sha cannot be gated at all. A run that measured nothing — a mistyped script name, an empty
worktree — lands as red, which is the point: the only unacceptable answer is green. The checkout is
removed after the run (a fresh one costs ~2 s from the wheel cache); `--keep` re-reads it, and six
kept checkouts are ~4.5 GB.

It is a declared **non-gate** in `make explain`, one step removed for the same reason `make life`
is: a red here names an already-merged landing's health, never a call on the tree you are holding,
and the answer a caller acts on is the row it records rather than the exit code.

The life tests are three files because they own three behaviours — the deriver
(`test_life.py`), the page it feeds (`test_life_page.py`) and the coverage the lake answers
(`test_life_coverage.py`) — and the fixtures they share (`harness/tests/lifefix.py`) go through
the real `life_derive.row` and `life.page`, so a fixture cannot drift from the row contract it
stands in for.
