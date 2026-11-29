# ADR-0078: Google News sources print headlines with their coverage

- **Status:** proposed
- **Date:** 2026-11-29
- **Deciders:** Andy Chang (review: Dhruv Khatod)
- **Related:** TASK-AC0008, ADR-0010 (feed bodies), ADR-0013 (identity vs
  settings), ADR-0046 (YouTube, the same "data now, design later" split),
  docs/plugins.md §2 §4

## Context

The owner wants Google News as a source: a topic section or any search, as a
newspaper's news pages would carry. Google News has public RSS with no key.
Checked live on 2026-11-29:

- **Search:** `/rss/search?q=<words>&hl&gl&ceid` gives up to 100 items.
- **Topic:** `/rss/headlines/section/topic/<NAME>` answers 302 to an encoded
  `/rss/topics/<id>`, which gives about 70 items.
- **Each item** is "Headline - Outlet", with a `<source url>` naming the outlet,
  a publish time, and a stable `<guid>`. Its HTML `<description>` may list the
  related coverage Google clustered with it, up to about 5 headlines from other
  outlets.
- **No article text and no picture.** The `<link>` is Google's own
  (`news.google.com/rss/articles/<id>`). It reaches the publisher only through
  JavaScript in a browser; a server's request 302s back to Google.

Before this change, a pasted `news.google.com/rss…` link went to the `rss`
plugin. With full text on, that plugin keeps only items with an article body,
so the add was refused as "only lists headlines".

## Decision

1. **A `google_news` plugin.** One source per **topic or search**, stored as
   `feed`:
   - `topic:<NAME>` for World, Nation (U.S.), Business, Technology,
     Entertainment, Sports, Science or Health;
   - `topic-id:<id>` for a topic link pasted from Google News;
   - `search:<words>`.

   Top stories and locations are left out by the owner's choice.
2. **The edition is a setting.** `edition` is one of eight English editions
   (`US:en` by default, then UK, Canada, Australia, India, Ireland, New
   Zealand, Singapore). It maps to `hl`, `gl` and `ceid`. It is not identity:
   changing it keeps the source and its history (ADR-0013).
   `IDENTITY_KEYS["google_news"] = ("feed",)`.
3. **An item is a headline**, `article@1`:
   - **title:** the headline without the " - Outlet" suffix, removed only when
     it matches the item's `<source>`;
   - **url:** Google's link;
   - **external id:** `gnews:<guid>`.
   - **Body:** the outlet line ("From Reuters. Also covered by BBC and CNN."),
     then the related headlines as a list. It is the body, not only the
     summary, because the composer measures the body: a body-less item would
     print as a bare title.
   - **`payload.news`:** everything the feed says: the outlet and its site,
     the related coverage with its links, the feed and the edition.
   - An outlet that gives its address as its name prints as its site.
4. **Newest first, up to `limit`** (default 15). Google orders a feed by
   relevance; a paper wants the newest. An empty feed is no headlines, not a
   failure.
5. **The sources page sends news.google.com links to this plugin** before its
   unsupported-host check. `google.com` stays on that list, so the feed and
   Substack adds still refuse Google's other pages. The setup card takes a
   topic's name (with aliases like "tech" and "U.S."), a Google News link, or
   else search words.

## Consequences

### Positive
- A reader can follow a beat ("Technology") or a subject ("climate change")
  with no key, in their country's edition.
- Every story says which outlets covered it, which is a newspaper's "also
  reported by" for free.

### Negative
- **Headlines only.** There is no article text, and the link opens Google,
  not the publisher. Resolving the publisher's own link needs Google's
  private decoding endpoint, and is not done.
- **Duplicates are possible.** A Google News headline and the same story from
  a followed feed have different URLs, so the composer's canonical-URL check
  cannot see they are one story.
- **The feed is not a contract.** Google may change it, and a change fails as
  `parse_error`. An encoded topic id that Google retires fails as `not_found`.

### Neutral
- How headlines print (a "News in brief" look rather than full stories) is a
  layout decision for later.

## Alternatives considered

- **Keep using the `rss` plugin with full text off:** every item would be a
  bare title with no outlet or coverage, and nothing would say the item is a
  headline.
- **Top stories and locations:** not chosen now. Both are the same feed
  shape, so they can be added later as more `feed` forms.
- **The edition as identity:** then "Technology, UK" and "Technology, US"
  would be two sources. The owner chose a setting.

## References

- `plugins/google_news/` (`plugin.toml`, `config.schema.json`, `google_news/__init__.py`)
- `backend/tests/test_plugin_google_news.py`; `backend/tests/fixtures/google_news/`
  (trimmed live recordings, 2026-11-29); `backend/tests/test_source_plugin_add_db.py`
- `frontend/src/lib/paper/sources.ts` (`parseGoogleNewsLink`, `googleNewsFromInput`)
