# Studies — how we prove the harness is world class instead of saying so

**TL;DR:** this file measures the instruments, not the repo: a harness that judges merges and was never judged is a mirror.
The one rule is pre-registration: hypothesis, instrument, sample and judge before the run.
Seven studies follow, two of which decide whether the harness is trusted; reuse is measured, not hoped.
How a study is run, the self-improvement loop it feeds, and the harness measuring itself are the rest.

Everything else in `harness-local/agent-workflow/` measures **the repo**. This file measures **the
instruments**, because a harness that judges a merge and has never been judged itself is a mirror.

**The one rule:** a study is **pre-registered**. The hypothesis, the instrument, the sample, the judge
and the *kill criterion* are written into `evidence/studies/<id>/PROTOCOL.md` **before** the first data
row, and the result is written beside it afterwards — including a null or a loss. A study whose
protocol was written after the data is an opinion with a table.

## What we borrow, and the method we actually take

| field | what they do | what we take, as a method not a metaphor |
|---|---|---|
**medicine** | pre-registration, blinded scoring, and the pair *sensitivity / specificity* | every detector is scored **both ways**: how many real defects it catches, and how often it blocks a clean change. We have measured the first and **never** the second. |
**manufacturing (SPC)** | control limits on a process, not pass/fail on a part | `mttc` gets a control chart with an upper limit; a rising trend is a finding before it is a failure |
**aviation** | the black box records; the crew does not self-report | per-lane transcripts (`outputTranscript`), never "how useful was the harness?" |
**compilers** | differential testing: two implementations, one oracle | defect replay (branch vs parent+test) and mutation score are the same idea on tests |
**museums** | the hang test: a work is judged standing back, by a stranger | the report page is judged at arm's length in 5 minutes by someone who did not build it |
**lean** | WIP limits and *andon* — a red stops the line **only when attributed** | at most 8 lanes; a red stops a lane only with its owner named (that is what `verdict` is for) |
**typography** | proof at 100 %, never at thumbnail size | every page and every report is judged at real size, side by side with a reference |

## Discovery is a feature of layout (a manager decision, 14 Dec 03:20)

Two of two reinstated lanes never ran `make find` or `make who` (since retired) before designing, and one found
`make verdict` by grepping the lake's consumers after twelve minutes of reading. S4 was written to
measure that, and it measured **0 of 2 discovered**. The honest reading is not "lanes skip tools" — it
is that **a tool which must be remembered is not an instrument, it is a habit**, and habits are the
cheapest thing to lose under deadline.

So the design changes, and the study changes with it:

- **The kit moves to the moment of need.** `make lanes CLAIM="<paths>"` is the one command every lane
types before its first edit; it will print, per claimed path: who imports it, which tests reach it, the
gate that owns it, and the nearest existing thing by concept (`make find`, since retired — the kit now prints `make
search TERM=<word>` instead). No lane has to remember.
- **S4 is retired as a discovery test and reborn as a use test.** Once the answers are printed, the
question is no longer "did it look" but "did the numbers change the decision" — a lane that claims,
sees `0 of 3 owner tests executed`, and still says "verified" is the finding. A scenario everybody
discovers is a scenario to retire; that is the program's own rule.
- **What stays as it was:** the beta scenarios S1–S3, S5–S6 keep their traps, because those measure
*whether the cheap path exists at all*, not whether it was remembered.

This is the first place where a study changed the product rather than grading it, which is the point of
running them at all.

## The seven studies

Status: [[Observed]] measured tonight · [[Partial]] measured on one axis · [[Unstarted]] protocol only.
Every "instrument" cell is a command a stranger can run.

