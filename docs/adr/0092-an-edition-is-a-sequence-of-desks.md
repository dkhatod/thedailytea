# ADR-0092: an edition is a sequence of desks, each printed in a format

- **Status:** accepted (owner, 16 November 2026), with the desk eyebrow dropped (print a fact once); amended the same day: a source's desk is per paper (see the end)
- **Date:** 2026-11-16
- **Deciders:** the owner (direction of 16 November 2026, plan §8.0 "Desks"); draft by DK0387 for `TASK-DK0382`
- **Related:** ADR-0088 (the curated engine), ADR-0089 (page plans), `docs/curated-edition-design.md` §14,
  `docs/mockups/curated-edition/desks.html`, `docs/extension-seams.md` (the reserved decision model)

## Context

The curated engine has one shape: a lead, features, notices, a rundown. The editorial plan
(`backend/app/curated/contracts/editorial.py`) lists features in one reading order, and the style's
sections (`flow/edition_sections.py`) choose a section for a feature from its kind, mode and length. A paper cannot
say "the news in short" and "what is on this week" in two different ways, and it cannot hold items that are
not articles: the facts' `ItemKind` has no `event`, and the AllEvents plugin (`event@1`) is not read at all.

The owner wants sections as in a real paper (News, Local events, Watching, Long reads): memorable and
repeatable, organised by data, a stable order, room that adapts to the day, a lead that may come from any
desk, and one line on the contents page for a desk with nothing new.

## Decision

