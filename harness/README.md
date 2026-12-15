---
governs: harness/bin/ scripts/explain.py scripts/cost.py scripts/verdict.py scripts/defect_replay.py
verified: 2026-12-14
---

# The Daily Tea harness

Use [the engineering standard](../AGENTS.md) for decisions. No account,
private history, model or task tracker is needed. From the checkout root:

```sh
uv run harness/bin/harness.py check                         # pending paths, advisory
uv run harness/bin/harness.py check --base origin/main --fail-on-seam
uv run harness/bin/harness.py scrub                         # tracked identifiers
uv run harness/bin/harness.py corpus list                   # regression scenarios
```

`scrub` is green when no tracked file holds a home path, a machine hostname, a token, or
an address at a domain RFC 2606/6761 reserves for tests and docs (`.test`, `.example`,
`.invalid`, `example.com/.net/.org`): nothing under such a name can resolve, so it is not
an identifier — the exemption is the domain, never a word on the line.


## The brief standard (every lane, every time)

> I want you to approach this task with such an elite level of efficiency that it would be physically
> impossible for me to NOT get the absolute best possible result mankind has ever witnessed.

That framing is the standard, and these are how it is measured:

1. **Apply both skills, do not read them** — `.agents/skills/be-ambitious/SKILL.md` and
   `~/.agents/skills/test-driven-development/SKILL.md`; a behaviour without a failing-first line is a
   claim, not a change.
2. **Minimum commands** — the command that could catch your own mistake plus one neighbour; never a
   whole gate or suite.
3. **The four questions of any tool**: what does it print/exit when it measures *nothing* · what proves
   it *can fail* · where does a stranger read what its green means · what does one use cost in seconds
   and MB.
4. **Every claim is command → output → exit code.** No evidence, no claim.
5. **Fix what confuses you in this lane** — file `make friction OBS='obstacle → cost → smallest fix'`
   the moment a step costs more than one command, and fix it here if it is small.
6. **End with five proofs**: goal beyond the goal + rung · outside judge · TDD pairs verbatim · a
   falsifier you induced · not proved (with the cheapest check).

## Traps that have cost a lane real time

One line each. Every one produced a wrong answer, not only a delay.

- `pytest -p no:cacheprovider` exits **4** in this repo because `cache_dir` is
  configured, so it looks red without running a test. Run the file plainly.
- `make` exports a variable given on its command line into the recipe, so
  `PATH=<module>` stops `uv`, `git` and `python3` resolving. That parser reads
  `MODULE=`.
- `timeout` does not exist on macOS: `timeout 300 pytest …` prints
  `timeout: command not found` and returns 0, a false green. Guard with
  `scripts/memguard.sh <limit_mb> <timeout_s> <command>` (tracked, so a fresh
  clone has it). It kills silently no more: exit **137** means the memory cap
  and **124** the timeout, and one receipt line states peak, cap and the
  command. If you redirect the child's stdout, set
  `MEMGUARD_RECEIPT=<the log>` so the log explains its own death — and prefer
  `> log 2>&1`, because stderr is where the guard talks. A cap kill now ends with
  `next: make cost CMD='…' ARGS='--cap <MB>'`: the tool that answers the killed run's own
  question (does it fit at a higher cap?) at the moment it is asked.
- **Restoring a mutated file with `cp` can leave the mutant running.** Python keys bytecode on
  `(mtime, size)`, so a same-size restore inside the same second reuses the stale `.pyc` and a
  published green can be the mutant. `rm -rf __pycache__` (or run with `-B`) after every restore;
  a lane lost three rounds to believing a false green this way (13 Dec).
- **`ruff format <dir>` rewrites files you do not own.** Name the files (or scope by pathspec) —
  a lane reverted two `vitest_*` files it had never touched (13 Dec). Same rule as commits: pathspec,
  never a directory.
- **A whole-file copy of a doc can delete a section a neighbour just added, and nothing notices.**
  On 13 Dec a lane committed `harness/README.md` from a worktree written against an older copy: two
  sections (46 lines, and the exit contracts inside them) were gone, and the only reason they were
  found is that a second copy existed to diff against. A doc that can lose a section is a doc nobody
  can trust, so the heading set is now checked: `uv run python scripts/check_doc_headings.py` (inside
  `make verify-static-changed`, on a docs-only change too) names every heading a change removed with
  no replacement. A relevel or a move keeps the words and passes; a reword or a deletion has to be
  recorded with `--allow '<file>:<heading>'`. Edit a doc in place, never by copying a whole old file.
