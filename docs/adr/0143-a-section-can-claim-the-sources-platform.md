# ADR-0143: A section can claim the source's platform

Status: Draft

## Context

A reader can place a source on a section explicitly. Otherwise the editor files each item by facts. A Substack publication does not state its platform in those facts, so a section cannot claim its posts without a platform-specific branch or an implicit, persistent reader override. Neither is the reader's choice. One source can also contribute to multiple sections, so a source's last printed section is not a promise about its next item.

## Decision

Carry the stored source plugin identifier as an optional item fact. The builder takes it from the stored source, not from a URL or a publication name. Raise the curated contract version. This development change does not migrate or add compatibility behavior for existing editions; regenerate them.

The existing desk predicate vocabulary can name the fact. The magazine style adds a top-level Substack section that claims the Substack plugin. A matching platform claim ranks above automatic topic, length and kind claims; an explicit source assignment remains first. A hidden section does not claim. A different style or source can use the same predicate without engine branches. The choice keeps its structured desk reason.

Settings distinguish an explicit source assignment from a source actually observed in an edition. An observed source is evidence about that edition, not a permanent assignment or a promise about future stories. Source lists and observations remain scoped to the selected paper and user.

## Consequences

Existing editions remain immutable and are not migrated; new editions can place Substack posts differently. The owner explicitly chose this behavior. A source override can still place its stories elsewhere. A future plugin or style can use the same fact and predicate without Python code naming that plugin.

## Evidence required

A source-to-facts test must fail when the field is dropped. An editor test must prove default Substack filing, explicit override, and a different plugin. A second-consumer test must add a different platform claim using only style data. Settings and composition must be checked against the real paper and a second paper.