1. **Three axes, kept apart.** A **kind** is what an item is (the plugin's). A **desk** is how the paper is
   organised (the reader's data). A **format** is how a desk prints (the style's template).
2. **An edition is a sequence of desks.** `EditorialPlan` gains `desks: list[DeskPlan]` (id, name, format,
   ordered item ids, feature ids, room, reasons). `lead`, `features`, `order`, `pairings` and the rundown stay
   as they are; a `DeskPlan` points at them. The partition validator counts each item once across features,
   pairings, desk lines and rundown rows. `schema_version` rises (ADR-0088 rule 9).
3. **A desk is data**: name, rule, format, room (`less`, `usual`, `more`), position, hidden. The rule is a
   closed set of predicates (source group, kind). An item belongs to the first desk, in order, whose rule
   matches; no match means the last desk, "More". Placement carries a structured reason
   `{kind: "desk", code, params}`.
4. **Formats are section templates in the style**: `feature`, `briefing`, `agenda`, `watch_grid`,
   `digest`. Each states what material it needs, its parts in order, its sizes. A format a style lacks is
   refused by name, as a block is. `feature` is today's `Style.sections` unchanged. A second style may print
   a briefing its own way with no change to the selector or the composer.
5. **Default desks are derived from source groups and edited by the reader** (rename, reorder, hide, make,
   format, room). Derivation adds desks only for groups that have none and never overwrites an edit.
6. **The order is stable; the room adapts.** Desks print in the reader's order every day. Reading minutes
   are shared by the desks that cost them (feature, briefing) by `room × day factor`, the factor clamped to
   0.5 to 2 and no desk over 60% of the sitting unless it holds the lead. Agenda, watch grid and digest cost
   room on the page, not minutes (plan §8.0). Each desk's share and its reason print on the contents page.
7. **The lead may come from any desk** that has an item that may lead. It takes the cover and its desk's
   opener, once. An event never leads.
8. **An empty desk prints one line and no page** on the contents page, with a structured reason
   (`no_new_items`, `no_room`). A hidden desk prints nothing.

   > **Clarified (#129, 20 December 2026; [ADR-0101 amendment 01](0101-amendment-01-every-eligible-item-keeps-one-home.md)).** As `hidden` is now a reader opt-in row, an unopened opt-in desk claims nothing and is not a reader-hidden desk. A reader-hidden winning claim's eligible item goes strictly to More, never to the next open claim or featured surface; source assignment precedence is recorded in amendment 01. Briefing and row formats remain available as choices, not compulsory obligations; generic follow-on preview walls end. The empty-desk line and the rest of this decision stand.
9. **The rundown is the last desk**, in the digest format. Features and the rundown still cover every item
   exactly once (design §5.1).
10. **Plugin boundary is unchanged.** A plugin emits kinds and payloads, never a desk or a format. The facts
    builder reads an event's `starts_at`, `location` and `timezone`; the facts contract gains the kind
    `event` and a `place` (a separate change, listed below).

## Migration

Today's edition is **one desk in the feature format**, with the rule "any item", and the implicit "More". With
exactly one feature desk the pages print no desk head and no desk number, so the cover, contents, features and
rundown are today's pages. The test is parity: each existing fixture edition, wrapped in one desk, produces
the same page plan as now except `schema_version`. A plan with no `desks` is read as that one desk. Old
editions were dropped at the cut-over (plan §8.0); there is nothing to migrate in the store.

## What stays the same

The facts' authorship (§2.10); the selector's weights and reasons; the page kit's blocks, type and colour;
the pour and the fill ladder (read "of the same desk"); stored page plans (ADR-0089); the reader's four
choices; the structured-reason rule; the API's rule that the browser talks only to SvelteKit.

## What this does not decide

- **Source groups** are not stored today. A source needs a group, or a `source_groups` table with the
  reader's own names. This is a data-model change (gated) and an open question for the owner.
- **Distance** in the agenda needs a home place and an event position. Neither exists. Until both do, the
  distance column is absent and the radius rule is off.
- **Excerpts as briefs.** A briefing prints a source's own words, cut at a sentence, not rewritten. Plan §8.0
  says an excerpt is a rundown line or a notice; this adds a third place in a briefing desk only.
- **A grid primitive.** If the style language cannot draw three columns of cells, a new primitive needs its
  own written reason (plan §9).
- **The seam check.** `contracts/editorial.py` and the style schema are reserved shapes. This ADR must be
  accepted before the build touches them.

## Consequences

### Positive
- A paper that reads like a paper, by data. A new kind (events) fits as a format and a desk, not a new engine.
- The reader's order and room are one sentence each, and the product works if they are ignored.
- The existing engine is one case of the new one; the parity test proves the migration is a move.

### Negative
- A new contract version, a style schema addition and a data-model change (source groups).
- The editor runs the selector once for each desk and pools unspent minutes: more code and one more thing
  to explain. The factor needs 14 editions of history; a new desk starts at 1.
- The editor can no longer reorder pages for tempo. Tempo moves to the reader's desk order and the defaults.

### Neutral
- A watch grid or an agenda costs no sitting minutes, as the owner said of watching and listening.

## Alternatives considered

- **Topics as desks (a classifier).** Needs the decision model that is a reserved seam. A topic rule can be a
  later predicate.
- **A desk for each kind.** Cannot hold a News video or a Local article; the reader's groups are the better
  axis, and the kind is still in the rule.
- **Formats chosen by the engine for each item, with no desks.** What the engine does today. It gives no stable
  place to find a thing, which is what a paper is.
- **Fixed minutes for each desk.** A quiet desk holds empty room and a great day cannot use it.
- **Nest features inside each desk in the plan.** Breaks the validators and the composer's reading-order code;
  the flat plan with references is additive.
- **An agenda as a feature section.** An event is a row, not a story; the feature format would give it a
  notice and lose the day, time and place columns.

## Amendment, 16 November 2026: a source's desk is per paper *(owner)*

The owner decided that a source's desk belongs to the paper, not to the account. Sources belong to
the user and are shared by all of the user's papers (`docs/data-model.md`), so a tag on `sources`
would put a source on the same desk in every paper.

- **Where it lives:** a nullable `desk` column on `profile_sources` (the paper's link to a source,
  beside `alias`, `priority` and `muted`). It holds a desk id of that paper. One migration, additive.
- **Null means guessed:** with no stated desk, the editor guesses from the item kind (video and
  episode to Watching, event to Local, otherwise Reading) and records the guess as a structured
  reason. A suggested source sets the column when the reader follows it.
- **Tags stay** account-wide, for bundles and suggestions. A bundle may carry a desk suggestion;
  following the bundle writes the column for each of its sources in that paper.
- **Scoping:** the repository reads the column only through the paper, with `user_id`, as today.
- **Supersedes** "A source's desk is a source tag" in plan §8.0 ("Desks, decided").