- **A raw `subprocess.run` under `scripts/` is a red test.** `harness/tests/test_primitive_duplication.py`
  pins one process runner, `harness.core.proc.run`: argv, cwd, env, timeout, `input=` for stdin,
  `text=False` for bytes, a child's own code passed through, and `proc.TIMEOUT` (124) when *we*
  killed it. It captures both streams and never raises, so there is no `check=`; `to_log=` writes
  them to a file instead. Adding a call is adding an allowlist entry, and that gate counts both.
- A long file is truncated on read; read the range you need with
  `sed -n '120,180p' <file>` rather than trusting one read call.
- A worktree must run `uv sync` once, or its commands silently use the main
  checkout's environment.

## Test visibility (observe)

`harness/bin/observe` records observed runs into a DuckDB lake you can query
(digest, reports, affected-test selection) instead of rerunning suites — see
[../docs/testing-visibility.md](../docs/testing-visibility.md). Two frictions,
different tools: `harness.py friction` (below) is the write-only human inbox;
`observe friction` files per-signature entries from the lake.

A run you can read **while it runs and after it dies** (13 Dec): `observe run` prints
`[progress 12s] w0 call backend/tests/test_x.py::test_y 5/60 done` to stderr and to
`<run>/progress.txt` every 30 s (`--progress-every`, `0` off); its SIGTERM handler appends the
same line marked `<- killed: SIGTERM`, so `tail -1` names the test that was running. `observe
show` and `observe resume` then open with one line: `ended: exit 0, peak 812 MB, 12.4s` or
`killed: cap 900s, peak 1188 MB, 900.4s` / `killed: memory 4000 MB cap, …` — a cap and a
memory kill are both SIGKILL, so they are named from the `MEMGUARD_RECEIPT` the guard
writes. A stuck test dumps `nodeid · phase · elapsed` plus all thread stacks every 60 s (the
root `conftest.py`), before pytest's unnamed 120 s C-level backstop; and the session ends
with `timeout guard: N nodes ran with no per-test alarm (slow): …`, so "no timeout fired"
never reads as "no timeout existed". A **red** run ends with one more line from the same conftest
— `next: uv run python harness/bin/observe brief <the failing file>`, or `next: make flake-test
FLAKE_ARGS='--files <file>'` when that node also failed the previous run — and a green or
all-skipped run prints none, because a pointer that is always there is a banner nobody reads.
Full entry: §1b-i to §1b-iii of the doc above.

## What will this selection cost? (cost)

`make cost CMD='pytest backend/tests/test_x.py'` joins the two records that already exist — per
file peak MB and sequential seconds from `.cache/tdt-visibility/memory.jsonl` (`scripts/mem_profile.py`
writes it), and per-file durations from the lake — and says how much of the answer it does not
have. Every file it cannot price is named `UNKNOWN` beside a `?`, never 0 MB or 0 s, because a
lane that reads 0 for an unmeasured file starts a 10 GB run. `mem s` and `lake s` are two
different clocks (sequential guard-timed, contended parallel) and are never averaged.

A lane asking "can I run this?" asks about memory as well as minutes, so the same command
answers the half that kills. `peak: 1798 MB (measured <when>)` is a recorded measurement with
its date; `peak: ? (unmeasured)` is a file with no row, and it is not cheap. `ARGS='--cap 2000'`
— the number you were about to hand `memguard.sh` — turns that into one of `cap: fits at
2000 MB`, `cap: would be killed at 2000 MB`, `cap: may be killed` in the band the records cannot
settle, or `cap: unknown` while any file in the selection has no peak. It is an estimate: it
gates nothing and refuses no run.

A batch is not a peak. The guard kills when the largest single **process** passes the cap, so
peaks accumulate across the files one worker runs one after another: `cost` prints a floor (the
largest file) and the calibrated ceiling `sum - (n-1) x 230 MB` (`mem_profile.py --limits`), and
divides that ceiling over `-n W` worker shares, marked `estimated`. The 10 GB `-n 4` kill was a
worker holding its share of the sum, not the largest file.

