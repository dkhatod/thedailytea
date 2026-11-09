# ADR-0068: Source chrome is not editorial voice

- **Status:** proposed (needs owner approval; found in the direction study of 2026-11-09)
- **Date:** 2026-11-09
- **Deciders:** Dhruv Khatod
- **Related:** `docs/page-contract.md` §3, `docs/editorial-direction.md` "Let the material
  guide the emphasis", `scripts/composition_workbench/directions.py` (`_is_chrome`)

## Context

The ten-story corpus contains a heading block whose text is "Like & Subscribe": the
newsletter's own call to action, carried into the body by the source. The direction study
printed it as a display headline, roughly 60 px, on an opening page.

The composer did nothing wrong by its own rules. The block is a heading, headings are
eligible for display treatment, and nothing in the contract says which headings are the
writer's and which are the platform's. The result is a page that looks broken and a reader
who cannot tell a story's structure from a mailing-list prompt.

The same class of text appears across aggregators: "Share this post", "Leave a comment",
"Support us", "Sign up", "Read more", "Follow us". They are structured blocks, they are
short, and they are exactly the shape a headline chooser likes.

## Decision

**Source chrome is not editorial voice.** The composer will not promote it:

- A block whose text is a recognised call to action, or whose heading level belongs to a
  platform template rather than the story, is marked `chrome` when the item is read.
- A `chrome` block may print in the flow at body size, or be dropped with a recorded
  omission. It is never a display headline, never a plate caption, never a pull quote.
- The marking is a **structured reason**, not a blacklist in the renderer: the edition
  records `chrome-skipped` with the block index, so a page can explain why its headline is
  the one it is.
- The vocabulary lives with the other terms (`experimental/terms.py`) and is extended by
  rule, not by ad-hoc string checks in the UI.

This is a content-hygiene rule, not a design rule: it changes no layout, and it should be
the same under every look.

## Consequences

### Positive

- A newsletter's furniture cannot become the biggest type on the page.
- The omission is visible and countable, so "where did that heading go?" has an answer.
- The same rule protects briefs, pointers and captions, not only headlines.

### Negative

- A genuine section heading that happens to read "Subscribe" would be demoted. The rule
  is therefore narrow: whole-text match, short, and never applied to a heading followed by
  body text in the same story (which means it is structural prose, not furniture).
- The list will need maintenance as platforms change their wording.

### Neutral

- Existing editions are unaffected: the rule applies at compose time.
- No reader change is implied; a chrome block that prints at body size is ordinary text.

## Alternatives considered

- **Let the owner curate each source.** Rejected: it does not scale, and the failure is
  generic rather than personal.
- **Length threshold alone (a heading under N characters is a heading).** Rejected: it
  catches "Like & Subscribe" and also every good short headline ("The long goodbye").
- **Strip chrome in the reader.** Rejected: the reader would hide content the composer
  charged, and the page would come out short with nothing to blame.

## References

- `scripts/composition_workbench/directions.py` (`CHROME`, `_is_chrome`)
- `scripts/composition_workbench/experimental/terms.py` (where the code is declared)
- `docs/page-contract.md` §3 "What an item is"
