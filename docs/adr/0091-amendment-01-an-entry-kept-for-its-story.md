# ADR-0091 amendment 01: an entry kept for its story
- **Status:** accepted (owner, 16 November 2026; amends ADR-0091 rule 1; found while building it, `TASK-DK0380`)
- **Date:** 2026-11-16
- **Related:** ADR-0091, ADR-0010 §2 (a full-text source with no text is not an item),
  `app/plugins/feedparse.py`

## Context

ADR-0010 §2 refuses an entry that states a link and a summary but no full content, when the
source asked for full text: `_rss_item` returns `None`, so the item never exists. That rule
exists so a feed which promises text and does not send it cannot print a summary pretending
to be an article.

The live smoke run for ADR-0091 found the case the rule breaks: **BBC News's own feed**
(`https://feeds.bbci.co.uk/news/rss.xml`, measured 16 November 2026) is 33 `<item>`s, each
with a title, a link, a `<description>` of about twenty words, and no `content:encoded`.
`parse_feed` returned **0 items**. The story fetch had nothing to fetch: the entry was
dropped before the plugin could see it.

## Decision

`parse_feed` takes `stories: bool = False`. With `stories=True`, an entry that has no full
content is kept with an empty body and its stated summary; with the default it is dropped
exactly as before. The RSS plugin passes `stories=` its own `fetch_full_story` setting, so:

- a source that fetches stories stores the entry, fetches the article, and prints the story;
- a source that does not fetch them (`fetch_full_story: false`, or `full_text: false`) still
  drops a text-less entry, which is ADR-0010 §2 unchanged.

An entry kept this way has an empty body, so `facts/body.extent` calls it an `excerpt` (the
summary is not the article) and the editor treats it as a rundown row until the story lands.
If the fetch fails, that is what the paper prints: a line, and a recorded `failed`.

## Consequences

### Positive

- BBC-shaped feeds become readable at all. Live: 33 items from 0, 23 excerpts by the signals,
  10 stories fetched in one capped run (394–2316 words extracted).
- No new mode, flag or contract: one keyword argument on a parser that already had the rule.

### Negative

- The parser now has two behaviours for the same document, chosen by the caller. A plugin that
  passes `stories=True` and then does not fetch leaves text-less items in the pool, printed as
  rundown rows. The plugin is the only caller, and it passes the same setting it obeys.

### Not proved

- That every summary-only feed improves this way. Measured on BBC News only; Ars Technica's
  feed states full content, so it never takes this path.
