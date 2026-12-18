# ADR-0091: A feed fetches the full story

**TL;DR:** accepted ADR-0091 (16 Nov 2026): a feed fetches the full story; rule 4's plugin sleep/sequential fetch and rule 7 are amended by [amendment 03](0091-amendment-03-a-fetch-layer-host-budget-defers-and-remembers.md) (fetch-layer per-host budget, durable deferral, additive `next_check_at`).

- **Status:** accepted (owner, 16 November 2026)
- **Date:** 2026-11-16
- **Deciders:** Dhruv Khatod
- **Related:** ADR-0010 (full-text articles), ADR-0013 (RSS extraction settings), ADR-0036 (the render
  door), ADR-0061 (a proof lost is not a source failed), ADR-0069 (recipes for users, code for
  operators), `docs/plugins.md` §2 (the SDK), §5 (the fetch layer), `docs/extension-seams.md`
  (plugin boundary — **gated tier: this ADR precedes the code and a human merges both**).
  **Amended by [amendment 03](0091-amendment-03-a-fetch-layer-host-budget-defers-and-remembers.md)**
  (rule 4's plugin sleep and sequential fetch are replaced by the fetch-layer per-host budget
  with durable deferral; rule 7 gains additive `next_check_at`).

## Context

A feed states as much of a story as it wants to. Measured on the private corpus (16 November 2026):
17 of 27 RSS items end with a "Read full article" link and carry 87–267 words in three paragraphs —
The Verge's summary of an article it has. On a day captured from those sources every item was an
excerpt, so the paper's editor had nothing it could print as a feature and the edition was a rundown
(ADR of the rundown edition, plan §8.0). BBC News's own feed is the same shape in a different
costume: one line of description per story.

Three facts shape the decision:

1. **The excerpt is already a fact.** `facts/body.extent` calls a body whose last paragraph is a
   "continue" label an `excerpt`, and the editor never prints an excerpt as the article (owner, 15
   November 2026). A fetch that turns an excerpt into the whole story therefore needs no new rule
   downstream: it changes the body, and every existing rule follows.
2. **The network is the plugin's, through one door.** Plugins import only the SDK and reach the
   network only through `ctx.http` (AGENTS.md, `docs/plugins.md` §2), where the SSRF guard, the body
   cap, the redirect limit and the timeouts already live. A second fetcher would be a second set of
   rules to keep true.
3. **The paper must not read what a page forbids.** A story fetch is a request the *source* makes on
   the reader's behalf, so it obeys the site's `robots.txt`, and it stops at a paywall instead of
   printing the wall.

## Decision

1. **The fetch fires from the item, not from a list of sources.** After a feed is parsed, each entry
   that is a summary of an article it links to — the last printable paragraph is a "continue" label
   (the same signal `facts` reads), or its body is under `EXCERPT_WORDS = 300` — is fetched once, at
   its own `item.url`. `fetch_full_story` (default **true**) is the per-source switch; `full_text:
   false` turns it off too, because a reader who asked for summaries asked for no fetches.
2. **One SDK module does the work.** `app/plugins/fullstory.py`, importable by every first-party feed
   plugin: `fetch_story(ctx, items)` returns the items with their bodies rebuilt where a story was
   obtained, and records the outcome on each item it touched. `rss` calls it; `substack` does not,
   because a Substack excerpt is a *wall* rather than a summary, and that plugin's own archive and
   login path already reads exactly the posts the reader paid for (ADR-0044). A later `web_recipe`
   can call it as it stands.
3. **Robots first, and cached per host.** `<scheme>://<host>/robots.txt` is read through `ctx.http`
   once per host per run, with a `ROBOTS_TTL_S` cache in `ctx.state` so a run that follows a source
   every hour does not refetch it. A 404 or an unreachable robots file means "no rules stated" and the
   fetch proceeds (RFC 9309 §2.3.1.2: unreachable is not a ban); an explicit `Disallow` for the path
   stops the fetch and records `robots`. The most specific matching `User-agent` group wins, with
   `*` as the fallback; `Allow` beats `Disallow` at equal length.
4. **One request at a time, politely.** Story fetches run sequentially, never concurrently, ordered
   oldest first. Between two requests to the same host the plugin waits `FETCH_DELAY_S = 1.0`. Each
   request has `FETCH_TIMEOUT_S = 10`, sends an `Accept: text/html` and the layer's own User-Agent
   (`TheDailyTea/0.1 (+self-hosted feed reader)`, which names the app), and is subject to the layer's
   `5 MB` body cap. `FETCH_PER_RUN = 10` stories per source per run protects the plugin's 30-second
   budget: the rest keep their excerpts, say so, and are fetched on the next run. **Per-host rate
   limits belong to the fetch layer** (`docs/plugins.md` §5 lists them as not yet built); this ADR
   keeps the delay in the plugin and does not move that boundary.
