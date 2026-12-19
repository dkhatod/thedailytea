# Exemplars — one night, one arc, and the moves that made it

Not a success story: a **trace** of four moves in order, each one caused by the previous, with the numbers that
decided it. Read one of these before designing an instrument; the ordering is the lesson, not the outcome.

## The arc

**1. The question was about a decision, not an artefact.** *Which engine uses the page better?* The lazy answer is a
throwaway script that composes two ways and prints a table. It would have answered once and been deleted. Instead the
owner's instruction was explicit — *build it as a portion of the app, because if we change how we compose and want to
compare again, we need that* — so the A/B shipped as `engine_ab*` with `--render-only` (re-render the ruling with no
composition), `changes.json` **v2**, and a named second caller (`--restyle <any parameter>`). **The test of a seam is the
second user, and one was named before the first was finished.**

**2. Then we measured the cost of *asking*, not the cost of the app.** The A/B needed eight compose/shoot runs:
**2 206 s inside a 90-minute build**, every re-run caused by a defect the previous run exposed. A single compose
timings record then broke it down: `edit` 11.5 s · **a4 392.9 s** · **phone 243.7 s** · critic 0.6 s —
**651.8 s to have a plan at all**, of which **37 % was a frame the lane never asked for**. Nobody had ever asked what
"just look at the page" costs; the answer was two thirds of a working day for four looks.

**3. The fix was an instrument, not an optimisation.** `make judge --plan` (0.58 s) and `make cover DAY= FRAME=`
(1.34 s) read records the composer already writes and print what a reader had been reconstructing by hand: `step 64 px
· rung 2 of 5 · band 1 (53 px)`. Three numbers, **three different owners** — the plan's finding row, the air policy's
row, and a style ladder four files away — which is precisely why a reader needed a tool rather than a doc.

**4. The instrument refuses rather than guesses.** A style change moves the compose key, so `make cover` prints
`STALE (key …)` or `no stored plan` instead of answering about a paper that is no longer the tree's. Its limits are
written in six lines: a paper this tree has not composed, a fit re-negotiation, a different front, a re-run critic, a
pixel question, a page that is not printed. **One sentence: it costs a read, so it can only tell you about a paper that
already exists.**

## The moves, generalised

1. **Aim at the decision.** "Compare two engines" is a decision; "a comparison script" is an artefact that dies.
2. **Build for the second user, and name them.** Engine A/B → `--restyle`; readers → the next art lane; the
   claim-time kit → every lane's first command. A seam with no named second caller is a script wearing a seam's name.
3. **Measure the cost of asking before you optimise the thing.** The 651.8 s was not the app's cost; it was the
   *question's* cost, and it had never been measured because nobody counted the waiting.
4. **Read the owner's records; do not re-derive geometry.** `fit.share_gaps`, `Plan.findings`, `slack_px` — three
   metrics were duplicated tonight because a lane measured something the engine already stored.
5. **Refuse over answer.** `STALE`, `UNKNOWN`, `NOT MEASURED (<reason>)`. Every wrong-but-plausible number tonight
   came from a tool that answered a question it could not actually see.
6. **The numbers live in the commit and the page.** The evidence folder is gitignored; a ruling whose numbers exist
   only there cannot be reviewed.

## What would have looked identical from outside, and was not

| the lazy version | what it would have cost |
|---|---|
a one-off comparison script | no answer to the *next* comparison; the owner's ruling un-re-runnable |
accepting "a compose takes 90–180 s" | **four looks = 43 minutes**, paid by every art lane thereafter |
a doc explaining where the rung lives | four file hops per question, and the phone's no-ladder rule guessed wrong |
answering `cover` from a stale plan | a ruling on a page the tree no longer prints — the failure class ADR-0193 exists for |

## The two themes behind the arc: scaffolding, and visibility

**Scaffolding: each artefact is the next one's floor.** Nothing in the arc was built for its own sake —
`engine_ab` produced `changes.json`, the ruling row read it; the ruling exposed the 651.8 s, the timings record
broke it down; the breakdown justified two readers, and the readers read the *same* records the composer already
wrote. **A scaffold is recognised by what it makes cheap next**, not by what it does first: `--render-only` exists so
the ruling can be re-rendered with no composition; `--restyle` exists so the next experiment is configuration; the
readers exist so the next question costs a read. When you design something here, write the line *"this makes X cheap"*
and name the X.

**Visibility: an artefact the next lane cannot see does not exist.** Every expensive failure tonight was a visibility
failure, not a knowledge failure:

| artefact | how it was invisible | the fix that made it visible |
|---|---|---|
the recon (proved facts) | **39 KB**, past the read cut — a stub that looks like EOF, six lanes paid to page it | a **2.4 KB pointer** + eight topics ≤ 8 KB, routed by question |
evidence in a worktree | `harness-local/` is gitignored and `.worktreeinclude` **copies** it — a lane's own work was invisible while the real file stayed stale | edit the shared checkout under a claim; a brief names the **artefact's visibility** |
the plan behind a shot | no digest on either side; a warm picture cache drew a *different* front | `plan_sha256` + `png_sha256` + `front <name>` on both sides (ADR-0193) |
which compose a page came from | no compose key in the record | `input_key`, `bundle_sha256`, `cache_hit` in `changes.json` |
who is editing a file | the ledger, not the lane's screen | claim + TTL + "modified in an unclaimed worktree" |
the four answers a lane needs | `make find` (retired 18 Dec)/`who`, remembered or not at all | the **claim kit** prints them at the moment of need |
a commit's proofs | five jobs, five finish messages | one table (`make verify-commit`) |

**The visibility test, asked before shipping anything** — four questions, each cheap to answer, each one a lane paid
for tonight:

1. **From the worktree the next lane will be standing in, can it see this?** (gitignored paths and copied includes
   fail here.)
2. **In one read?** (past ~8 KB the answer is a stub that looks like an end of file.)
3. **With its provenance?** (which sha, which compose key, which digest, which base.)
4. **Routed from the thing it is about?** (a path routes to a topic; a question routes to a file — not "read the big
   index".)

A tool that fails any of the four is not wrong; it is **invisible**, and invisible work is re-derived by the next
lane at full price.
