# 0046 — A source's tags replace the item-kind filter

> **Expired on 23 November 2026** by the ADR sweep, after the owner retired the previous
> composition direction on 13 November 2026 (`docs/curated-edition-design.md` §13).
> It removed `feed.types` from the retired section settings; ADR-0093 now governs kinds
> in the curated engine. Its stated status below is historical.

- **Status:** expired (was proposed)
- **Date:** 2026-11-02
- **Task:** TASK-DK0120
- **Touches:** `backend/app/services/compose.py` (`Feed`),
  `backend/app/services/layouts.py` (`FEED_KEYS`),
  `backend/app/core/papers.py` (presets), `frontend/src/lib/settings/`
- **Supersedes:** nothing. Narrows ADR-0029 (a section selects by source).

## Context

A section selected its items two ways: by source (`feed.aliases`,
`feed.tags`) and by item kind (`feed.types`: article, video, audio). The
settings surface showed the second as a **What prints** row of checkboxes.

The owner asked for the row to go: *"length can be a text box, we can have
default tags on source (like #substack, and also #article based on the source).
This avoids the whole what prints options."* And, when shown the cost: *"Remove
kind filtering, tags only."*

The kind filter also carried a real job. The front-page preset shipped
`feed.types: ["article"]` because a video in the lead module once rendered
badly (capture b75c22a0, finding 3). Removing the row without removing the
filter would keep an invisible control: the settings form rebuilds a section
from its fields, so the next save would drop the key anyway.

## Decision

1. `feed.types` is **gone from the model**. A stored key is tolerated and
   ignored: a paper written before this change prints the same items as before,
   and the frontend drops the key on the next save (the layout validator refuses
   unknown keys, so it may not be carried forward).
2. The presets stop writing it, so a new paper has no kind filter at all.
3. A source's **tags** are the only selection vocabulary beyond aliases:
   `substack`, `feed`, a plugin id (seeded on add), plus the reader's own
   channels. A section routes by tag.
4. A video may therefore reach the front page's lead module if its source is
   chosen there. If that reads badly, the fix is in the renderer, not in a
   hidden filter.

## Consequences

- Simpler mental model: one control (`Tags`) says what a section prints.
- The settings surface loses one row and one sentence per section.
- `KINDS` stays as a display vocabulary for items, but no selection reads it.
- An old paper keeps its stored `types` value until its next save; nothing
  reads it, and its next save removes it.
- Tests that proved the kind filter now prove the opposite: a stored key is
  ignored and every kind of item prints.
