# ADR-0145: One stated story address is one editorial placement

Status: Accepted (owner approved)

## Context

The owner wants one editorial placement for a story even when several followed sources offer it. A video can arrive from a channel and a playlist as two item IDs. The existing same-source title-and-summary rule cannot identify that pair. A title alone is not enough: different videos or articles can share one. A source homepage alone is not enough either.

## Decision

The editor can recognize a cross-source repeat when both items state the same HTTP(S) story URL and the same comparable title. This is an additional generic identity fact, not a plugin-specific URL parser or fuzzy similarity rule. The first pool item stands for the story, and the existing structured duplicate reason states the rule and the kept item. Existing catalogue, event and same-source rules still apply. An invalid or absent URL cannot make this claim. Different URLs or different titles do not merge by this rule.

The one-placement rule concerns editorial content. Contents, More references, and genuine article continuations may refer to the same story. A navigation reference is not another editorial placement.

## Consequences

Different links to the same story are not inferred to be identical; sources must state a common address or other supported identity. This conservative boundary avoids erasing distinct stories. A future source can use this rule without an engine branch. Item versions and past editions remain immutable; compose a new edition to apply it.

## Evidence required

A two-source video pair must merge; distinct titles sharing an address and distinct addresses sharing a title must not. A different kind of story must use the same rule. The actual editor must account for the merged item and state the rule and kept item, and a composed paper must not place the repeated item as editorial content.
