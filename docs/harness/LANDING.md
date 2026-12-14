# LANDING.md — what a creator hands its lander, and why a lander is someone else

**Decision (14 Dec):** the agent that built a thing does **not** land it. It produces a **landing pack**;
a fresh lander lands from the pack. Reasons, both measured tonight:

- **Independence is the product.** The engine-A/B lander found that the "83 px hole / 46 % air" reproduced in
  **none of 1 148 stored plans** — the creating lane had reported it, and only a re-measurer could refute it.
  The pr-stack lander found the draft's replay bug because its proof, not the report, was the input.
- **A creator's context is real, but it is not portable.** It knows the traps; a conversation about them costs
  the same as an artefact that carries them. So the context is *written down*, not inherited.

**When the creator lands instead:** when the landing needs a design judgement only it can make (an ambiguous
falsifier direction, a number it alone measured), it lands that *one* commit — and says why in the message.

## The pack, exactly

```
PATCH     /tmp/<lane>.patch — format-patch <parent>..<tip>, and name the PARENT sha.
          `git diff --stat <parent> HEAD -- <paths>` is the first command the lander runs: it
          shows which paths have moved since, so the set is applied knowingly, not hopefully.
COMMITS   <sha> <subject> per commit, IN ORDER — and whether the order matters (land first,
          re-render second; never the reverse). A lander that has to discover the commit count
          discovers it in the tree that owns the artefact, which is where the cost is.
NUMBERS   the figures the message must carry, each with its command and sha, and marked
          **live** (expected to move under the lander's tree) or **pinned** (a captured
          artefact with a date). Every number in the pack is a CLAIM TO RE-DERIVE.
PROOF     the commands a lander runs, in priority order, with expected output. A proof item
          that cannot pass on the landed tree is not a bad proof — it is the pack's most
          valuable line, and the lander should say so rather than delete it.
TRAPS     MANDATORY. What cost more than one command; what looks like a red and is not; what
          the re-cutter must re-run; and — the one that saved a gate here — *run the change's
          own drift guard in the tree that LACKS its live source*.
LEFTOVER  what you did NOT do, and the one-line brief that would do it. POINT AT IT in the
          lane's handoff; do not restate it (a restatement is a second owner that will
          disagree within the month).
```

A pack missing `NUMBERS` or `TRAPS` is not a pack; the lander should ask for it rather than guess.

## What the lander owes back

- Re-measure **the pack's numbers** on the landed tree or in a detached worktree at the commit; a number it did
  not re-run cannot enter the message.
- Print `git diff --cached --name-only` before committing, and commit by pathspec.
- Report **what the creator got wrong**, in one line each — a landing that finds nothing has either a perfect
  creator or a lazy lander, and the second is commoner.
