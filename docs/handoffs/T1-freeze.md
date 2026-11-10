# T1 · Freeze four input snapshots

**Before you start:** read `AGENTS.md`, `docs/baseline-provenance.md`,
`scripts/composition_workbench/README.md`, and `docs/workbench-reuse.md` (the freeze
section). `T0-baseline.md` may be running in parallel; do not depend on it.


> **Inline this in the brief.** A subagent may not load the repo's skills.
> The protocol is [in this folder's README](README.md#the-ambition-protocol-inline-it-in-every-brief):
> the four ambitious questions (Altitude, Depth, Range, the outside judge), three lines of
> abstract thinking (abstraction, invariant, what would falsify it), a six-bullet plan, and
> the blank-page method for anything visual. Browser: headless first; headful only when the
> task needs it, with the reason in the report.

## Required opening of your Plan (do this before any code)

Two skills are not optional here.

**`.agents/skills/be-ambitious/SKILL.md`** — read it, then answer its questions in writing
at the top of your Plan, for *this* task:

- **Altitude — the outcome beyond the task.** Not "capture pages" but "a reference a future
  agent can trust and measure against". Write the sentence you would want them to read.
- **Depth — what the best person in this field would do that nobody asked for.** Name one
  such thing; if it is cheap, do it; if it is not, say why you left it.
- **Range — which other field's method applies.** For evidence work: forensics (chain of
  custody), or archival science (provenance, immutable records). Name the method you borrow,
  not the vocabulary.
- **The outside judge.** What will decide whether you succeeded — a test, a measurement, a
  capture, a run — and why you cannot grade it yourself.

**Abstract thinking** — write three lines before the code:

1. the abstraction you are working at (what this task is really about);
2. the invariant that abstraction implies (what must stay true);
3. one observation that would falsify your abstraction.

Then map each deliverable to the abstraction in one clause. If a deliverable does not fit,
either the abstraction is too small or the deliverable does not belong in this task.

**For any visual work, also read `.agents/skills/blank-page/SKILL.md`**: references and
numbered beats with a turn, never adjectives.


## Why this task exists

Comparisons drift when the database moves. The workbench already lost a claim this way: a
file called `real-latest.json` was overwritten, and an image-accounting result could never be
replayed. Four frozen days end that class of failure.

## The four snapshots

| snapshot | why it is in the set | what it stresses |
|---|---|---|
| **long read** | the paper's best case | measure, continuation, jump heads |
| **directory** | the meetup item, 1,580 blocks | reference handling, holds, accounting |
| **image-heavy day** | three or more usable pictures | crops, plates, picture accounting |
| **sparse day** | two or three short items | honest short pages, no filler |

## What you produce

- one directory per snapshot under `harness-local/freeze/<name>/` with the material and a
  `manifest.yaml`;
- the manifest records: source versions, section settings, stance, format, clock, seen
  state, paywall verdicts, git revision, dirty state, and a **`partial:`** line naming
  anything the snapshot cannot reproduce;
- `docs/studies/frozen-inputs.md` — the inventory: what each snapshot holds, its hash, and
  one sentence on what it can and cannot prove.

## Acceptance (the outside judge)

- A clean process loads each snapshot and reproduces the same item ids, versions and block
  counts, byte-for-byte on the hashes.
- A snapshot exported from `edition_items` is labelled **partial**: it carries selected
  material, not the candidate pool, and the manifest says it cannot support a full-replay
  claim.
- No new freeze mechanism is written without one sentence explaining why `freeze.py` does
  not answer the question.

## Out of scope

Composing. Changing selection. Deciding what the paper should look like.

## Questions you should ask (and only these)

- If a snapshot cannot be built from the database without also freezing state you cannot
  read (recommend: freeze what exists, mark `partial: yes`, name the missing input).
- If two snapshots would be the same material (recommend: pick the more extreme one and say
  so).
- If an existing frozen corpus already satisfies one snapshot (recommend: reuse it and cite
  its manifest rather than duplicating).

## How to know you are done

Four snapshots load in a fresh process; each manifest is honest about what it is missing;
`docs/studies/frozen-inputs.md` lets an agent choose a snapshot without reading the code.
