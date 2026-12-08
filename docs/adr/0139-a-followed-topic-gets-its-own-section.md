# ADR-0139: A followed topic gets its own section

Status: Accepted (owner approved the direction, 6 Dec)

## Context
Google News topics were a fixed list of eight style rows under News. A followed search
(`search:climate`) named no topic, so its stories fell into the general flow. Settings showed
no structure for sources a reader had not added yet.

## Decision
1. The style names a template section in `labels["topic.template"]`.
2. For each named topic that the paper follows, settings and compose use a section with a
   matching claim. If the style has no such row, it copies the template under the same parent
   (`editor/topic_desks.with_topic_desks`). The other stock topic rows do not appear as a fixed
   menu. The section exists before its first story arrives.
3. A followed Google News named topic or search states its topic. Opaque topic IDs cannot name a
   section. The plugin also states the topic on newly fetched stories. Reader choices for an
   absent topic remain stored so following it again does not reset them.
4. Anime is an ordinary style row claiming AniList items. The distinction between no sources
   and followed sources with no stories remains under verification; do not infer one from the
   other.

## Consequences
- A new topic needs no code and no style edit; a designer tunes the template row once.
- Reader room, hide and order choices are keyed by desk id. A generated `topic-<word>` section
  appears in settings from the paper's followed source, before fetch.
- The style transformation takes named topics as data, independent of the source that supplies
  them. Google News is its current source adapter; another source adapter needs its own evidence.