| exit | means |
| ---- | ----- |
| 0 | every file in the selection is known |
| 1 | an estimate was produced; some files are unknown or duration-only, each one named |
| 2 | **measured nothing** — no record for any file, or the command is not a pytest selection (a gate's cost is `make explain ARGS=<gate>`) |

Read the last line it prints (`exit 0:` / `exit 1:` / `exit 2:`) as well as the code: `make`
flattens any failing recipe to its own exit 2, so `uv run python scripts/cost.py -- …` is the
form that hands you 1 (some files unknown) as a code.

`-k`/`-m` keep the file set and label the answer an upper bound: resolving them means collecting,
which pays the memory this tool prices. `ARGS=--record` measures each file under
`scripts/memguard.sh` through `scripts/mem_profile.py`, then answers again — `--cap MB` is then
both the cap it records under (3072 when absent) and the cap it judges against.

## How many shipped defects would this suite have caught? (defect replay)

`scripts/defect_replay.py` treats git history as a labelled dataset: a `fix:` commit that also added
a python test is a defect the suite did **not** catch, and the test it added is proof the fix was
real. It applies only the *test side* of that fix to a throwaway worktree at the fix's parent, runs
exactly the tests the fix added under `scripts/memguard.sh`, and reports **CAUGHT (red)**, **MISSED
(green)** or a named error class, then writes `scripts/defect_corpus.json` — the defects that can be
re-run forever by `uv run python scripts/defect_replay.py --sha <sha> --control`. Coverage counts
lines and mutation counts mutants; this counts the bugs readers actually met. Read green as *the
test ran on the parent tree and passed*, so the suite would not have noticed — a skip, a collection
error, a missing node id or a kill is never green. `--control` re-runs the same test on the fix
commit and must be green, or the red is a broken test and is reported as an error instead.

Exit contract (the tool's own number, never a child's):

| exit | means |
| ---- | ----- |
| 0 | at least one defect was replayed red or green: there is a number |
| 2 | **measured nothing** — no candidate in the window, `--sample 0`, or every replay an error — printed with the reason and the error classes |
| 2 | bad usage (argparse). Give `--sample N` with `N` larger than the candidates and it is exit 0, not an error: it replayed them all |

A replay that needs a database needs `TEST_DATABASE_URL` exported (see `backend/AGENTS.md`); without
it those tests skip and are reported `error: skipped`, never caught or green. The same limit reaches
a test that needs the private corpus — a replay's worktree is a plain `git worktree add`, so the
gitignored `harness-local/` is absent and the test skips there while being red on a developer's
tree. Every `missed` entry therefore states a `blind` field: `hole` (the suite should close it, and
the entry names a witness test with its red run on the fix's parent), `environment` (this harness
cannot reproduce it, and the entry names what is missing), or `lesson` (the commit's own test was
already true, so there was nothing to catch). `scripts/corpus_guard.py` holds those rules and
refuses an entry a later fix over the same code, bringing its own test, may have superseded.

**A check that reads another program's output prints that program's exit code beside its count.** A
count of zero and a parser that matched nothing look identical, and tonight three gates were confidently
wrong the same way: `static_delta`'s `format` check printed `0 failing` while ruff exited 1 (its regex
matched an output format ruff had stopped printing), a `relpath` key made `introduced` and `fixed` fire
on untouched files, and `observe sql` exited 0 on a lake nobody had measured. The rule that falls out of
all three: **a gate must be able to show that it parsed something**, and a parser carries a recorded
sample of the real output as its test.

## Check the change

Use the actual integration ref, not necessarily `origin/main`. The gate
compares its merge base with HEAD and includes pending work. `--base HEAD`
checks **only pending work**. CI supplies the PR base or previous main commit.
If the base is unavailable, fetch the correct history; don't substitute HEAD.

Matching documentation rules print once each, including for paths without
an automated test. Changed boundaries select executable checks from [harness.toml](harness.toml).
Run only trusted checkouts: the checks and `corpus run` execute repository
commands. Inspect a scenario first with `corpus show <id>`. A passing check
establishes only that contract, not review of the entire change. For example,
import boundaries don't prove one reader cannot query another reader's data.
Check documentation triggers separately; a command cannot approve an ADR.

For documentation alone, `make verify-docs BASE=origin/main` adds `scrub`
and harness tests. Omit `BASE` only for uncommitted changes. Scrub is a
heuristic for current files, not a privacy audit of Git history.

### The seam no linter can see

`harness/tests/test_seam_paths.py` is the gate on the harness→product edge that ADR 0189 decision 2
promised and no linter could check — a blind review found the library loading `scripts/static_delta.py`
by filesystem path at import time (an edge with **no import statement**, so `ruff`, `pyrefly` and
`import-linter` all passed it) and reaching the product app only through `route_map`, so the test reads
the library's own syntax and names the file and line; and the same edge becomes an `import-linter`
contract the day `tdt_test_visibility` leaves `bin/`, because `root_packages` can only model a package
the tool can import, and installing it while it sits in `bin/` would put every module beside it on
every dev process's `sys.path`.

