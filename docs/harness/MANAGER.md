# MANAGER — keeping the manager in check

**TL;DR:** the manager's limits come from a measurement (55 worktrees, 370 unlanded files), not a mood.
Fill eight lanes, land at every PR, and ask the four landing questions in twenty seconds.
Completion is a shape, not a signal; a worktree dies at close and never silently; "empty" needs witnesses.
The failure log here is the price list, and the one-sentence rule is what it buys.

Measured at 04:05, this session: **55 worktrees, 40 of them holding unlanded modifications, 370
unlanded file-modifications** — against 7 lanes running. The lane count was never the problem. A lane
that has finished but whose patch is not in the branch is **work in progress wearing a different name**,
and 370 files of it is the real queue.

Reproduce the number, because a limit nobody can measure is a wish:

```sh
for w in /tmp/wt-*; do [ -e "$w/.git" ] || continue
  printf '%-22s %-28s dirty=%-3s\n' "$(basename "$w")" "$(git -C "$w" rev-parse --abbrev-ref HEAD)" \
    "$(git -C "$w" status --porcelain | wc -l)"; done
```

## The limits, derived from a measurement instead of a guess (revised 04:40)

The first version of this file said **5 lanes**. That was a guess about capacity, and the measured
numbers now say which constraint actually binds:

| what was measured | number | what it means |
|---|---|---|
harness capacity | **8 subagents at once** | not the limit — slots were never scarce |
commits with **no equivalent** in the branch (`git cherry`) | **11** across 8 worktrees | the real backlog is *small and knowable*, not a mountain |
worktrees holding unlanded **file modifications** | **354** across 50 of 58 | the residue is hygiene: landed lanes whose worktree was never removed |
landing cost, measured tonight | ~6–10 min per patch (apply, checks, commit, verify) | this, times lanes finishing, is the throughput ceiling |
a lane's own duration | ~25–45 min | Little's law: ≤2 patches waiting ⇒ ~5–8 code lanes is fine *if* landing keeps up |

So the count was never the wrong instrument; **it was measuring the wrong thing.** The limits are now:

| limit | value | crossed means |
|---|---|---|
**running lanes** | **8** (the harness's own number) | a lane waits; nothing is lost |
**code lanes holding an unlanded patch** | **≤ 3** | land before launching; #81's board row is the check |
**oldest unlanded patch** | **≤ 60 min** (p50 ≤ 20) | the oldest patch is the next action, before any new lane |
**my own uncommitted product code** | **0** | move it to `/tmp` now |
**a study** | does not count against the code-lane limit | its output is a document, not a patch |

**Why 5 code lanes and not 8, when the harness allows 8:** every code lane ends in a patch *I* must
land and verify, and 8 simultaneous patches means 8 merge conflicts to resolve at once — the collision
channel, not the agent channel. The extra slots go to studies and to lanes whose path claims are
**Slots are 8, with a CPU clause (14 Dec, owner's call).** Six heavy lanes + up to **two CPU-light lanes** (readers,
git, docs, parsing records — no suite, no compose, no multi-frame shoot). The two light lanes are the point of the
clause: they let measurement and triage proceed while the machine is busy, because they cost seconds, not cores. A
lane that turns out to be heavy is measured, not assumed — if `make cost` says otherwise, it moves to the heavy count. The eight-lane era ended when the owner
started working alongside the agents: CPU load matters more than parallelism once the machine is shared. The
current eight are allowed to finish; **no new lane launches until the board is at six or fewer.** A reinstatement is a turn in a slot until the log
arrives, so **launching every lane leaves the data channel with nowhere to live** — the mistake I made
at 06:xx, with eight running and no slot to ask a finished lane anything. The budget is therefore **6 lanes
+ 1 reinstatement slot** (7 total), and the reinstatement is **one at a time** — not a batch: the log arrives while the slot is held. The order is fixed: **a completing lane
hands its slot to its own reinstatement first, and a new lane starts only after the log is in the file.**
A refill before the log is a refill that costs the only record of how the tool was used.

**Every commit names its paths — including mine, including an ADR.** In a shared checkout the index is shared
state: a plain `git commit` takes whatever any lane has staged. My own ADR commit swept six of a lane's staged
tooling paths into an ADR message, which now describes its contents wrongly. The rule: `git add <paths>` then
`git commit -F - -- <paths>`, and **check `git diff --cached --name-only` before the message**.

**Up to two landers, never three — and only with the two disciplines.** The rule began as "one lander" because
three of them collided; but serializing landings while slots sit idle is its own waste (three landings queued,
three slots empty). The collision had exactly two causes, both now rules: **plain `git apply` (never `-3`,
which stages into the shared index)** and **`git commit -F - -- <paths>` (never a bare commit)**. With those
two honoured, two landers may run; a third waits. Every lander also prints `git diff --cached --name-only`
before its message, so a sweep is caught before it is committed. Three landing lanes ran concurrently on
one branch; the tip ended up carrying another lane's `ruff S603` and an over-budget test file, and the
claim-kit lander had to prove its own commits clean in a *detached* tree because the shared tip was no
longer trustworthy. A lander commits to the same ref every other lander commits to, so it is serial by
nature: **at most one landing lane alive**, and the next starts when the previous reports — not when a
slot frees.

disjoint, which `make lanes` already makes machine-checkable. If landing is delegated (a landing lane
holds the queue), the code-lane limit rises to 6; it does not rise to 8, because a conflict set of 8 is
what makes a merge take an evening instead of ten minutes.

## The board (one command, and its numbers)

`make board` should print, in one screen and with no interpretation:

```
lanes        7 running · 5 code · 2 study        (limit 5 code)
patches      40 worktrees with unlanded files · 370 file-modifications
             oldest <lane> 52 min · p50 18 min  (limit: 2 older than 60)
branch       a3f4c9ba · 12 commits ahead of origin/main
claims       8 live · 3 stale (a lane ended and did not release)
todos        9 in_progress · 4 with no lane (a lie of the same family as a green gate)
```

Every row is a count or a time, never a status word. `todos in_progress with no lane` is the check that
caught me marking three completed mid-flight; it belongs on the board, not in my memory.

## Fill the eight, always — until the PR is open

**No lane slot sits idle while the slate has a brief and no constraint blocks it.** Eight lanes run at all times;
the ninth slot is a reinstatement. Three things may hold a slot shut, and only three: **≤2 landers**, **two lanes
whose claims would overlap**, and **a patch older than 60 minutes that must be landed first**. Everything else is a
reason to launch, not a reason to wait — and the brief it launches comes from the todo slate in the same turn, with
the brief written as a file before the prompt.

## The ritual at every landing — four questions, twenty seconds

1. **Did I read the artefacts before the narrative?** If not, the score is the lane's opinion.
2. **Is a patch now unlanded that I created?** Land it before anything else.
3. **What did I re-derive today that is already written down?** One line into the topical `recon/<topic>.md`, or the
   next lane pays it again. The size-budget semantics cost a lane ten minutes; the recon line exists now.
4. **Did my own files break someone?** Scratch in the shared tree, a claim left standing, a ledger not
   regenerated. Check `git status` of the shared checkout *before* launching anything.

## My failure log — each with the fix that makes it impossible to repeat

| failure | cost | fix now in the system |
|---|---|---|
6 briefs carried a false premise (a command that did not exist, an example the tree cannot produce) | ~a lane-hour in total; two corrections came back at the top of reports | briefs must name the command **and** the file:line that proves its premise; `HEAD.md` says a brief is a hypothesis |
3 todos marked completed while the lane was still running | one tombstone, three reopenings, and a board that lied | *a todo is completed when a commit or report exists*; the board counts in-progress-without-a-lane |
a scratch file of mine reddened the shared gate | one lane's false NOT SAFE, and a wasted diagnosis | limit 3 above: my uncommitted product code is 0 |
reading a file that came back **cut** four times in one lane | tokens and minutes on every artefact | re-read with `offset`/`limit` at the first sign, never re-ask the same way |
55 worktrees, 40 with unlanded work | the queue nobody was watching; zombie branches from landed lanes | board row 2; a worktree is deleted at landing, not at leisure |

## Landing: the creator writes a pack, someone else lands

Written into `briefs/LANDING.md` with tonight's evidence: the lander who found the 1 148-plan contradiction was
**not** the lane that reported it, and the pr-stack lander found the draft's replay bug because its input was the
proof, not the report. **Independence is the product; a creator's context is portable only as an artefact** — so
the creator hands over a pack (patch, commits, numbers with commands, proof, traps, leftovers) and does not land,
unless the landing needs a judgement only it can make.

## What I will not do

- **Not implement.** Not a reformat, not a budget row, not a test fix — those are slots, and every one I take is a slot burned and context spent on a diff instead of a decision. The manager's work is the brief, the ruling, the review and the board; if a fix is smaller than the brief that would describe it, that is a landing lane's job, not mine.

- **Not launch while a patch is unlanded.** The temptation is a full board; the cost is a merge.
- **Not answer a lane's design question with a mechanism** — `briefs/ANSWERING.md`.
- **Not narrate a lane's report back.** The reply carries decisions, numbers I checked, and the board;
  the lane's own report is in its evidence folder for whoever wants it.
- **Not measure myself by how many lanes are running.** The manager's numbers are **landing latency**
  (completion → commit, p50 and p95) and **unlanded count**. Both go on the scorecard beside the catch
  rates, because a harness that judges everything and its own throughput judges nothing.

## The one-sentence rule

**If the board has more than two unlanded patches, my job is not to start the next lane — it is to land
the oldest patch, and the next lane can wait ten minutes without the repository noticing.**

## The promise, and the two mechanical checks that hold it

Written after the owner's correction: **fifteen lanes finished without a log, and three landers collided.**
Resolve is not the fix; a ritual with a check is.

1. **Every launch turn prints a board line.** No `Agent` call in a turn that does not also show the slot
   count and the oldest unlanded patch. If the board cannot be printed, nothing is launched.
2. **A completion is a reinstatement, not a vacancy.** The slot goes to the lane that just finished; a new
   lane starts only when its log file exists (`worklogs/<lane>/lanes.md`). `OWED.md` is the ledger and it
   only shrinks.
3. **One lander, ever.** The next lander starts after the previous reports.
4. **A patch waits no more than 60 minutes**; past that, landing is the next action and no lane starts.
5. **Every brief's numbers are commands I ran in the last hour**, or the number is labelled *the lane must
   measure this*.

**The checks that make it not a promise:** `make routine` (owed logs, unlanded age, slot budget, last
landing latency — non-zero exit when the routine is broken) and the owner's own view of the transcript,
where a launch without a board line is visible.

## Completion is a shape, not a signal (14 Dec, after a lane "completed" mid-sentence)

An agent that ends its turn without a report is reported by the harness as **completed**. Tonight one such lane had
written a 25 KB red test and no module: the status said done, the worktree said otherwise. That is the same class as every
number we deleted — *a status that reads green while the work is unmeasured*.

**A lane is closed only when all three exist**: (1) a report in the `briefs/HOWTO-report.md` shape, (2) a work log at
`evidence/worklogs/lanes/<lane>.md`, (3) **at least one commit** on its branch. Anything else is `INCOMPLETE`, and the
manager treats it as CONTINUE: same worktree, same tip, brief reissued with the dead lane's claims marked unverified.

**The heartbeat:** any running lane with **0 commits at 25 minutes** gets one steer — *"commit what you have now, then
continue"* — because a lane's untracked bytes are the only asset that cannot be re-derived from the record.

**Why this is the right fix and not a bigger agent:** the failure is not intelligence, it is *durability*. A mechanism that
makes every artefact durable at creation costs one `git add`, and it protects against every future ending — context,
crash, provider, model swap.

## A page is born with a reader — and dies on a count, not on an opinion (14 Dec)

**Every body of text is born with three things: a reader (one question that routes to it), an index entry, and a
supersession field — `status: live | archive | superseded-by: <path>`.** A page with no reader for **90 days** is archived
**with its count printed** — files, bytes, citing files, the lanes that named it — by the lane that finds it, in the same
commit as the move. Muscle is bytes a question routes to; fat is bytes nobody reads; **neither is a line count**.

Measured 14 Dec (`evidence/lean/CENSUS.md`, every number with its command):

| body | files | bytes | routed from an index | named by ≥1 lane |
|---|---|---|---|---|
`docs/adr/*.md` | 231 | 1 663 212 | **69/231** | 74/231 |
`docs/*.md` | 54 | 1 120 792 | 44/54 | 44/54 |
workflow root `*.md` | 56 | 1 173 647 | **1/56** | 35/56 |
`briefs/*.md` | 54 | 195 719 | 2/54 | 16/54 |
`recon/*.md` | 12 | 67 563 | **8/12** | 9/12 |

The three history archives were **621 226 B — 53 % of the workflow root, 1 of 56 routed** — and now sit in
`evidence/archive/` with a three-line pointer at each old path. The prose was never the problem: **4.1 MB of docs against
31 GB of untracked artefacts** (`agent-workflow/evidence` 14 GB, `cache` 12 GB, `review` 4.5 GB). Cut prose by its reader;
cut artefacts by their date.

**This file is not the durable record** — `harness-local/` is gitignored (`.gitignore:12`), so MANAGER.md has no history.
The decisive numbers live in the commit message and in the tracked `evidence/lean/CENSUS.md`. That asymmetry is itself a
finding: *a rule written only here dies with this checkout.*

## A worktree dies at close, and never silently (14 Dec)

**A lane removes its own worktree at close — or the lander does at landing — with `git worktree remove <path>`: never
`rm -rf`, never `--force`, and never a dirty tree.** A dirty tree is work; a script may print it with its file count and
must stop there. The check is one command, and the class is what decides, not the age:

```
python3 evidence/lean/sweep_worktrees.py          # dry-run: prints every worktree, its class and its verdict
```

It exits without removing anything unless given `--execute`, and even then it removes only **EMPTY** and
**LANDED-OR-BEHIND** — after re-proving, per worktree, that `git status --porcelain` is empty and that a detached HEAD is
an ancestor of the shared tip. Measured 14 Dec: **144 worktrees → 121**, 23 removed (3 EMPTY, 20 landed/detached scratch),
0 failed; the 3 DIRTY-STALE printed and kept; the 9 AHEAD-IDLE (600–823 commits, product studies) and 11 OTHER-REPO-STUDY
left to the owner.

**`make worktrees` does not exist yet** — so no doc may cite it. Until it does, the scorecard's *unlanded patches* row
plus the dry-run above are the trend line, and the target to build is one script that prints every worktree **idle > 7
days with its class**, so the heap cannot grow silently again.

## "Empty" needs three witnesses (14 Dec, after a sweep nearly deleted a live lane)

A sweep treats a worktree as EMPTY when it has no commits and no dirty files. A lane in its first 20 minutes looks exactly
like that — it is *reading*, which changes nothing on disk. Tonight a recovery lane spent 45 minutes scanning 80 branches
without a commit, and its worktree was indistinguishable from garbage.

**The rule:** a worktree may be removed only when **no commits, no dirty files, no STATE.md, and no live claim** — all four.
The claim ledger is the one witness a sweep cannot infer from git, so a sweep consults `make lanes` before it removes
anything, and an unclaimed-but-recently-touched worktree (dir mtime < 2 h) is printed as `ACTIVE? (no claim, recent mtime)`
instead of removed.
