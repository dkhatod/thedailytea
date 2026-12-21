> **Standard:** the block in `docs/harness/HEAD.md` — read it first. It carries `be-ambitious` (applied to *this brief* too),
> red-first (`test-driven-development`), the five-command kit, and the report shape. **A brief that restates
> `HEAD.md` has two owners and will disagree with it within a month** — point, do not copy.

# <the decision this lane exists to change, in one line>

**Why now.** The measurement or the failure that makes this worth a lane: the number, the command that produced it, and
the sha/date it was true. If you cannot state it, the lane is not ready. *(Never a remembered number.)*

**The constraint that must hold.** A property, not a mechanism — the lane owns the mechanism inside it.

## The job
What to build, in the order that matters. Name the seam, the owner of each fact, and the second caller. If there are
choices, say which are the lane's to make — and leave the rest open on purpose.

## What is out of scope, and why
Named exclusions with their own one-line brief. A scope-out is a decision; silence is scope creep.

## Proof
The commands the lane runs, in priority order, with expected output — **red first, then green**, the nearest
unaffected neighbour, and the falsifier that would have caught a mistaken premise. A proof item that cannot pass on
this tree is the pack's most valuable line: say so.

## The six properties, one line each
performance (wall, with the command) · efficiency (peak RSS / rows / tokens) · extensibility (the data a second caller
changes, and the second caller you can name today) · flexibility (what is data, what is procedure) ·
maintainability (headroom before and after, or why it is not measured) · future-proofing (what would
force a rewrite of stored records).

## Budget, worktree, claim
Wall budget in **composes** for art lanes and minutes for the rest. The worktree command (`git coworktree add`), the
claim (≤5 code paths; docs and the lane's own test are free), and the release form (`--lane <name>`).
**Name the artefact's visibility**: if the deliverable lives in a gitignored path, the lane edits in place under a
claim — a worktree copy would be invisible to every other lane.

## Landing pack
`PATCH` (format-patch `<parent>..<tip>`, and state the **tree**) · `COMMITS` in order · `NUMBERS` with their commands,
marked **live** or **pinned** · `PROOF` · `TRAPS` (mandatory) · `LEFTOVER` (point at the handoff, do not restate).