| id | question | instrument | today | kill criterion (written now) |
|---|---|---|---|---|
**S1 sensitivity** | of the defects this repo has already shipped, how many would the suite have caught? | `make defect-replay` | **14 / 19 / 78 = 74 %**, CI 51–88 %, 5 blind spots named [[Observed]] | below 60 % on held-out defects ⇒ the suite's claim is withdrawn from the PR body |
**S2 specificity** | how often does the merge gate block a **clean** change? (false alarms) | `make verdict` replayed on 20 revision of `origin/main` history | **FIXED AND RE-MEASURED** — S2b: 13/20 blocked, 6 real false alarms, **0 SAFE**; after ADR-0194 the same 20 rows give **5 SAFE, false alarms on clean changes 0/10 (0 %)**, 2 true positives beside the rate, 7 transplant artefacts, 1 drift [[Observed]]. Still **advisory**: n=20 is below the 25–30 the criterion names | promotion needs ≤5 % on clean changes **and** the two strata (20 clean + ≥5 with a real run) |
**S3 cause** | how long from a red test to its cause, with the kit vs without? | two arms on the same defect, commands and wall time from transcripts | proposed, no arm run [[Unstarted]] | no ≥2× difference ⇒ the mttc claim is not published |
**S4 discovery** | does a lane that is **not told** about the harness find the cheap path? | beta scenarios S1–S6, three runs each | 4 rows known, **1** reproducible, 2 UNSCORABLE [[Partial]] | 0/3 on a scenario ⇒ a task-level fix, never a doc |
**S5 cost** | what does one gate cost, and what does it save? | `make cost`, `verdict` timing, suite peaks | single file 1 818 MB; `-n 4` 10 047 MB; verdict ~5 s [[Partial]] | a tier-A gate over 60 s ⇒ demote it |
**S6 extension** | can someone add a gate, source, style — or a **whole comparison** — with data alone, never reading the code? | a new gate from `scripts/stack_rules.json`/`catalogue` + a doc, by a non-author; and a second composition experiment reusing the engine A/B seam | 45 make targets classified; 27 gates carry a decision; engine A/B is a portion of the app, not a script [[Partial]] | needing a code change for a data-shaped choice, or a second experiment that forks the first instead of configuring it, ⇒ the seam is wrong |
**S7 lean** | is the tree getting leaner where it matters — and where is the duplication? | net lines, module fan-in, `make find` duplicate homes, size debt trend | `reach` deleted (1 720 lines); 30 over ceiling named [[Partial]] | a module whose fan-in grows without a test ⇒ split or delete |

### S2 result, and the successor it forces (recorded 14 Dec, 03:55)

**S2 produced no rate, and that is the finding.** `make verdict` exists only on this branch: `git
cat-file -e origin/main:scripts/verdict.py` → absent, and `git branch -r --contains 67857273` → this
branch only. So the gate was measured against a population that cannot contain it, and the run's 20
identical rows are the instrument naming its own absence. Verdict: **UNSCORABLE, not 0 %**.

**S2b, the successor, with its threat named:** transplant today's gate into each historical tree
(`git checkout -- scripts/verdict*.py scripts/static_delta.py scripts/verify_tally.py scripts/explain_gates.py
scripts/quarantine.py …`) and run it there. That measures specificity honestly *for the gate we will
merge*, and its threat is explicit: the gate reads a repo shape that may not exist at an old sha, so a
block may be a **transplant artefact** rather than a false alarm — each block must be opened and named
before it is counted. N=20, ~50 min warm.

## The two that decide whether the harness is trusted

**S2 is the missing half of every table we have published.** A detector is characterised by both
rates. We quote sensitivity (14/19) and nobody has asked what the gate does to a clean change. It is
cheap to answer and it is the number a sceptical reviewer asks for first: replay `verdict` (and the
evidence gate once it lands) against **20 revisions of `origin/main`** — every one of them merged, all
of them clean by definition — and count blocks, with the reason each block gave. A block whose reason
is a false positive is a bug; a block whose reason is *unknown* is a **missing instrument**, which is
worse, because it looks like caution.

**S3 is the only study that needs a new capability.** Time-to-cause cannot be reconstructed after the
fact from what exists (proved twice: `evidence/attribution/README.md`). Two arms, same defect, same
machine, different instructions:

- **arm A** — "this test is failing, fix it": the lane does what a person does.
- **arm B** — "this test is failing, fix it" **with the kit on screen** (which is what the real repo
  does anyway; the arm is a control, not a trick).

