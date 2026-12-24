# Product architecture

**Owns:** reader-facing concepts, scope and the effects of actions. **Status:** product direction, not a feature inventory or a proposed table per noun. For motivation see [A paper of your own](product-direction-2026-12.md); for storage see the [data model](../data-model.md).

## Ownership

| Scope | What belongs here | What a change must not do |
|---|---|---|
| Reader account | Recognized creators and channels, personal connections, saved works, clippings and Notebook entries | Follow a channel in any paper or expose private labels to another reader |
| Newspaper (`profile` in the current API) | Subscriptions and coverage, filing, priorities, editorial choices, delivery schedule and Atlas | Change another paper, even when both follow the same source |
| Published edition | The dated publication, its material, treatment and record of editorial decisions | Change when the reader edits preferences or corrects attribution |

A reader can follow a critic’s video essays in *After Hours* and their writing in *Field Notes*. Connecting the critic’s podcast to their profile makes it recognizable, not subscribed. Filing the essays under *Watching* changes neither the other paper nor the credit on yesterday’s page. See [proposed ADR-0149](../adr/0149-recognize-a-source-without-sharing-editorial-choices.md).

## Identity and material

- **Creator** answers *who made this?* A **publication** answers *where did it appear?* A **channel** is a way to receive it. A publication may credit several creators. An unidentified feed still works.
- A **source** is an input the system can check. A **subscription** expresses what one paper wants from it. Show only coverage the source can actually supply. Never infer a common creator from similar names alone.
- A **work** is the piece a reader recognizes. An **item** is a source record, not proof of a globally unique work. A **version** preserves a particular state. An excerpt needs its exact origin; a link to a changing work is a different promise.
- A published credit, a suggested match and a reader’s personal association are different claims. Show the evidence for suggestions. Allow confirmation, dismissal and correction. A reader can connect two influences without asserting collaboration.

## Collection and discovery

Home is for receiving and opening papers. Enter **Paper Settings** for one paper. Start with a compact, editable list of sources. Do not require a second paper chooser or an organization tutorial.

| Intent | Effect |
|---|---|
| File or move | Change a source’s home in this paper. Show the destination. Support touch, keyboard and a non-drag action with undo. |
| Describe | A tag can relate a source to several interests without moving it. |
| Find | Narrow by remembered category, medium or origin in any order. Keep the path, filters, selection and position when returning from a work. |
| Gather | Let readers choose material by hand, by criteria or both. Explain why a match appears. A matching article does not move or subscribe its publisher. |
| Browse | Move between a creator and their work. A folder feed can show available contributions beyond the printed selection; it is not a complete historical archive. |

**Example:** A reader wants six handpicked architecture journals and relevant articles from other sources they already follow. A newspaper’s article on a Tokyo house can appear alongside the journals without making the newspaper a seventh journal. Changing from list to gallery must not alter membership.

### A profile is not a follow

Let the reader create a personal creator profile, add notes and connect outlets manually. Browse available work across those outlets newest first, including material outside newspaper coverage. Filter by medium, channel, date and supported credits. Distinguish work **by**, **featuring** and **about** a person. Connecting a group channel does not credit every member on every item. State gaps in accessible history. Never subscribe on discovery.

Following asks for future updates, not a permanent import. Offer the whole outlet or a supported columnist, series, playlist or material filter. A **shelf** is a filing home, a **subject** describes material, **coverage** determines eligibility and a **section** is an editorial destination. As a future Paper Settings capability beyond today’s single set of choices, let the reader route one source’s output to several sections by explicit criteria. Show uncertain classifications instead of promising precise routing. Moving a shelf alone changes no route.

Let readers connect a passage to a sketch, a photograph to a note, or two works to one another. Offer a small set of relationships and allow personal labels. “Reminds me of” is a reader’s connection, not a published credit or evidence of influence. Removing the connection removes neither endpoint. A suggestion can be dismissed without changing the source.

### Personal collections

Keep following, saving and writing useful on their own. A personal collection can bring them together by reference. In *Quiet Houses*, a reader can put an architect beside a saved essay, a passage and a note, then add a rule for new pieces about Tokyo homes. Show which entries the reader chose and which matched the rule. A match is not a permanent save. When both apply, show one entry and keep the reader’s choice if the rule changes. Removing a reference must not delete the original or change a subscription.

### Collection presentation

For a new list, gallery or feed layout, start with the same filtered result set. A presentation controls how to display it, not who qualifies. Keep stable source and work identities when switching layouts. Load rich material only when needed. Check an empty folder, a dozen sources without images and a large collection on a phone. Keep every action available without dragging.

The exact controls for tags, rules and alternative layouts are open. Make everyday work possible without configuring any of them. A phone-only reader has the same authority as a desktop reader.

A reader can browse outfits from connected creators as a chronological masonry board, keep the filtered view current, pin a favorite image and connect it to a sketch. Removing an automatic match need not discard a personal selection. A board’s crop, caption and placement belong to that use, not to the underlying photograph. A published poster spread has its own frozen treatment. Editing a private board must not change it.

## Paper Settings: decisions under pressure

