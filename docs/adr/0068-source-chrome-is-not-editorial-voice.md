# ADR-0068: Suspected source boilerplate is not promoted, but it is not dropped

> **Expired on 23 November 2026** by the ADR sweep, after the owner retired the previous
> composition direction on 13 November 2026 (`docs/curated-edition-design.md` §13).
> Its `suspected-chrome` ranker reason belonged to the retired composer; curated facts drop
> page furniture before layout. Its stated status below is historical.

- **Status:** expired (was proposed; needed owner approval)
- **Date:** 2026-11-09
- **Deciders:** Dhruv Khatod
- **Related:** `docs/page-contract.md` §3, `docs/editorial-direction.md` "Let the material
  guide the emphasis", `scripts/composition_workbench/directions.py` (`CHROME`, `_is_chrome`)

## Context

Aggregated items sometimes carry the source platform's own furniture as ordinary
blocks: a subscribe prompt, a share line, a "read more" invitation. These blocks are
short, they are frequently marked as headings, and a headline chooser therefore treats
them as good candidates. When one is promoted, it becomes the largest type on the page
and reads as the story's subject.

The composer is not wrong by its own rules: the block is a heading, headings are
eligible for display treatment, and nothing in the contract distinguishes the writer's
structure from the platform's. The failure is that a page can spend its hierarchy on
text that is not editorial voice.

Naming the exact source text here is not possible: the material that surfaced it is
owner-authorized and stays local (`AGENTS.md`, private-corpus agreement). The behaviour
below is therefore stated as a rule about *shape*, not about a list of observed strings.

## Decision — narrow behaviour, no omission

**Do not promote suspected source boilerplate.** When an item is read, a block that is
short, self-contained, and reads as a platform prompt rather than story structure is
marked `suspected-chrome`:

- It is never a display headline, never a plate caption, never a pull quote, and never a
  brief's headline.
- It **still prints in the flow at body size**, at its own position, unless another
  decision removes it. Page coverage, exactly-once, and reading order are unchanged.
- The marking is a structured reason (`{kind: item, code: suspected-chrome, params:
  {block, why}}`), so a page can explain both why its headline is the one it is and why
  that block printed small.

**Dropping such a block is a separate decision, not this one.** Removal changes what the
reader receives from the source, so it needs its own ADR with its own evidence and its
own rule about disclosure. This ADR deliberately stops short of it.

## How suspicion is decided

Three conditions, all required, so a real short headline is not caught:

1. the block is a heading or a single-line paragraph;
2. its whole text matches a prompt pattern (an imperative about subscribing, sharing,
   following, rating or paying), not merely contains a word;
3. the item's own body around it continues after the block — that is, the block sits
   inside prose rather than heading a section.

A block that fails any condition prints as ordinary text without a marking.

## Consequences

### Positive

- A page cannot spend its largest type on a platform prompt.
- The reader still receives everything the source printed; nothing is silently lost.
- The rule is narrow and reviewable, and the omission question stays open instead of
  being smuggled in.

### Negative

- A genuine short heading that reads like a prompt is demoted to body size. The narrow
  pattern and the "inside prose" condition make that unlikely, not impossible.
- The vocabulary is heuristic. It will need review as platforms change wording, and it
  is marked as a suspicion, not a fact.

### Neutral

- Existing editions are unaffected: the rule applies at compose time.
- No reader change is implied. A block that prints at body size is ordinary text.

## Alternatives considered

- **Drop suspected boilerplate and record an omission.** Rejected here: it removes source
  content, needs a disclosure decision, and is a larger promise than the failure
  requires.
- **Let each owner curate it.** Rejected: the failure is generic and repeating it per
  reader does not scale.
- **A length threshold alone.** Rejected: it catches every good short headline.

## References

- `scripts/composition_workbench/directions.py` (`CHROME`, `_is_chrome` — the prototype's
  pattern list; the production home for the vocabulary is `experimental/terms.py`)
- `docs/editorial-direction.md` "Testing a treatment"
