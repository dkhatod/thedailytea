# ADR-0110: A source declares its behaviour, and a listing is not a read

- **Status:** accepted (manager, under the owner's grant of 1 December 2026; DECISIONS-LOG D20)
- **Date:** 2026-12-01
- **Deciders:** Dhruv Khatod (owner), the picture-sourcing lane; the desk selector's side is the
  gate's
- **Related:** ADR-0094 amendment 05 (the baked-text model), ADR-0097 (a plugin declares its shape
  facts), ADR-0088 amendment 09, `docs/curated-edition-design.md` §13 ("Watching prints what
  aired"), `harness-local/agent-workflow/EXTENSIBILITY-GAPS.md` G6, G7, G10, D17

## Context

Four rules in the curated engine named a source instead of reading what the source declared:

| rule | where | what it named |
|---|---|---|
| an item's media form is video | `contracts/form.py::_media_form` | `platform == "youtube"` |
| a channel is the publisher's own name | `facts/build.py::_source_name` | `plugin_id == "youtube"` |
| a title repeated its own channel is a creator edit | `facts/build.py` (title trim) | `plugin_id != "youtube"` |
| many title-only items print as one keyed line | `flow/more_entries.py` | `GROUPED_SOURCE_HINTS = ("anilist",)` |

Every one makes a new source an engine change, and the second and third make a *contract* change
for a behaviour the source itself knows. The facts layer already has the right home: the adapter is
per-source vocabulary (`facts/adapters/youtube.py`), and the engine dispatches to it by plugin id.

D17 sits in the same seam from the reader's side. Design §13 says what Watching prints: "Only
AniList episodes that aired by the edition's morning print as anime. A show card that is not an
aired episode cannot lead the paper or print outside More." Today the adapter makes every card an
`article`, so a show with nothing aired is priced as a one-minute read and printed as one.

## Decision

1. **A source's adapter declares its behaviour.** `facts/adapters/capabilities.py` holds one frozen
   `Capabilities` record (`own_channel`, `group_rows`, both false by default), each adapter module
   declares its own constant, and `facts.adapters.capabilities(plugin_id)` answers the declaration.
   The engine reads the declaration and never a name. A source that declares nothing gets the
   default, and an unknown plugin id is not an error.
2. **The media form reads the item's kind.** The kind is already the adapter's stated fact
   (`Draft.kind`), so `_media_form` reads `kind == "video"` and the platform parameter goes.
3. **A card with nothing aired is a listing.** The AniList adapter states `shape="listing"` when the
   item has no episode and no richer declared shape of its own (a ranking keeps its ranking; a
   listings box with rows keeps its programme). `facts/build.py::_length` states no minutes for a
   listing: a card of what is to come is not a piece to read. The shape is the adapter's word, so no
   engine line names the source.
4. **`ItemFacts.group_rows`** (bool, default false) carries the source's declaration to the back
   page, which groups a source's title-only items into one keyed line when the fact says so.
   *Clarified by [ADR-0101 amendment 01](0101-amendment-01-every-eligible-item-keeps-one-home.md) (#129, 20 December 2026):* one keyed source line is not sufficient representation. Prefer individual rows. A grouping hint may affect presentation only if every member remains identifiable and individually actionable; keep the source-declared behaviour and adapter boundary, with no new grant to remove `group_rows` or persisted facts.

## Consequences

### Positive

- A new source that states its own channel, or groups its rows, adds one line in its own module and
  no engine line. `tests/test_facts_capabilities_10.py` declares a fixture source and holds that
  promise; the same file fails if an engine file compares a plugin id or a platform to a name.
- A show with nothing aired states no reading minutes and says what it is, so the desk selector can
  outrank it without re-deriving why.
- The back page's grouping is a fact a fixture can set, not a string a test has to spell.

### Negative

- One stored fact more per item (`group_rows`), and a re-run before old items state it.
- The listing is a shape, not an `ItemKind` member: a new kind would force the editor's
  `RUNDOWN_GROUPS` and `flow/returned_pairings.py::GROUP_OF_KIND` (page-shapes' files). When a listing must
  change its rundown group or be outranked as a kind, that is the pair of lines to add.

### Neutral

- The declaration lives on the *facts* adapter, not on a plugin manifest: the plugin's own
  `capabilities` field was retired (ADR-0036, `docs/extension-seams.md`) because the fetch layer
  owns rendering. These two are different seams with different consumers.

## Alternatives considered

- **A new `ItemKind` member `"listing"`:** the honest reading of "the listing kind", and refused for
  this set only because it forces two page-shapes files the brief excluded (`editor/constants.py`,
  `flow/returned_pairings.py`). The proposed diff is in the set's exit; the shape route costs one generic
  line in `_length` and no new vocabulary.
- **Keep the name tests:** a new source then edits three engine files, and every engine file grows a
  list of names, which is the drift `EXTENSIBILITY-GAPS.md` measures.
- **A style row for the grouping:** the grouping is what a source *is*, not how the paper looks; a
  style row would put a source's behaviour in the reader's look settings.