A reader remembers a blue photograph of a house, not the name of the film critic who posted it. They find it under *Architecture*, open the critic, follow just the reviews and return to the same photograph. A week later an essay on set design turns up in *Watching*. Can they tell why, and fix the next issue without changing the last one?

| Tension | What the reader can count on | What a design still has to resolve |
|---|---|---|
| Add quickly or inspect first | Paste a link, inspect the detected publisher, creator, channel and coverage, then confirm for this paper. Show uncertainty. | When a link identifies a single work, how much of the creator’s output should the first offer include? |
| One source, several interests | Filing the critic under *Watching* does not prevent finding the house under *Architecture*. Moving a source is different from changing coverage. | Can the reader split one feed by topic reliably? What happens to unclassified work? |
| Routine or editorial surprise | Explain a special feature without silently creating a recurring section. | When does a repeated exception deserve a proposed rule? |
| Speed or control | A phone reader can change one follow without organizing the whole collection. A bulk change shows its paper and affected sources first. | How should mixed values and exceptions survive a bulk edit? |
| Personal paper or personal device | Delivery belongs to this paper. Changing the light on this device must not redesign an edition. | Which reading preferences travel across devices? |

A design study may try a desk tree, **Following**, **Delivery** and **Reading** views, a global add action or a ribbon for Essential. These are experiments, not required navigation. Label simulated capabilities. For each experiment, name the reader action that needs new data or an engine change before calling it available.

## Editorial choices