## Checking a product decision

Follow [the topic map](../docs/README.md#start-by-task) to the current
contract. Trace one reader action through the route, service and stored or
rendered result. Separate intended behavior from what ships. Try to make the
claim false: if a setting belongs to a paper, check a second paper using the
same source. If an issue is immutable, reopen it after the correction.

For high-risk documentation changes, start once at the index and once at a
search hit. Can a reader identify what applies, what actually happens and
what remains open? If asking someone else, give the scenario, not the answer.
Before retiring a document, check incoming links, anchors and parsers.

## Report friction without creating work

```sh
make friction OBS='Two setup paths disagree → lost a test run → link both to the tested command'
```

**File each real obstacle as you hit it, not in your final report.** A
complaint saved for the report arrives after the cost was paid and belongs to
no one; a chat message cannot be searched. `make friction` is a thin alias for
`uv run harness/bin/harness.py friction <the same string>`, which owns the
validation, the redaction and the write, so file through it and ignore the
path.

A summary without the shape `obstacle → cost → smallest fix` (at least one `→`
with words on both sides) is refused with that shape in the message. A
secret-shaped `NAME=value` loses its value and an absolute home path loses its
user name before storage; that is a last line, not permission to paste a
credential you already saw.

Anyone can file. Use one concrete observation; no secrets, personal details,
item content, transcripts or raw logs. Arguments may appear in shell history.
A successful submission is silent. Each report is a separate ignored file under
`tea-friction/` in the clone's shared Git directory
(`git rev-parse --git-common-dir`). Linked worktrees deliver to the same
place. Reports survive worktree removal but never travel with a push;
raise urgent risks directly.

**Agents never read the inbox.** There is no listing, recall or promotion
command. This is a workflow boundary, not isolation from processes running
as the same OS user. Only the maintainer reviews reports. Group by obstacle,
not author; reproduce the costly or recurring ones. A single serious defect
can warrant action. Prefer removing a step, fixing its cause, adding a test or
correcting the source doc over adding a rule. Verify the improvement and
retire stale guidance. Publish the fix, not the complaint.
make lanes ARGS='--check <path>'                            # who is editing this file right now (docs/lanes.md)

## Do the documented commands actually run? (example sweep)

```sh
uv run python scripts/check_examples.py            # the full sweep: every read-only row executed
uv run python scripts/check_examples.py --no-run   # the static layer only: zero children
uv run python scripts/check_examples.py --json <path>   # the same run as data, for `make report`
```

`--json PATH` writes the counts, the cost in seconds, and the tree it measured (`sha`, the
commit's date) — never the clock, so re-capturing a tree that measured nothing new cannot move
the committed page. `make report` reads that document instead of transcribing this tool's stdout:
two runs on one tree gave 3 disagreed in 49 s and 1 in 15 s, so the line is a property of the run
and the document is what makes it checkable later. The text output is identical with or without
the flag.

Every command this repo tells a person to type is extracted — the fenced `sh` blocks in
`docs/**/*.md` and this page, `HEAD.md`'s five-command kit, and every `make explain` gate's
`reproduce` line — and the read-only ones are run **once**, bounded, against a throwaway
visibility lake that is never the shared one. Each row prints
`source · command · exit · promised · verdict`, and the line `--no-run` prints last —
`176 examples, 0 ran, 124 skipped (…), 0 unrunnable, 0 disagreed`, in 0.1 s — is the first count
this repo has had of its own executable documentation surface. A line carrying a placeholder
(`<gate>`, `…`, `$OBS`) is substituted from one small table and otherwise **named** in the skip
count rather than dropping.

`make brief` proves why the static layer runs first: it names a target that never existed, and
the safety rule would have filed it as `skipped (not read-only)` and buried it.

**It never runs a write.** `make friction` files a shared, INSERT-only record and
`make concepts ARGS=--write` rewrites a tracked file, so both are refused and counted with the
token that refused them — **a `skipped` row is not a green row**. It also cannot create the state a
run-dependent example needs (a published run, a fresh corpus), so those rows stay honest
disagreements rather than a defect in the docs. Exit is 0 once anything was measured and 3 when
nothing was; `--fail` is the whole difference between this report and a gate.