Measured from the transcript: minutes to the **cause** (not to green), commands before first useful
action, tokens, pages read. Judge: an independent replay of the same defect by a third lane that sees
only the two reports. **Blocker, named:** per-lane transcripts need `outputTranscript: true` in
`~/.pi/agent/subagents-lite.json` — a launcher setting, and the owner cannot reload pi in this
session, so it takes effect at the **next launcher start**. **Interim channel, on trial:** every
brief now asks for a **reported** JSONL command log (`evidence/logs/README.md`), written by the lane
as it works. It scores order, hesitation and cost before the first useful action, and it cannot score
verbatim fidelity or anything the lane forgot — so every table built from it carries the label
`REPORTED`. Requested from the next three lanes; dropped if it taxes the work. Until then S3 is protocol-only and says
so wherever it is quoted. The channel we *do* have is the post-hoc reinstatement, which is honest
about its limit: it gives **order, cost and the moment of doubt**, but not the command text, so it
can score discovery and cost and cannot score "which grep did you type".

## Reuse is measured, not hoped (the owner's rule, turned into a test)

Engine A/B was steered to be **a portion of the app** rather than a script beside it, for a reason that
is easy to lose under deadline: if we change how we compose and want to compare again, the comparison
must be a config change, not a rebuild. That generalises to every experiment here, so it gets a test
rather than a paragraph.

- **One seam, two users.** A comparison/test seam is accepted only when a **second** caller uses it
  with data alone: engine A/B (two composition engines) and the next one — a different flow, a
  different style set, a different source mix — configured, not forked.
- **The count is the metric.** `grep -c` of "how many code paths produce a comparison" must stay 1; a
  second one is a defect even if both work, because the second is the one that will rot.
- **Falsifier.** A different lane builds the second experiment, touching only configuration and a
  style row — no edits under `scripts/` or `backend/app/`. If it needs a code change, the seam is a
  script wearing a seam's name and the study fails.

## How a study is run (the routine, so it cannot drift)

0. **Assert the instrument exists in the sample** — 3 s, and it would have replaced S2's 40 minutes:
   for each sampled revision, `git cat-file -e "$R:scripts/<instrument>.py"`. A pre-registration
   written against a tool that is not in its own population cannot produce a valid number, and a
   table of 20 identical error rows looks like data until someone reads the reason.
1. `evidence/studies/<id>/PROTOCOL.md` — hypothesis, arms, sample, instrument command, judge, kill
   criterion, cost in minutes. **Committed before data.**
2. Run the arms into `data/` — raw outputs, never edited. UNSCORABLE is a legal outcome and is counted.
   Protocols must use a `mktemp -d` working directory (a fixed `/tmp/s2/` collided with another
   lane's stale file) and repo-root-relative paths for every file they cite — the first two reads
   of S2 failed on a path that was three levels up.
3. `RESULT.md` — the table, the verdict against the kill criterion, **threats to validity** (load,
   warm caches, one machine, sample size), and the one change it implies.
4. The change is either a **gate** (a threshold now enforced), a **brief rule**, or a **deletion**.
   Nothing else. A study that ends in prose has ended in nothing.

## The self-improvement loop these feed

```
study → number → threshold → gate (enforced)  → re-measured monthly in `make scorecard`
                        ↘ or delete the claim from the docs and the PR body
```

`make scorecard` (#36) is where the seven numbers live together, so a regression in trust is visible
before a reviewer finds it. If a study cannot reach its sample, the scorecard prints **UNSCORABLE**
with the reason — the same discipline the gates use, applied to ourselves.

## The harness measures itself (14 Dec, last hour)

Receipts turned adoption from an opinion into a table, so the harness now has a second subject: **its own cost and its
own use**. `make scorecard` is that page — guarded seconds per lane, gate p50/p95, suite peaks, landing latency, unlanded
patches, adoption rates, and the seven study numbers with their kill criteria — every row bound to an artefact and
`NOT MEASURED` where none exists.

Two rules, learned the hard way in the same hour: **one owner per fact** (receipts own what was *guarded*, the lake owns
what *ran*, the studies own what was *trustworthy* — the page links, never restates), and **a number that moved is printed
with its range** (`verify-docs 142 s → 6 s`, both, until the split lands). A harness that publishes its own cost is the
only kind that can be judged on it.
