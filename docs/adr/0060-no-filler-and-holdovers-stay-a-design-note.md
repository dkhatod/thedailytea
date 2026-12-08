# ADR-0060: No filler, and holdovers stay a design note

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** accepted
- **Date:** 2026-11-08
- **Accepted:** 2026-11-08
- **Deciders:** Dhruv Khatod
- **Related:** ADR-0041 (amended here), ADR-0044, ADR-0047, ADR-0059

## Context

ADR-0041 designed a fill pass for the bottom of a page: holdovers from earlier
editions, whole short units, then pull-quotes, in that order. None of it was
built. That was invisible for a month, because an unbuilt capability draws
nothing on the page — until the settings-surface audit (TASK-DK0175) found
`composer-extensibility.md` §9 promising readers two paper-level toggles,
"Fill spare space with unread stories" and "Close short pages with briefs and
quotes", that had no code behind them and no task in flight.

Two questions followed. Does the paper need the capability? And if not, does the
design document keep carrying it?

The case that motivated filler was a short module on a slow day: a rail with one
entry leaves a hole. ADR-0059 now answers that case where the reader can reach
it — per block, behind a control the surface already had, with no new stage and
no new placement path. The other case, "the page's bottom is ragged", is a
warning (`page_fill`) that the page contract judges, not a defect the composer
must paper over.

## Decision

1. **Filler and pull-quotes are dropped.** `composer-design.md` §10, the Filler
   row of its pool table, its `holdover_promoted` / `filler_from_archive` reason
   rows, and tasks DK0100/DK0101 (`composer-extensibility.md` §5, §6, §10) are
   withdrawn. A short page stays short, `page_fill` stays advisory, and the paper
   is honest about having less news that day.

2. **Holdovers remain a design note, not a plan.** The idea stays written down —
   a story an earlier edition cut, promoted into a gap instead of lost — because
   it is the better answer *when* a paper has pages to close and nothing to close
   them with. Reviving it needs a new ADR, a task, and the seam work in decision
   §3, not a resurrection of these docs.

3. **What a holdover would still cost**, recorded so the next person does not
   rediscover it: the write path accepts only a placement that came from a
   selected `(section, block)` pair, so a promoted item needs its own entry path;
   admission needs an age rule applied *before* the window filter, because
   `select()` cuts an aged holdover as `cut_window`; and it needs a reason code
   plus a contract test. That is a stage, not a setting.

4. **The database keeps its role values.** `edition_items.role` still allows
   `filler` and `pull_quote`. No code writes them, and dropping them is a
   migration against a `spec`-tier schema for no user-visible gain. An enum value
   nobody writes is cheaper than a migration nobody needs.

5. **The surface offers neither**, and must not offer a control for a capability
   that does not exist. `composer-extensibility.md` §9 lists what the surface
   offers today; §5 and §6 are marked as not planned so the next reader of this
   document cannot mistake them for work in flight.

## Consequences

### Positive

- Two promises disappear from the surface and the roadmap, so the docs stop
  describing a paper nobody can build.
- The slow-day case has a built answer with a reader-facing control (ADR-0059)
  instead of a designed pass with a paragraph of restraint rules to contain its
  worst failure mode ("filler feels forced").
- No new composition stage, no new reason codes, no write-path seam change. The
  composer stays a function of its inputs, and its determinism proof is unchanged.

### Negative

- A paper with a quiet section prints a short page. Filler would have closed it
  cosmetically; the reader sees the hole instead. This is the trade: an honest
  short page over a manufactured long one.
- A story cut for space in an earlier edition is still lost to the paper when it
  ages out of the window. The archive fill reaches back only for items that never
  printed; a *cut* story that aged out remains unprintable. That is a real gap,
  and it is now a documented non-goal rather than a planned feature.

### Neutral

- `docs/composition.md` needs no change: it never documented filler as built.
- `docs/page-contract.md`'s type rule for a pull-quote stays, because the role
  stays in the schema. If the roles are ever removed, that rule goes with them.
- No `COMPOSER_VERSION` change: nothing about the printed contract moves.

## Alternatives considered

- **Build filler as designed.** Rejected: a new stage, three reason codes, a
  write-path entry path, and text-adjacent risk (the design's own restraint rules
  exist because filler reads as manufactured), to close a gap the archive fill
  now fills from real, unread stories.
- **Build holdovers only.** Rejected for now, not forever: it is the better
  feature of the two, and it is also the one that needs the write-path seam. Worth
  its own ADR when a paper has the pages to close.
- **Leave the docs alone** (the status quo): rejected. §9 promised controls that
  did nothing; that is the defect this ADR exists to end.
- **Remove the `filler`/`pull_quote` role values** too: rejected in decision §4.

## References

- ADR-0041 (spare space: holdovers and filler — amended by this ADR)
- ADR-0059 (a block's spare slots come from the archive)
- `docs/composer-extensibility.md` §5, §6, §9, §10, §12
- `docs/composer-design.md` §6 (pools), §10 (filler), §15 (reason codes), §17–§19
- `docs/decisions.md` #23