| Question | Decision |
|---|---|
| Which work qualifies? | The subscription’s scope. |
| Must it appear? | **Essential** is a [design promise, not yet implemented](#implementation-boundaries): include each qualifying new work. The promise is to **publish**, not to keep printing until read. An optional catch-up edition is separate. Ordinary follows can yield to stronger material. |
| How much prominence? | Priority can favor earlier placement or more space. It does not guarantee a lead. |
| Where does it print? | The editor places the work, not the folder. A news article about music may belong in *Listening*. |

**Open: overlapping coverage.** The reader marks film reviews Essential but follows essays ordinarily. A review in essay form matches both. Which rule governs inclusion, how many placements are appropriate, and what explanation should the reader see? Keep both matches visible in design examples. Neither rule order nor a database uniqueness constraint settles the editorial question.

Let related works across sections become a special feature when the evidence warrants it. Explain the connection and the choices behind it without interrupting reading. A feature does not permanently rearrange the reader’s sections. The edition can grow with the material; exact length, page geometry and budget policy remain design questions.

A **developing preview** is provisional. A **rehearsal** asks how the same material would look under different choices. A **published edition** stands. Corrections apply to the future, with their scope visible before confirmation.

Group confident duplicates while keeping their origins accessible. A narrated essay may be a useful alternative; two independent reviews are not duplicates. When warranted, compose distinct perspectives together and let the reader open each. Grouping must be reversible. Reading in one paper is personal knowledge, not automatic exclusion in another. Cross-paper repetition policy remains open.

## Remembering and making

- **Atlas:** one paper’s changing relationships. Settings, the paper, an individual work and a retrospective open the same Atlas. Carry the relevant work or date into the view. Return to the reader’s previous place, including filters, focus and scroll position. Keep collected, published, kept and developing material distinct. Show dates and evidence. A link opened elsewhere proves neither attention nor influence.
- **Personal library:** saved works and passages across papers. Preserve provenance. A quotation can return where useful, not as a recurring obligation. A link does not confer permission to copy a work.
- **Notebook:** the reader’s own synthesis. One note may draw on several papers without changing any subscription.
- **Personal portrait:** the reader chooses what represents them across papers. A practical subscription need not appear. Preview what will actually leave the private collection before sharing or printing.

### What survives cleanup

These are design targets, subject to retention and rights review. Where preservation is not permitted, offer only a permitted reference and the reader’s own words; make the limitation clear before capture.

Distinguish a link, a deliberately preserved copy and a clipping. Say when a full copy cannot be kept. Protect explicit saves from automatic cleanup. A clipping should keep the selected words or image detail, attribution, original locator and reader’s comment even if an otherwise unprotected body expires. Offer the exact context while available; never silently substitute a correction. Today [marks pin whole versions](../data-model.md); independent excerpts require a reviewed change.

For new issues, aim to keep a compact, faithful edition that opens without the publisher or a model. Let readers protect selected issues and retain higher-resolution originals selectively. Before offering a storage saving, show which page, enlargement or article view would change. Do not silently downgrade an existing issue. The exact rendition and fidelity tests need review before changing retention.

Use a storage budget and optional source policies. Reclaim rebuildable artifacts first. Preview what would stop opening or become unsearchable before losing material. Historical evidence is not a promise of full-text access. Unfollowing, removing a reference and deleting a possession are separate actions.

Notebook should support comparison, visual arrangement and synthesis across papers. Later, let readers sync selected notes and reference portable clippings in an existing Obsidian vault. Keep identities through renames and preserve conflicting edits. A link back requires access; a portable quotation should work offline. Sync direction, deletion propagation and conflict UI remain open. No implicit access to the rest of the vault.

## Reader memory and delegation

These are proposed defaults, not authorization to start tracking. Private reading suppresses activity capture, including derived signals, not just their display. Attribute a reading action only to its known paper of origin; do not copy it into other papers. Clearing memory removes activity-derived insights, not publication history or deliberate possessions.

- **Practical memory by default:** remember internal opens, position, revisits and explicit reading state for the reader, not external analytics. Reaching the end is not proof of reading. Richer reflection such as approximate active duration is opt-in. Avoid a detailed interaction log without a demonstrated use. Provide private reading, exclusions and clearing that also addresses derived personal insights without deleting deliberate saves.
- **Atlas:** distinguish followed, qualified, printed, opened, explicitly read, kept and used in writing. Compare subjects or periods, trace a quotation into a note, or explore a possible connection. Preserve familiar geography across lenses. Show evidence, dates and gaps; label model similarity separately from a credit or a reader’s own link. A follow can be practical rather than an expression of identity. Keep declared interests, behaviour and inferred interests separate. The reader chooses what represents them; inference changes neither filing nor editorial policy by default.
- **Optional delegation:** let readers assign a scoped brief, inspect reasons, compare rehearsals and revoke authority. Future trusted editors may rank and automatically publish personal editions; assistants may maintain boards, watch prices or seek new perspectives. Keep unsolicited discoveries apart from subscriptions. A watch is not authority to buy, publish externally or disclose private material. Keep core workflows usable without agents.
- **Sharing later:** preview exactly which article, edition or moodboard leaves the garden. Share only permitted material by revocable link, not the underlying workspace. A self-hosted community could compare deliberately shared perspectives. Do not expose private annotations, reader history or source credentials by association.
- **Trust:** prioritize server-side search and intelligence. The host operator remains trusted; do not promise end-to-end encryption. The admin interface should manage health, budgets and accounts without routine access to private gardens. Reuse demonstrably public computation only under the [proposed isolation boundaries](../adr/0187-a-private-garden-with-reusable-public-work.md). No cross-reader access follows from a matching URL or hash.

## When a choice changes

Test the design with a second paper and a later date. A setting that looks harmless on an empty account can have a surprising reach.

| Reader action | Check immediately | Check after the next edition |
|---|---|---|
| Correct a mistaken creator match | Show the affected channels. Do not silently add or remove a follow. | Yesterday’s printed credit still appears as printed. A corrected attribution can be shown separately. |
| Move a critic from *Watching* to *People* | Say whether this moves a filing reference or changes an editorial instruction. | The other paper keeps its choices. If a story prints elsewhere, show why. |
| Stop following a journal | Distinguish leaving this paper from disabling a shared input. | A saved passage survives. Open the pinned context when retained. A gap in Atlas history remains a gap. |
| Change a delivery time | Show which paper changes and when the choice takes effect. Distinguish changing the account timezone. | The next schedule reflects the change; the dates on published issues stand. |

These are design checks, not a claim that every action ships. The hard case is a reversal: undoing a choice should not erase later work or imply that the earlier choice never happened.

## Implementation boundaries

These are notes, not aliases. Check the linked consumer before making a runtime claim.

| Search term | Current boundary |
|---|---|
| `creator_id` | The [composition identifier](../../backend/app/curated/facts/titles.py) combines a source ID with a name slug. It cannot recognize a critic across a podcast and a journal. There is no account-wide creator registry today. |
| `sources`, `profile_sources` | [Repository](../../backend/app/repositories/sources.py): a user-scoped source and a paper link are distinct. One link per paper and source holds one set of editorial choices, not several coverage rules. Source tags are shared within the account, not paper-local folders. Source creation alone cannot tell whether a link was new. Check the follow response separately. Account-wide restoration and health resets are not paper-local edits. |
| `always_feature`, `pool.source_cap` | [Treatment](../../backend/app/curated/editor/treatment.py) favors candidacy within a desk. [Curated intake](../../backend/app/services/curated_compose.py) can exclude candidates before selection. Neither implements Essential. A stored reason is not proof the reader can inspect it. |
| `ScheduleIn` | [Schedule API](../../backend/app/api/v1/schedules.py) accepts weekdays and local time per paper. The [account timezone](../../backend/app/services/account.py) applies to all papers. Read the next preparation from the response; do not promise an exact arrival time. |
| Atlas | The route `papers/[slug]/atlas` draws one paper from printed appearances ([loader](../../frontend/src/lib/server/atlasEvidence.ts), latest 60 editions). A place is dated by its first print, not a follow; shared names are a labelled text rule; the keep lens shows only highlights that a note keeps. No paper-level qualification history exists, so the retrospective stays a design goal. See [decisions](../decisions.md) 24-27. |
| `/archive`, `item_highlights`, `note_sources` | The [archive route](../../frontend/src/routes/archive/+page.server.ts) lists editions. Legacy composition backfill was deleted with the legacy composer (ADR-0088 am.09; S2). Neither is the personal library. See [marks and source attachments](../data-model.md) for what is pinned. |

New storage, retention, tracking or public sharing needs its own review. Follow the [decision guide](../decision-guide.md) and [reserved seams](../extension-seams.md) before changing contracts.
