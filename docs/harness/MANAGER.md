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

`make board` (planned) should print, in one screen and with no interpretation:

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

## A red is green-base debt: fixed, or accepted with an expiry (14 Dec, owner's ruling)

**A landing is refused while `make reds` exits non-zero.** The record is `evidence/reds.jsonl`, one row per red:
`fixed`, or `accepted` with a **reason, an owner and an expiry**. "Pre-existing" is not a status and never was —
three lanes in one night each spent a turn proving a red was not theirs, and each was right, and each was still
standing on a broken floor; the tax lands on every measurement after it, and the exception becomes permanent by
being named. `1` is an untracked, open, expired or regressed red (a row marked fixed whose test is red in this run);
`2` is a tree that cannot vouch for itself — uncommitted work, or a run that wrote no report — never `0 reds`.
Fixing beats accepting, and an acceptance is a date, never a place to put a red.

## A review is of a sha, it expires, and a finding is a row (14 Dec, the kit's seventh artefact)

**Every other artefact measures; this one disagrees — and it is the only one that can overrule an
author.** One review on 14 Dec found seven checks running in no workflow, an `AGENTS.md` claim false
in three copies, and a `capacity-report` printing `—` with exit 0, each against a confident and
wrong author summary. So a review is a row in `evidence/reviews.jsonl`, never a page of prose;
`make reviews` lists the rows and its two judges are the whole rule:

- **`make reviews ARGS=--check`** exits `1` on a row this reader cannot honour — no `expires`, an
  invented verdict, `independence: self`, a **`subject_sha` this repository has never held**, or a
  finding that is in no `evidence/reds.jsonl` row. *An unaddressed finding is a reds row, not a
  paragraph*: a finding names a `ref`, and the `reds` row with that `id` is what tracks it. Naming
  the row is not fixing it — that is what the `reds` row's own state and expiry are for — but it is
  the difference between work and a diary.
- **`make reviews ARGS=--due`** exits `1` when a review is past its `expires`, and lists the ones
  expiring within 14 days and the ones whose subject has **moved** since `subject_sha` (`STALE`).
  The same rule as an expired acceptance, for the same reason.

**`make crit PAGE=<a rendered .html/.png/.pdf on disk>`** is the same protocol for a page — the art
critique we had never run. It prints the five questions (*what did you see first · what did you
skip · what could you not tell · what would you cut · what would you keep*) and records one row with
`grid: "crit"`, so a page nobody has looked at is visible as `not yet worth reading` in `make
reviews` instead of absent. It refuses anything that is not a rendered artefact
(`NOT MEASURED (no page at <path>)`, exit 2), takes no screenshot and asks no model: the reviewer
looks and writes. **A page review is the one artefact that can overrule a pixel count.**

**Where it gates.** Before an instrument is called `trusted`: a row with a verdict other than `not
yet worth reading` and an `expires` in the future. Before a landing it is not required — but a land
with `NO METRIC` *and* `NO REVIEW` is the first deletion candidate. Monthly: `--due`. The three
reviews that predate the ledger (docs, workflow, instruments) carry **`backfilled: true`** and are
quarantined from every coverage total, exactly like the claims register.

## My failure log — each with the fix that makes it impossible to repeat

| failure | cost | fix now in the system |
|---|---|---|
6 briefs carried a false premise (a command that did not exist, an example the tree cannot produce) | ~a lane-hour in total; two corrections came back at the top of reports | briefs must name the command **and** the file:line that proves its premise; `HEAD.md` says a brief is a hypothesis |
3 todos marked completed while the lane was still running | one tombstone, three reopenings, and a board that lied | *a todo is completed when a commit or report exists*; the board counts in-progress-without-a-lane |
a scratch file of mine reddened the shared gate | one lane's false NOT SAFE, and a wasted diagnosis | limit 3 above: my uncommitted product code is 0 |
reading a file that came back **cut** four times in one lane | tokens and minutes on every artefact | re-read with `offset`/`limit` at the first sign, never re-ask the same way |
55 worktrees, 40 with unlanded work | the queue nobody was watching; zombie branches from landed lanes | board row 2; a worktree is deleted at landing, not at leisure |

## Landing: the creator writes a pack, someone else lands

