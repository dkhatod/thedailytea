---
governs: scripts/lanes.py scripts/lanes_claims.py scripts/lanes_ledger.py scripts/lanes_stale.py scripts/lanes_content.py
verified: 2026-12-18
---

# Lanes: who is editing what, right now

Nine lanes shared one checkout and nothing anywhere said which paths were claimed. A finished
lane's file was copied over an unfinished lane's work and the lane had to re-derive it. Worktrees
prevent that by isolation; the **shared** checkout — the one a lane must use when its subject is
data in `.cache` — has no such protection. So a lane writes down the few files it is about to
change, and every later writer asks before copying.

One page, one tool: `scripts/lanes.py` and the four modules it dispatches to, reached through
`make lanes`.

```sh
make lanes CLAIM="backend/app/curated/compose.py scripts/x.py" LANE=fit
make lanes ARGS='--check backend/app/curated/compose.py'   # who holds it, since when
make lanes                                                 # every claim in this clone
make lanes ARGS='--release'                                # drop the claim this lane made
make lanes ARGS='--prune'                                  # drop the stale ones
```

## Claim

`CLAIM` takes 1 to 5 **code** paths (whitespace-separated) and `LANE` names the claiming lane. One JSON file
per lane records `{lane, paths, started, host, pid, branch, sha, cwd, blobs}` — who, which files, since
when, from where, as which lane process, on which branch, at which commit, and with what content: `sha` is
the commit HEAD
pointed at when the claim was made, and `cwd` is the checkout that made it. Claiming a path someone
else already holds still writes the claim and prints `note: <lane> claims <path> since <time>
(<age>)`: the ledger reports, it does not arbitrate.

