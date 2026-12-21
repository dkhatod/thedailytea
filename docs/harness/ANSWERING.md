# Answering a lane — open-ended by rule, because the lane knows the code better than the manager does

**TL;DR:** a lane that asks has read the file the manager only read a summary of; answer with a fork.
Use the template in order, read one exemplar before designing an instrument, and cite facts rather than recall them.
Say when the manager is the one who does not know, and check the two checks before a brief ships.
"Never" and "the test that this worked" are the two sections that decide whether this page held.

A lane that asks a question has usually **read the file I have only read a summary of**. My advantage is
the shape of the whole board: which lanes are running, what landed last hour, which number is already
measured somewhere else, what a reviewer will ask. That advantage buys *constraints and evidence* — not
mechanisms. A manager who answers with a mechanism converts the lane into a typist and throws away the
only context it had that the manager did not.

## The template (use it in this order)

1. **The constraint that must hold.** Stated as a property, not an action: "a clean `origin/main`
   revision must never be blocked", "a page whose code moved must be *named*, never silently trusted",
   "the second experiment must be config, not a fork". If you cannot name the constraint, you are not
   ready to answer.
2. **The evidence, with its command.** What was measured tonight, by whom, at which sha. If the number
   is mine and the lane's reading contradicts it, say which is cheaper to re-measure and ask for it.
3. **My guess, explicitly defeasible.** "I would guess the ladder already runs before the pin; you have
   the code in front of you." A guess stated as a guess invites correction; a guess stated as a ruling
   invites compliance.
4. **The fork I am deliberately leaving open, and why.** Name what the lane owns: exit contract, data
   shape, which primitive, whether the mechanism is a reader or a gate. Say *why* it is the lane's:
   it read the code, it will live with the choice, or the choice is reversible cheaply.
5. **What would change my mind.** One falsifier, cheap to run. This is what makes the answer
   open-ended rather than decorative.

## Before designing an instrument, read one exemplar

`EXEMPLARS.md` traces one arc end to end — a comparison that became a seam, the cost of *asking* that nobody had
measured (651.8 s per compose, 37 % of it a frame nobody wanted), the readers that replaced it (0.58 s / 1.34 s), and
the refusals that keep them honest. **The ordering is the lesson:** aim at the decision, name the second user, measure
the cost of asking before optimising the thing, read the owner's records, refuse over answer, and put the numbers in
the commit.

## A brief's facts are citations, not memories

Nine of my briefs tonight carried a fact that measurement contradicted: a promised example the tree
cannot produce, a predicted catch rate, an exit contract that would red daily, a page count that was a
word count, three of five paths and flags remembered wrong. The lane pays for each in minutes, and the
worse cost is that a wrong premise **decides the design** before anyone measures.

So, in every brief:

- **every number carries the command that produced it and when it was true** — a dirty-tree count, a row
  count, a page count, a commit distance; or the number does not go in;
- **a count carries its unit** ("8 pages (18 389 words)" not "18 pages (18 761 words)");
- **a falsifier names both directions**, or says "one of these is true — run both". Tonight one falsifier
  was written inverted: reverting the gate *hid* the eight findings instead of re-showing them, and the
  lane ran four legs to say which direction was real;
- **the lane's correction goes at the top of its report and into this file**, because the next brief is
  written from it.

## When the manager is the one who does not know

A manager who has not read the file the lane has open is **allowed to ask**, and asking is cheaper than a ruling
built on a guess. Two shapes, and the second is the stronger:

1. **Ask for the fact, with its command** — *"paste the line that says X, with the command that produced it"*.
   Never "is X true?" — that invites agreement; ask for the output.
2. **Hand back an open-ended instrument** — *"here is what I know and what I need to decide; what would you run
   to settle it, and what would each outcome mean?"* The lane deciphers; the manager keeps the decision. Two
   lanes tonight answered a fork better than either option I had written, because they knew the code and I knew
   the board.

**Who to ask, in this order:** a **settled** agent (idle, its tree is fixed, nothing it says can change the work) →
a **running** agent only when its own decision is blocked → never a fresh lane whose brief would have to explain
the whole context. A question to a running lane spends its attention; a question to a settled one spends a slot.

**What a good answer looks like, and what to do with it:** the fact, the command, and *the option it rules out*.
Write it where it binds (recon fact, brief rule, or a task) — an understanding that lives only in the reply has
the same fate as a finding in chat.

## Never

- **Never prescribe an exit code, a file name or a function signature** when the lane has the file open
  and the consequence is reversible. Write the property; let it pick the number.
- **Never answer a question the lane did not ask** — it turns into scope, and scope is where review
  stops.
- **Never let "the brief says" decide a design question.** The brief is a hypothesis
  (`HEAD.md`); the code is the evidence.
- **Never close a fork by silence.** If the lane asked, the answer includes which fork it owns, even
  when the answer is "you decide".

## The test that this worked

A lane that answers the question with a **better option than either of mine**, and defends it with a
measurement, is the system working. Two tonight:

- the freshness lane measured governed-path churn (1–2.5 days) and *pushed back* on a date-based exit
  contract — the manager's ruling was then shaped by its number, not the other way round;
- the evidence-gate lane measured **8/19** where the brief predicted 5, and corrected the number rather
  than the measurement.

A lane that simply does what the brief said is not an error, but it is a lost opportunity, and the
brief is at fault for it.

## Where this rule is enforced

`docs/harness/HEAD.md` (the lane's side: correct the premise, own the design inside the constraint) and this
file (the manager's side). The worklog self-review asks both questions afterwards: *did the brief leave
a design decision open where it should have?* and *did the manager answer with a mechanism?*

- **Name the artefact's visibility, not only the house rule.** A brief ordered a worktree for a deliverable that
  lives in a gitignored, `.worktreeinclude`-copied directory — the work would have been invisible to every lane. One
  `git check-ignore <path>` before the brief, and say *where the artefact must end up visible*.
- **Quote `wc -c`/`git rev-parse` rather than a remembered size.** A brief said 12.9 KB about a **39 175 B** file: three
  times stale, in the brief whose subject was staleness, and it cost a full parse to discover.
## Two checks before a brief ships (both paid for tonight)
- **`git log -S "<the exact output string>"` before writing an item as new work.** Half of one brief was
  already shipped (`0ab9151d`); the lane spent 10 minutes re-deriving it and 2 of 4 items evaporated.

- **`git check-ignore <path>` on every path a brief names.** The report brief specified an output path under
  `harness-local/`, which `.gitignore:12` excludes — its own proof was unachievable as written.
- **A fact table is a copy of the command's raw output line**, not a paraphrase. Three briefs in a row carried
  numbers the tree contradicted (1 729→1 755 files, 167/114→176/124 examples, 27/45→30/32 gates) because the
  numbers were remembered rather than pasted.

# The art-director answer — five shapes, and when to use each

A lane's question is rarely asking for a fact; it is asking *you to take the risk of the fork*. As the manager you own the
frame and the taste, and you are **not** expected to have the nitty-gritty context the lane has. So answer in one of five
shapes — never by inventing a detail you cannot check.

**1. Decide** — when the fork is cheap to reverse and the lane is right to be blocked.
> "Keep it local to the paper; muting a writer must not touch other desks. Reverse it with one row if that is wrong."
State the choice, the invariant it protects, and the cost of reversing.

**2. Constrain** — when you do not know the answer but you know the shape of an acceptable one.
> "Either it fits in one 40-line module with no new dependency, or it is not worth it. Show me the diff size before the design."
Give the boundary (budget, size, dependency count, invariant, taste rule) and let the lane find the interior.

**3. Give the decision procedure** — when you lack the context and the lane has it. This is the most valuable shape.
> "Measure the two candidates on the same paper, print `cpu_s` and wall time for each, and take the one that wins on the
> surface the change touches. If they are within 10 %, take the reversible one. I would expect the record reader to win —
> tell me if it does not."
Name the candidates you believe, the measurement that settles it, the tie-break, and your prediction **so the lane can
falsify it.**

**4. Defer with a falsifier** — when the question is real but early.
> "Not now. Park it with the exact evidence that would reopen it: two lanes asking the same question, or a p95 above 60 s."
A deferral is a contract: the evidence, the owner of watching it, and the date it gets re-read.

**5. Refuse with the path** — when the answer needs a fact neither of you has.
> "I cannot answer that without knowing whether the suite run's selector covers that file — `cat <runs>/<id>/meta.json`.
> Ten minutes; then answer it yourself and tell me what you chose."
A refusal that names how to get the fact is an answer; a guess is not.

**Rules that hold across all five.**
- **Put the answer in the brief, not only in chat.** A lane's context can die (it did, eight times tonight); a decision
  that lived in a message died with it.
- **Never answer a nitty-gritty detail you cannot check** — say `UNVERIFIED` and name the command that would settle it.
- **Always name the reversibility cost.** "One row", "a revert commit", "a rewrite" are different answers.
- **When the lane's evidence beats your intention, change the intention** and say so in the ruling; that is the `AGENTS.md`
  provisional path, and it is what made ADR-0194 possible.

## The lane's side of the same contract: ask front-heavy, then act

Asking is **not** a cost — an avoidable stall is. So the shape of a good lane:

- **Before the first commit**: ask everything that changes *what* you build. One question per fork, with your recommendation, the
  evidence you already hold, and what you will do if nobody answers. **No upper bound on this.**
- **After the first commit**: prefer the record (`recon/`, `EXEMPLARS.md`, ADRs, `STANDARD-CHANGELOG`) and the reversible option;
  escalate only when the fork is irreversible or the intent is genuinely ambiguous.
- **When the owner is inactive**: apply the **exemplar test** (the six moves), take the most reversible in-scope option, say you
  took it, and write `DEFERRED (<question>, <falsifier>, <expiry>)` so a human can audit the choice later. Never idle.
- **Never guess at intent to look independent** — a late intent change is a briefing defect, and the lane pays for it twice.