Written into `docs/harness/LANDING.md` with tonight's evidence: the lander who found the 1 148-plan contradiction was
**not** the lane that reported it, and the pr-stack lander found the draft's replay bug because its input was the
proof, not the report. **Independence is the product; a creator's context is portable only as an artefact** — so
the creator hands over a pack (patch, commits, numbers with commands, proof, traps, leftovers) and does not land,
unless the landing needs a judgement only it can make.

## What I will not do

- **Not implement.** Not a reformat, not a budget row, not a test fix — those are slots, and every one I take is a slot burned and context spent on a diff instead of a decision. The manager's work is the brief, the ruling, the review and the board; if a fix is smaller than the brief that would describe it, that is a landing lane's job, not mine.

- **Not launch while a patch is unlanded.** The temptation is a full board; the cost is a merge.
- **Not answer a lane's design question with a mechanism** — `docs/harness/ANSWERING.md`.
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

**The checks that make it not a promise:** `make routine` (planned; owed logs, unlanded age, slot budget, last
landing latency — non-zero exit when the routine is broken) and the owner's own view of the transcript,
where a launch without a board line is visible.

## Completion is a shape, not a signal (14 Dec, after a lane "completed" mid-sentence)

An agent that ends its turn without a report is reported by the harness as **completed**. Tonight one such lane had
written a 25 KB red test and no module: the status said done, the worktree said otherwise. That is the same class as every
number we deleted — *a status that reads green while the work is unmeasured*.

**A lane is closed only when all three exist**: (1) a report in the `docs/harness/HOWTO-report.md` shape, (2) a work log at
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
`archive/` with a three-line pointer at each old path. The prose was never the problem: **4.1 MB of docs against
31 GB of untracked artefacts** (`agent-workflow/scratch` 14 GB, `cache` 12 GB, `review` 4.5 GB). Cut prose by its reader;
cut artefacts by their date.

**This file is not the durable record** — `harness-local/` is gitignored (`.gitignore:12`), so MANAGER.md has no history.
The decisive numbers live in the commit message and in the tracked `evidence/lean/CENSUS.md`. That asymmetry is itself a
finding: *a rule written only here dies with this checkout.*

## A worktree dies at close, and never silently (14 Dec)

**A lane removes its own worktree at close — or the lander does at landing — with `git worktree remove <path>`: never
`rm -rf`, never `--force`, and never a dirty tree.** A dirty tree is work; a script may print it with its file count and
must stop there. The check is one command, and the class is what decides, not the age:

```
make worktrees ARGS=--dry-run                     # prints every worktree and its prune verdict
```

It exits without removing anything unless given `--execute`, and even then it removes only **EMPTY** and
**LANDED-OR-BEHIND** — after re-proving, per worktree, that `git status --porcelain` is empty and that a detached HEAD is
an ancestor of the shared tip. Measured 14 Dec: **144 worktrees → 121**, 23 removed (3 EMPTY, 20 landed/detached scratch),
0 failed; the 3 DIRTY-STALE printed and kept; the 9 AHEAD-IDLE (600–823 commits, product studies) and 11 OTHER-REPO-STUDY
left to the owner.

**`make worktrees` now exists** (`scripts/worktree_prune.py`, 16 Dec): the table, `ARGS=--dry-run` the plan and
`ARGS=--apply` the pruner (merged, clean, unprotected, not touched in 2 h; reviewed-clean-unlanded kept as `queued`);
the lander removes its own worktree and branch after the merge (`HOWTO-change.md`). The old
`evidence/lean/sweep_worktrees.py` is not on this tree.

## "Empty" needs three witnesses (14 Dec, after a sweep nearly deleted a live lane)

A sweep treats a worktree as EMPTY when it has no commits and no dirty files. A lane in its first 20 minutes looks exactly
like that — it is *reading*, which changes nothing on disk. Tonight a recovery lane spent 45 minutes scanning 80 branches
without a commit, and its worktree was indistinguishable from garbage.

**The rule:** a worktree may be removed only when **no commits, no dirty files, no STATE.md, and no live claim** — all four.
The claim ledger is the one witness a sweep cannot infer from git, so a sweep consults `make lanes` before it removes
anything, and an unclaimed-but-recently-touched worktree (dir mtime < 2 h) is printed as `ACTIVE? (no claim, recent mtime)`
instead of removed.

## A claim cannot tell "writing" from "died writing" (14 Dec, found inside a recovery lane)

The ledger held `claimed by recovery since 12:13` **an hour after that lane was killed by a watchdog** — the first evidence
anywhere that the dead lane had reached its deliverable's file. A live claim and a dead lane's claim look identical, and the
cost is a lane that must ask permission from a ghost.