**`sha` is the base `make verdict` diffs against**, and the base `check_sizes --changed` splits a
lane's own size numbers from the branch's ([details](testing-visibility.md#2b-one-block-that-answers-should-i-merge-this-change-make-verdict)). The per-lane base cannot come from git: on a
stacked branch `git merge-base HEAD origin/main` *is* `origin/main`, so a lane diffs its siblings'
commits instead of its own (646 files on 14 Dec). A claim is a record of a moment, so the sha is
one: **widening a claim keeps the sha it started at**, or a verdict already counting against it
would have the ground moved underneath, and a claim more than 20 commits behind HEAD keeps being
the base while the block prints its distance. `cwd` is how the verdict tells two claims apart
without guessing — ten live claims shared one process pid on 14 Dec, so host, pid and branch match
for every lane in a session; `make verdict LANE=<name>` names one explicitly. See
[testing-visibility](testing-visibility.md#2b-one-block-that-answers-should-i-merge-this-change-make-verdict).

A `.md` is documentation: recorded with the rest of the claim but charged **no slot**, because a
doc cannot collide destructively (two lanes editing one page is a merge, not a lost file) and the
change that must ship its doc is the same change. So a claim holds up to five code paths plus any
number of docs; two lanes lost attempts to that collision on 14 Dec, one needing 13 paths and
paying three claims for one change.

**A directory or a glob is accepted and expanded**, because a brief that says `CLAIM=evidence/recovery/`
must be followable as written. The expansion happens once, up front, and the ledger stores the
files it found — never the tree — so the promise stays exactly as narrow as before:

```
$ make lanes CLAIM="backend/tests" LANE=fit
expanded backend/tests -> 2 file(s)
claimed 2 path(s) as fit since 14:02 at b7de80f3, expires 15:32 (90 min TTL): backend/tests/test_a.py backend/tests/test_b.py
claim: make lanes CLAIM="backend/tests/test_a.py backend/tests/test_b.py" LANE=fit
```

Globs expand with `pathlib` from the checkout root, and `.git`, `.venv`, `node_modules`,
`__pycache__`, `.pytest_cache` and `.cache` are never claimed. Over the cap, both spellings answer
in the shape `friction-fixes` prints, so a lane meets one vocabulary for every ceiling:

```
[error] a claim covers at most 5 paths of code, and 7 were given (2 over)
        keep these 5: backend/tests/test_0.py … backend/tests/test_4.py
        over the limit: backend/tests/test_5.py backend/tests/test_6.py
```

`pid` names the **lane**, not the command: the nearest ancestor of the command that is not a
per-command wrapper (`make`, `uv`, a fresh `bash`, a `python`), which is the agent or the terminal
window the lane runs in — see `scripts/lanes_ledger.py::owner`. That is what lets a claim made by one
`make lanes` still be recognised, and released, by the next: recording the process or the session
that ran the command made every claim read `stale` one command later (measured: `os.getsid(0)` was
15884 in one command and 16010 in the next, while the agent above them was the same pid).

### The content, not only the name

`blobs` holds each claimed path's content, by the id git names those bytes (`git hash-object` without
`-w`, computed by `unclaimed.blob_oid`). It is the **working tree's** bytes, not `HEAD:<path>`: an
uncommitted edit is the thing a neighbour's revert destroys, so recording the committed version would
record the loss instead of noticing it. A row written before this existed has no `blobs` and reads
`content unrecorded` — still a claim, and honest about what it cannot see. Nothing new is stored
outside the ledger file, and the claim is as advisory as it was: recording content refuses no write.

Recording it is the only way the ledger can answer the question a name cannot: **did the file move
under the holder?** A lane held a `lanes` claim on `Makefile` while another lane reverted and rewrote
it, and the ledger said `free` the whole time — twice, at ~25 minutes each. Now `--check` and the
listing compare today's bytes with the recorded id and say so beside the claim, naming both times
because which came first is the question a lane actually has:

```
Makefile: claimed by docs-prose since 11:43 (19m ago, pid 41754 on devbox, branch main), content changed 12:02 (blob 6b1d ≠ b902)
```

The listing prints one indented line under the claim row, only for the paths that moved:

```
fit  live  since 11:43 (19m ago)  2 path(s): Makefile docs/lanes.md
  Makefile: content changed 12:02 (blob 6b1d ≠ b902)
```

The change time is the file's **mtime**, which is all a moved file carries. A path whose bytes are
gone reads `content gone (recorded blob b902)`, and a path that had no bytes when it was claimed and
has some now reads `content changed`: `blobs` present with the path absent is a fact, not a gap.

What it cannot see, and never claims:

- **the holder's own writes.** The baseline is the content at claim time; a baseline that followed
every edit would report nothing exactly when a neighbour strikes. `--release` and claim again to move
it.
- **who moved it.** mtime says when the bytes were last written, not by whom, and a change that puts
the same bytes back reads as silence — which is right: nothing was lost.
- **a lane that never wrote yet.** Two claim-time baselines are equal until one of them writes.

## Check

`make lanes ARGS='--check <path>'` answers one question:

```
free: backend/app/curated/compose.py
backend/app/curated/compose.py: claimed by you (fit) since 00:41 (just now) - release with: make lanes ARGS=--release
backend/app/curated/compose.py: claimed by fit since 00:41 (just now, pid 41754 on devbox, branch lane/fit)
```

Run it **before** writing a file you did not create, and before copying one file over another. It
never blocks the write: exit 1 is a fact to read, not a veto.

**`free` means the ledger has no claim, and nothing more.** A worktree's uncommitted change is a
claim nobody wrote, and a six-hour-idle worktree held a rewrite of a file the ledger showed free —
twice in one night. So a free answer joins `git worktree list --porcelain` to each worktree's own
`HEAD` and names the copies that differ:

```
free: scripts/mem_profile.py (no target: run it, or see `evidence/audit/TARGETS.md`)
  modified in /private/tmp/wt-cost-mem (unclaimed, 8h 16m ago)
  modified in /private/tmp/wt-mem (unclaimed, 12h 7m ago)
```

A change in the checkout you are standing in reads `modified in this checkout`. The join cannot
see a file **deleted** in a worktree, an ignored file, or a clean/smudge filter (it compares the
bytes on disk to the blob id `HEAD` names). A held path never pays for the join: the ledger already
answered.

## Release and expiry

An advisory ledger that never forgets is bureaucracy, so a claim stops holding a path when either:

- it is older than `--ttl` minutes (90 by default), or
- the lane process that made it is gone (checked with `os.kill(pid, 0)`), **and only on the machine
  that made it** — another host's process table says nothing about this one, so its claim lives until the
  clock expires it (`scripts/lanes_ledger.py::stale_reason`).

A stale claim does not hold its path: `--check` prints `free:` with `stale claim by <lane>` beside
it. `make lanes` marks the row `stale`, and `--release` deletes this lane's claim, or the one you
name (`ARGS='--release fit'`); with neither it refuses to guess between two other lanes' claims
and exits 2 — guessing whose file to forget is how a lane lost its work.

### `--prune`: a claim cannot tell "writing" from "died writing"

The ledger held `claimed by recovery since 12:13` **an hour after a watchdog killed that lane**, and
`--prune` could not have helped: it asked `alive(pid)`, and `pid` is the nearest non-wrapper
ancestor — the harness pid that **every subagent of one session shares** (measured 14 Dec: six
claims on `89513`, four on `41754`, both alive hours after their lanes died). So a pid is a witness
only when **one** claim owns it, and a prune now wants more than one witness:

| Witness | What it means | What `--prune` does |
|---|---|---|
| `age over the <ttl> min TTL` | the clock expired it | prune, and print the age |
| `no process` | the pid is gone, and one claim owned it | prune only if also `no commit` in `--window` |
| `no process of its own` | the pid is the shared harness, so it proves nothing | prune only if also `no commit` **and** age ≥ `--window` (90 min default) |
| `commit <N> min ago` | a commit touched the claimed paths inside the window | keep: the lane was writing |
| `a live process (pid N) holds it` | a pid one claim owns is alive | keep |
| `another host, unjudgeable` | the claim was made elsewhere | keep |

`--dry-run` prints the same lines with `would prune` and removes nothing, and **every keep prints
its reason**, so a claim never disappears silently:

```
$ make lanes ARGS='--prune --dry-run'
kept harness-docs: younger than the 90 min budget (2 min)
kept capacity: no process of its own, younger than the 90 min budget (62 min)
would prune recovery: 62 min, no process, no commit
```

The 90-minute `--window` is the safety witness, not a formality: a lane reading 80 branches for 45
minutes commits nothing and looks exactly like a dead one. A claim whose pid is provably gone is
the one case silence is not asked about, because the process witness is conclusive.

Both ends of that interval are printed. A claim row reads
`since 03:33, expires 05:03 (90 min TTL)`, and `--release` names the paths it dropped. Two claims
expired mid-change in one night and protected nothing: `since 03:33` beside a job that ran two hours
reads as safe until the lane does the arithmetic, and nobody does arithmetic under deadline. A
long change is a second claim, not a hope.

**Within ten minutes of the TTL, a live claim says so** (`scripts/lanes_stale.py::expiring`,
`EXPIRY_WARN_MIN`), on the next `--check` that names it and the next `--claim` that widens
it (a widening is a live lane, and the clock still counts from the first claim):

```
expiring: lane-b's claim lapses in 4 min (expires 09:31) - release and re-claim to restart the clock
```

It is still a live claim — exit 1 when it belongs to someone else — because the warning is not a
veto. It is the moment to `--release --lane <yours>` and claim again, which is the only thing that
restarts the clock. Outside that window the answer stays one line.

## Where the ledger lives

`$TDTOBS_LANES_DIR` if set, otherwise `<git-common-dir>/tea-lanes` — the same shared store
`harness/bin/friction.py` uses for its inbox (`scripts/lanes_ledger.py::lanes_dir`). **One ledger per clone,
shared by every linked worktree**, because the copy that cost a lane its work moved a file *between*
trees; a claim written in a worktree has to be visible from the checkout. Nothing about the ledger is
committed: it lives in `.git`, survives `git clean` and worktree removal, and a fresh clone starts
empty. Outside a git checkout the tool cannot place a ledger, so `--claim` fails and `--check` says
`free`.

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | free, or the command did what you asked (including `no claims` and `no stale claims`) |
| 1 | `--check` found a live claim held by someone else |
| 2 | usage: no lane name, more than 5 code paths (a `.md` is free), a glob that matches no file, a path outside the checkout, an unreadable ledger, or a `--release` that would have to guess |

Measuring nothing is a legitimate green here: a clone with no ledger prints `no claims` and exits 0,
because absence is the normal state and the tool must not pretend otherwise.

`make` reports **any** failing recipe as `make: *** [lanes] Error <n>` and exits 2, so through the
target `1` and `2` are both non-zero. That is enough for `|| echo held`, and when a script must tell
*held* from *usage* it calls the tool directly:
`uv run python scripts/lanes.py --check <path>`.

## What a claim prints

`CLAIM` writes the ledger row and then the four answers a lane would otherwise spend minutes
grepping for. Two of two reinstated lanes never ran `make find` before designing,
and one found the merge gate by `grep -rln` after twelve minutes of reading: a tool that must be
remembered is a habit, and habits are the first thing lost under deadline. So the answers arrive
with the command every lane types anyway.

```
$ make lanes CLAIM="scripts/verdict_answer.py" LANE=fit
claimed 1 path(s) as fit since 03:33, expires 05:03 (90 min TTL): scripts/verdict_answer.py
release with: make lanes ARGS='--release --lane <this lane>'
discover  scripts/verdict_answer.py
  who     3 importer(s) of 2189 text(s) surveyed (python imports only) — scripts/tests/test_verdict.py, …
  tests   2 test file(s) of 672 test file(s) scanned (that name it; `make verdict` measures which ran) — …
  gate    0 check(s) in harness/harness.toml [seam_checks] (no domain/no tier doc trigger; no prefix in that table matches this path)
  near    2 concept(s) of 2430 concept(s) indexed (ranked for "verdict_answer"; `make find TERM=<word>` lists them) — Verdict · scripts/verdict_answer.py (this file), …
  next    make explain ARGS=<gate> — harness: what does the gate that owns this prove?
```

`make fact` is on an unlanded branch, so on this base that claim prints one verb and not two: the
line appears with the target, and not before (see the guard below).

| answer | the source that owns it | what it cannot see |
| --- | --- | --- |
| who imports it | `concepts.survey().imported_by`, the import graph | a `.ts` import, a render or runtime edge, a `.sql`/`.json` path |
| which tests reach it | `verify_tally.owners_of()`, the census the evidence gate reads | execution — `make verdict` measures that; a test that merely names the file counts |
| the gate that owns it | `seams.touched_seams()`, the typed `harness/harness.toml [seam_checks]` API | the suite: ruff and pytest run on every Python file whatever the seams say |
| nearest by concept | `concepts.cached_index()` + `rank()`, the ledger `make find` reads | a concept with no purpose line, and a name the index never saw imported |

**An absent answer never reads as "nothing there".** A measured zero prints the population it was
measured over (`0 importer(s) of 2189 text(s) surveyed`); an answer that could not be measured
prints `NOT MEASURED (<reason>)` — a missing index, an unreadable source, or a claim about a tree
the indexes were not built for. The block prints no blank answer and never says `none`; it is the
four questions a lane asks *before editing*, and each row above names what it leaves out.

**The claim also answers which unlanded lanes touch the path.** After the discover block, `CLAIM`
scans the reviewed shas in the shared checkout's `harness-local/agent-workflow/reviews/*.json`
(resolved through `evidence.shared_checkout`, so a worktree reads the same directory), each
resolved to its full commit with `git rev-parse --verify <sha>^{commit}`, and every `lane/*` ref
that is not an ancestor of `origin/land/final5`. Candidates dedupe by (resolved commit, lane),
landed candidates are dropped before the cap, and recency is the commit's committerdate — never
the review file's mtime, which is checkout time in a fresh clone. It prints `pending  <path>: …`
with one row per matching lane — lane name, sha, whether it is a reviewed sha or a ref tip, and
the changed file set (up to 8 files, the rest counted). The scan is read-only and capped at 20
unlanded candidates, newest first, printing `scanned N of M … CAPPED at 20` when it stops early.
A path no unlanded lane touches says `no unlanded lane branch touches it`; an absent base ref,
unreadable review file, broken lane refs (counted and listed), or sha git cannot diff is reported
as `NOT MEASURED` / `unmeasured` instead of crashing or reading as empty — those notes print even
when the base ref is absent. The pending answer rides on `CLAIM`; `--check` keeps its one-line
free/held answer.

**The routed set is stored with the claim, and scored against the lane's own log.** The verbs were
printed and then forgotten, so nothing could say whether a lane used what it was handed — and that
routing is the trial's whole intervention. A claim now records `routed` (`["make explain",
"make fact"]`, the same table and the same availability guard as the printed lines, at most three),
and `make lanes` prints one scoreboard row per claim:

```
  routed: make explain · make fact · first repo-fact command: grep -rn "receipts.jsonl" . · match: no
```

The command is the lane's **first `## LOG` row carrying a `cmd`**
([WORKLOG.md](harness/WORKLOG.md)) — the lane's own account of what it ran, not an inference from
the branch or a receipt. **`unknown` is a value, not a zero**: a claim written before the record carried `routed`, a log
that records no command, and a routing that fits no class all print `unknown`,
never `no match`, because a match rate computed from silence is the one number this row must not
quote. On this clone's 5 live claims the first run printed 1 scored (`match: no`) and 4 `unknown`.

`uv run python scripts/claim_kit.py <path>…` prints the same block without claiming anything. A
claim whose answers cannot be measured still succeeds: the ledger row is the promise, and the
block says `NOT MEASURED` rather than failing it.

The block is also excluded from its own test census: `scripts/tests/test_claim_kit.py` names real
files to measure them, so counting it would report every path it names as reached.

### The verbs: up to three, chosen by what was claimed

The four answers say what a claim *touches*; a lane still has to know which command answers it.
The record is blunt about that gap (`docs/harness/ADOPTION.md`): the claim kit is
run by **4 of 4** lanes, and `make find`, `make explain` and `make cost` were reported `not_known`
**4, 3 and 4** times in 107 rows of 22 work logs (that audit is untracked, under
`harness-local/agent-workflow/`) — presence was never the problem, **naming at the moment of need**
is. So the same command ends with at most **three** verbs, one line each, each with the question it
answers. Three is the ceiling because a wall of verbs is the failure mode, not the fix.

| the paths claimed | the verbs, in this order | why |
| --- | --- | --- |
| `backend/` `frontend/` `plugins/` | `make verdict ARGS='--base <ref>'`, `make cost CMD=<command>` | a merge and a killed machine are the two mistakes that cannot be undone |
| `scripts/` `harness/` | `make explain ARGS=<gate>`, `make fact ID=<id>` | which gate owns this file, and what was already ruled about it |
| `docs/` or any `.md` | `make fact ID=<id>`, `make find TERM=<term>` | does the citation still hold, and has this page been written already |

Three rules make it safe to read:

- **A verb is printed only if this checkout's `Makefile` declares the target.** The hint is
  measured against the source of truth (`claim_kit.targets`), never asserted: `make fact` lives on
  an unlanded branch, so on a base without it a `.md` claim prints `make find` alone and the
  `make fact` line appears by itself the day the target lands. A hint naming a missing target is
  worse than no hint.
- **Silence is legal.** A path matching no row — `alembic.ini`, `compose.yaml`, a `README` —
  prints no line at all, rather than a guess. A `README` is the map these verbs would send the lane
  to read, so naming them beside it says nothing.
- **The order is the table's, not the shape of the claim.** Widening a claim changes *which* lines
  appear, never the order they appear in, so a lane learns one order and stops re-reading.

The mapping is data — `claim_kit.VERBS`, one row per class of path — and the printing is code, so a
fourth class (or a verb landing) is a row and no new branch. `make lanes` prints the same lines
whether the answers were measured or not: a broken index costs a `NOT MEASURED`, never the claim.

    uv run python scripts/claim_kit.py --dry-run docs/lanes.md      # the lines a claim would print
    uv run python scripts/claim_kit.py --dry-run --makefile /tmp/other/Makefile docs/x.md

**What it cannot see.** The row a path falls in is decided by its **prefix or suffix alone**, so a
path that lives in two worlds takes the first row it matches (`scripts/tests/test_x.py` is
`scripts/`, not product). It knows nothing about what the lane intends to *do* with the file: a doc
claimed only to fix a typo still gets the doc row. And it knows nothing about the target's health —
`make cost` may have no receipts for the command you have in mind.

## What a claim cannot be

A **sixth code path** is refused with exit 2 and nothing written — a `.md` may come along free, but
code is what can be lost. A directory and a glob are no longer refused: they are expanded to the
files they name (see [Claim](#claim)), capped at five, so the ledger can never hold a tree. A claim
is a promise about files; expanding the *spelling* keeps the promise exactly as narrow, while
widening the *rule* would have made the registry territorial.

## Where the code lives

Five modules, one behaviour each, so a reader looking for a rule finds one file rather than
searching a monolith (`check_sizes` refuses anything over 700 lines, and the split is why the
number is a design ceiling rather than a debt):

| module | what it owns |
| --- | --- |
| `scripts/lanes.py` | the command line: parse, dispatch, and the contract in the docstring |
| `scripts/lanes_claims.py` | claim · check · listing · release, what may be claimed, the four answers and three verbs a claim prints |
| `scripts/lanes_ledger.py` | resolution: where the ledger is, who the lanes are, reading a row, how old it is and whether it still holds |
| `scripts/lanes_stale.py` | when a claim stops holding, in words (`clock`, `expiry`, `expiring`), and `prune`, the one command that forgets |
| `scripts/lanes_content.py` | the bytes behind the names: `blobs`, `content changed`, `content gone` |

`lanes_ledger` is imported as a module (`import lanes_ledger as ledger`) by the others, not
copied from: the checkout a claim resolves against is **one** value (`lanes_ledger.ROOT`), so a
test that points the tool at a scratch clone points it there once. The tests are split the same
way — `scripts/tests/test_lanes.py` (the claim and a damaged ledger), `test_lanes_check.py`,
`test_lanes_prune.py`, `test_lanes_refuse.py`, `test_lanes_release.py`, `test_lanes_content.py` —
over one fixture in `scripts/tests/lanes_harness.py`.

The seam was cut twice, and the second cut is the recorded one: `lanes_stale` first held
`stale_reason` too (152 lines) and gave it up, because *does this claim still hold* is the
ledger's question and *when does it lapse* is the clock's. When one of these five approaches 700
again, the same question applies — which second behaviour has it taken on — and the answer is a
module, not a raised number.

## What it costs

A file read and, when it has to name a lane, a process-table read: **one** `ps` and one small JSON
per claim, no daemon, no lock, no state outside the ledger. Measured on this checkout at load
average 6.3 (30 runs, `make lanes`):

| Command | Wall clock | Composition (what did not move) |
| --- | --- | --- |
| `make lanes ARGS='--check <free path>'` | 79 ms → **105–180 ms** with the worktree join | 1–6 JSON reads, no `ps`; **0.2 ms of tool work**; then 1 `git worktree list`, 1 `git cat-file --batch-check`, one read per copy |
| `make lanes ARGS='--check <held path>'` | 98–114 ms | 1 `ps`, 1–6 JSON reads; 38 ms of tool work, plus **one read** of the held path to compare its content |
| `make lanes` (list, 6 claims) | 97 ms | 1 `ps`, 6 JSON reads; 31 ms of tool work, plus one read and (only for a moved path) one `stat` per claimed path |
| `make lanes CLAIM="…" LANE=…` | 119 ms | 1 `git rev-parse`, 1 `ps`, one write, **one read per claimed path** for its content record |
| `make lanes CLAIM="<5 code paths>" LANE=…` | 401 ms | 1 `git rev-parse`, 1 `ps`, one write, plus the block: one `survey`, one `cached_index`, one `owners_of` |

The block is the part worth counting. Best of 3 on five real paths (14 Dec): **0.40 s** for the
whole claim at load average ~7, **0.71 s** at load average 32 — 89–150 ms the claim machinery the
table above already priced, the rest the four answers. The clock nearly doubled while the
composition did not move: one `survey` (2189 texts), one `cached_index` (2430 rows), one
`owners_of` (671 test files) per claim, whichever the load. The first claim after any tracked file
changes pays the concept index rebuild once (**0.91–1.21 s** measured), because that cache is keyed
on the tree's fingerprints; `make find` pays it identically. It is also why
`concepts.sql_concepts` now names the files behind every count: a row whose consumer count could
not be expanded invalidated the whole cache, so every read paid a rebuild instead of a cache hit
(0.75 s → 0.05 s for the index).

The content record is the one added cost, and it does not move the clock: a claim reads each of its
paths once (`unclaimed.blob_oid` hashes the bytes in-process, no child), and a check or a listing reads
one claimed path and stats it only when its id differs. Measured on this clone's 9 live claims, same
interpreter, 6 runs, wall clock min / median: `make lanes` 102/105 ms before the record and 104/105 ms
with it; `--check <held path>` 103/105 → 104/107 ms. It is inside the run-to-run spread, which is why
the composition column, not the clock, is the thing to read.

The worktree join is the one added cost, measured on the form it has to hold: 5 paths against
this clone's 96 worktrees cost **54–103 ms** (3 runs) for the whole join — one `git worktree list`,
one `cat-file --batch-check` with 480 specs, one read of each copy — where one `git status` per
worktree took 26 ms each (2.5 s serial, 0.26 s through a pool of 16). The join is about a tenth of
that because it starts one child, not ninety-six, and it agreed with `git status` on all 96 × 5
pairs checked, bar one transient worktree another lane created and removed mid-run.

The wall clock moved ±20 % between runs at load averages 4.8–6.3 while the composition and the
in-process numbers held, so read the composition: the rest of each clock is interpreter start (~30 ms)
and `make` itself (~10 ms), which every target pays. The question a lane asks *before* writing — "does
anyone hold this?" — is answered in 0.2 ms of tool work, because a free path never needs the process
table.

`ps` is 27 ms of the rest, and it is what makes a claim's pid name the lane instead of the command
(`scripts/lanes_ledger.py::owner`). The cheaper identity — the lane name alone — would drop it to
nothing and cost name-free `--release` (a lane could not drop the claim it made with one command),
so it stays.

There is no daemon, no lock and no state outside the ledger, so the only thing a lane can lose by
keeping it is a line in a command.
