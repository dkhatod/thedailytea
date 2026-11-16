# ADR-0091 amendment 02: a fetched page trusts its extraction

- **Status:** accepted (manager, 16 November 2026, under the owner's direction that an edition is edited, not merely long)
- **Related:** ADR-0091 (full stories), `docs/plugins.md` §2 (the SDK), `backend/app/plugins/feedparse.py`

## Context
`article_blocks` falls back to the whole HTML when the extractor keeps less than 60% of the text.
That guard protects a short feed body. A fetched web page is mostly navigation and footer, so
the guard threw away the clean article and printed the site's chrome as the story
(`Skip to content … Sections Forum`, `Manage Preferences © Condé Nast`, `Log Out`).
Separately, the block converter treated inline `<code>` as a block, so one word in a sentence
became its own line.

## Decision
- `article_blocks(html, url=None, *, page=False)` and `with_body_html(..., page=False)` gain a
  keyword-only `page`. With `page=True` (the full-story fetch) a non-empty extraction is kept
  whatever its share; a failed extraction returns no blocks, and the caller keeps the feed
  excerpt. With the default, a feed body behaves exactly as before.
- Only `<pre>` is a code block. Inline `<code>` stays in its paragraph.

## Consequences
- Additive SDK change: the default keeps every existing plugin's behaviour; no manifest field.
- Stored bodies are not re-parsed; an item gets the fix the next time its story is fetched.

## Addendum (same day): pictures and their stated size
- On a fetched page (`page=True`), a picture prints only when the extractor's article names it;
  related-story cards and galleries go (a Verge story kept 23 card pictures in a 5-block
  article). If the extractor names no picture at all, the rule is silent and pictures stay.
- An `<img>`'s stated `width`/`height` are kept on the image block, so an unsized picture is
  known to be unsized. Feed bodies are unchanged.
- Measured on the owner's re-captured days: live 58 -> 33 A4 pages (140 -> 67 phone),
  fullstory 72 -> 33 (179 -> 68); no A4 page under 51 words.