5. **One fetch per item version, and the story is kept.** `ctx.state` holds, per entry,
   `stories[external_id] = {fingerprint, state, words, body, image, summary}`, where the fingerprint
   is the item's `published_at + url`. An item whose fingerprint is unchanged is never refetched, and
   the story it already has is **re-applied** from the record rather than refetched: without that, a
   later run would file the feed's excerpt over the fetched body as a new version. At most
   `STORIES_REMEMBERED = 200` stories are held per source; the oldest fall off.
6. **A wall is not a story.** The extractor is the one already trusted for a page
   (`feedparse.article_blocks`, ADR-0010), so the body it yields is measured against the feed's. The
   fetch is recorded `paywall` and the excerpt is kept when either signal fires: the extracted body
   is shorter than the feed's own (`PAYWALL_SHORTER = 0.5` of its words), or it is under
   `PAYWALL_MIN_WORDS = 60` while the page carries one of a short closed set of wall markers
   ("subscribe to continue", "this content is for subscribers", "already a subscriber", "start your
   free trial", "to read the full story"). A keystroke is never faked: no cookie, no login, no render (ADR-0036's door stays for
   sources the operator names, not for a feed's stories).
7. **The outcome is a fact on the item.** `payload.story = {"state": ..., "url": ..., "words": ...}`
   with `state` one of `fetched`, `robots`, `paywall`, `failed`, `capped`, `skipped`; `facts` reads it
   and states it as a structured fact beside the body, so a reader of the record can see why a story
   printed as an excerpt. No item text is ever logged.
8. **A failed story never fails the source.** A network error, a timeout, a 500, a body the extractor
   cannot read: the item keeps its feed body and records `failed`; the run is `ok` (ADR-0061: the feed
   is readable). The host logs the failure's *type* only.
9. **The story rebuilds the body through the existing door.** `feedparse.with_body_html` already takes
   an item and a fuller HTML document and rebuilds `payload.body`, `payload.image` and
   `payload.summary` through `article_blocks`, leaving the item untouched when the extraction is
   empty. The story fetch uses it, so a fetched article is the same kind of body as any other, and the
   facts builder's chrome, entity, promotion and duplicate-picture rules apply to it unchanged.

## Consequences

### Positive

- A day captured from excerpt-only feeds becomes a paper with features in it, without a new editor
  rule: the body stops being an excerpt, and the editor's existing rules take the rest.
- The signals, states and numbers are named in one module, so a later model or a second feed plugin
  inherits them.
- robots.txt is obeyed and cached; a paywall keeps the excerpt rather than printing a stub.

### Negative

- A run can now make up to ten extra HTTP requests per source, which is a real cost for a self-hosted
  reader and a real risk for a site that rate-limits. `FETCH_PER_RUN` and `FETCH_DELAY_S` are the
  knobs; both are provisional.
- `ctx.state` grows with one entry per recalled story, and an entry carries the story's body so a
  later run can re-apply it (rule 5). The cap is `STORIES_REMEMBERED = 200` per source; a busy feed at
  that cap holds 200 extracted bodies in the source's state row.
- The body of a fetched story differs from the feed's, so `full_text: false` users and
  `fetch_full_story: false` sources print two different papers from the same day. The ADR states the
  relation rather than hiding it.
- The extraction is the feed layer's, not a reader's: a page that serves different HTML to a bot gets
  the bot's HTML, and the paper prints what it was given.

### Not proved

- Whether robots.txt is enough for every source the owner may add. It is the site's stated rule; a
  site that states none is fetched, which is the standard reading (RFC 9309 §2.3.1.2).
- That 10 seconds covers the slow tail: measured on BBC and Ars Technica only, in one smoke run.
- That the paywall markers are complete. They are a closed list, and the second signal (a body
  shorter than the feed's) catches the wall the list misses.

## Alternatives considered

- **Ask the reader to paste a cookie for walled sites.** Rejected for this step: it stores a
  credential to read what a publisher sells, and Substack's own login already covers the one case the
  product supports (ADR-0044).
- **Fetch through `ctx.render` for every story.** Rejected: one render is one browser launch
  (~20 s, ADR-0036) against a 30-second plugin budget, for a page that plain HTTP usually serves.
- **Fetch lazily when the composer wants a feature.** Rejected: the composer runs in the worker's
  compose step with no network and no per-item budget, and an edition must be reproducible from stored
  facts.
- **A separate "enrich" job.** Rejected for now: it needs its own scheduling, budget and failure
  surface, and the ingest already has the item in hand at the only moment its version is decided.