**The rule:** `make lanes ARGS='--prune'` releases claims whose owner is gone — no process, no recent commit, and older than the
brief's budget (default 90 min). Print every prune with its age; never prune silently. Until that lands, a lane that finds a
stale claim names it in its report rather than waiting on it.

**A platform fact, measured 15 Dec:** `command -v timeout` → **rc 1, absent** on this machine, so the "`timeout` has been installed"
line this page carried since 14 Dec was **false** and a lane that believed it ran unbounded (§80: no page may teach a command that does not run).
Bound a command with whichever of these the box actually has, and **echo the child's own rc** — a cap that swallows the code is the defect
§70 measured:

```
command -v timeout && timeout 30 git fetch      # when present: the cap is the tool's own   (rc 124 on expiry)
perl -e 'alarm shift; exec @ARGV or die "cannot exec: $!\n"' 30 git fetch   # present here: rc 0, and rc 2 for a missing binary
```

The `perl` line was `'alarm 30; exec @ARGV' 30 git …` until 15 Dec and **executed a program named `30`** — `perl` set the alarm but `exec`
ran `30`, which does not exist, so `exec` failed **silently and perl exited 0 with a 0-byte stderr**: the command never ran and the receipt
said success (§70, §80). `shift` consumes the `30` as the alarm and leaves `git` in `@ARGV`; `or die` is the half that makes a missing
binary say so — measured `rc 2`, **39 B** of `cannot exec: No such file or directory`, where the same call without `or die` is `rc 0`,
0 B. **A cap that cannot show the child's rc is not a cap** — it is a receipt for a command that may never have started.

## Only the lander writes to the shared checkout (14 Dec — a lane watched its edits revert)

A capacity lane editing `scripts/memguard.sh` **in the shared checkout** saw its change revert between two edits at 12:33, and
another lane's hunks vanished in the same window. Seven lanes were live; any of them can run `git checkout -- <path>`, and one
did. The red test survived only because it had been committed first.

**The rule:** a lane's edits happen in its worktree, never in the shared checkout. Writing to the integration branch is the
**lander's** job, one landing at a time, with a claim on the paths. If a lane must read the shared checkout (the lake, receipts,
the runs dir), it reads; it does not write. A lane that finds uncommitted changes it did not make names them and leaves them.

## Two capacity rulings (14 Dec)

1. **`load_ceiling` ships OFF, as an opt-in rung.** The design default was `0.35 × nproc ≈ 6.3`; the measured `load1` here was
   **31.13 at 18 cores** while the fleet ran, so the default would have refused *every* guarded run after `wait_s` — the failure
   the design itself predicts. The mechanism is implemented and tested; turning it on is uncommenting one line **and** recording
   the baseline `load1` that justified the number. A queue that prints `load_ceiling: off (measured 31.1 at 18 cores)` is honest;
   one that silently refuses is broken.
2. **`reserve_mb` is deleted.** Nothing enforces it, and a promise that reads like a fence is worse than no key: `ram_mb` is the
   per-run guard that actually kills a run, and it is measured.

## Green-base rulings (14 Dec) — two, both about "unmeasured is never green"

1. **A collection error is a hard red, always.** `--continue-on-collection-errors` stays (it lets the other suites report),
   but a suite that collects nothing **exits 1** and its row is `BROKEN(collection)`, which **cannot be accepted**. Reason: an
   acceptance is for a known, bounded defect with an expiry; a tree where collection fails has *every test unmeasured*, and an
   expiry would keep the worst state green for days. The one-line change is worth it.
2. **An accepted row is re-checked at the tip before landing.** `capacity-module-missing` was true at `56e751e71`; if the module
   exists at the integration tip, the row flips to `fixed` — a ledger that keeps a stale acceptance is the same lie as a stale
   pin.

## The bottleneck is landing, not building (14 Dec, from the instrument review)

The blind reviewer found that **most of tonight's instruments are not on the integration branch** — `harness/scorecard/`,
`harness/reds/`, `evidence/context/`, `evidence/lean/` live on unmerged lane branches, so it had to review each at its own tip
SHA. Two lanes then reported "`make scorecard` does not exist" and used a substitute. **That is the current state of the
harness: built faster than landed.** From here, a lane that builds an instrument ends with a landing pack, and the lander's
queue is the only work that raises the floor.

## The bar every harness part must clear (14 Dec, owner ruling: "mediocre bloat is not worth maintaining")

A target, script or instrument exists only if it does at least one of these, **and names the evidence for it**:

1. **computes a fact** bash cannot (a join, a percentile over a log, a blob comparison);
2. **makes a refusal** bash would not (a budget, an expiry, a `NOT MEASURED`, a non-ancestor base);
3. **writes a record** that outlives the run (receipt, ledger row, evidence file).

Plus two obligations, both checkable: **a second reader** (a script, gate or lane that consumes it) and **an invoker** (something
that runs it — a target, a gate, a workflow). Tonight's reviewer found **six instruments invoked by nothing**, a
`capacity-report` printing `—` with **exit 0**, a `reds` that does not run bare, and a `scorecard` crashing on a JSON `null`.
That is what "maintained" means here: *invoked, consumed, and proven able to refuse.*

**Consequences, applied from now on:**
- The census is a **ceiling that only shrinks**: adding a target requires `--supersedes` or a verb subcommand; a target with no
  reader and no invoker for two audits is **retired with a deprecation notice**, not kept "just in case".
- `make explain` gains three fields per target: `record` (what it writes, or `none`), `readers` (n), `invoker` (target/gate/CI or
  `manual`). `manual` + `readers: 0` is the deletion queue, printed.
- `make instruments` runs every declared instrument once and fails when one cannot refuse a malformed input — a non-human reader,
  because tonight's reviewer cost 75 minutes to find what a script would have found in 90 seconds.

## Blind lanes are the goal, briefed lanes are the crutch (owner's intent, 14 Dec)

Right now every brief names the tools. **That is a temporary scaffold, not the design.** The target state is a lane that receives
a *problem* and a *verification contract* — what would prove it — and must discover the commands itself, with
`docs/harness/README.md`'s question router, `make explain ARGS=--map` and `make search` as the only index and the work log
recording what it could not find. The measured justification: `not_known` is the largest skip
class (10 rows), so discovery is already the failure mode; making lanes blind without fixing that would just multiply it.

**Order of operations:** (1) the routed index must answer the twenty real questions in ≤ 2 KB (the étude says 53 KB today);
(2) `make selftest` must exist so a blind lane can verify its own work without being told the commands; (3) only then drop the
five-command list from briefs to a single line (`start with: make search TERM=<your problem>`). **A blind lane in a low-visibility
repo is a lost lane; a blind lane in a high-visibility repo is the self-improvement we are actually building.**

## Break-first: no compatibility shims in a high-speed phase (owner ruling, 14 Dec)

We are in an ambitious build phase, not a maintenance window. **Break it, fix it, delete the shim.** The default is now:

- **No pointer files** where a sweep can rewrite the references in one pass; no aliases for retired targets (delete them and fix
  the callers); **no legacy parsers** for old row shapes (migrate once with a throwaway script, then delete the script); no
  deprecation windows unless a *tracked* doc or a **gate** names the old form.
- **The one test for a shim:** would removing it cost more than ten minutes of sweeping *and* leave a caller broken at runtime with
  no error message? If not, remove it. A pointer that "keeps old paths working" is a shim; a **gate that reads the old path** is a
  caller that must be fixed, not preserved.
- **Migrations are one-offs**: run, verify, delete. Keeping the migration code is the shim wearing a hat.
- **Exceptions must be written with an expiry** in the same place the shim lives (`DEPRECATED (until <date>, because <one line>)`)
  and the audit retires them.

**Applied immediately:** `harness-docs`' three-line pointers in `harness-local/agent-workflow/briefs/` are to be **replaced by a
sweep** that rewrites the ~14 intra-standard references to `docs/harness/…`; receipt/session `schema` legacy parsing goes; retired
targets lose their aliases.

## Slots: 9 — six build, two light, and one study (owner ruling, 14 Dec)

| slot | kind | examples |
|---|---|---|
**6** | building lanes | code, gates, splits, landings |
**2** | CPU-light | readers, git, docs, parsing records |
**1** | **study** | mining logs, interviewing lanes, blind reviews — *the data-gathering slot* |

The study slot exists because our weakest channel is **qualitative data**, and the work that produces it (log mining, interviews,
blind review) competes badly for a building slot: it never feels urgent, and it is exactly what makes the next ten decisions
better. **A study lane is read-only over other lanes' records, states its method, and never ships code** — if it starts writing
code, it has become a building lane and must move to a build slot.
