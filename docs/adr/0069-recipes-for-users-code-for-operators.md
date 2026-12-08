# ADR-0069: Recipes for users, code for operators
- **Status:** accepted (owner, 23 November 2026, as the record of the code that ships; was: proposed)
- **Date:** 2026-11-09
- **Deciders:** Dhruv Khatod
- **Related:** TASK-DK0212, `docs/plugins.md`, `docs/extension-seams.md`, ADR-0036, ADR-0061
## Context
The plugin SDK is deliberately narrow, but plugin code runs inside the worker
process with the worker's environment and database credentials. That is
acceptable for operator-installed code and unacceptable for code a reader
uploads. A multi-tenant server cannot copy Obsidian's model: Obsidian runs one
user's community code beside one user's vault, not every user's content in one
process.
Users still need a way to add sources the built-in plugins do not cover. Many
of those sources are a URL plus selectors, not a program. Scrapling already
sits behind `ctx.render`, but only as a Cloudflare-wall solver; its selector
parser and adaptive extraction are unused. The ingestion contract also trusts a
plugin too much: `produces` is declared in the manifest but never checked, and
`ctx.state` is documented as persistent but never read or written.
## Decision
We will use three tiers.
1. **Recipes are data, installable by users.** A recipe names a URL, a fetch
   mode (`http` or `render`), an item selector, and one selector per field. The
   host validates it and executes it. A recipe cannot import code, read files,
   use the database, or choose its own network policy.
2. **Code plugins are operator-installed.** They keep the current filesystem
   install, the SDK boundary, and the operator trust model. End users do not
   upload Python.
3. **Sandboxed user code is a separate future decision.** It needs a process or
   WASM boundary, explicit capabilities, resource limits, signing and an ADR.
   It is not an API route added to the current worker.
The host owns Scrapling. `ctx.scrape(recipe)` resolves selectors through one
`ScrapeService`; plugins and recipes never import Scrapling. The service uses
the guarded `ctx.http` client for `http` recipes and the existing render
capability for `render` recipes, so SSRF and body-size rules stay in one place.
The ingestion contract becomes explicit:
- an item is accepted only when its `type` and `schema_version` match the
  plugin's manifest `produces`;
- a configured plugin's empty result is normal and keeps the source;
- a source's `source_state.state` is passed to the plugin as `ctx.state` and
  written back after the fetch;
- all HTTP status mapping uses the same typed failure vocabulary.
## Consequences
### Positive
- A reader can add a long-tail source without executing their code.
- Scrapling has one host-owned place, so a dependency upgrade does not touch
  every plugin.
- The ingestion contract is enforced at the boundary, not documented only.
- Incremental fetches become possible because `ctx.state` is real.
### Negative
- A recipe is less expressive than a plugin; some sources still need code.
- Recipe validation becomes a contract that must stay versioned.
- The host gains a selector parser and must keep its Scrapling version pinned.
### Neutral
- The recipe catalog and install UI are an additive slice on top of this
  contract; the data model and install path do not change.
- Uninstalling a user code plugin remains impossible because users still do
  not install code.
## Alternatives considered
- **User-uploaded Python with the current loader:** rejected. It gives a
  stranger the worker's environment, database credentials and every user's
  content.
- **Expose Scrapling in the plugin SDK:** rejected. It couples every plugin to
  the scraper and lets code plugins bypass the host's network policy.
- **A separate first-party web plugin with no recipe contract:** rejected. It
  solves one site and repeats the same selectors in config, without a reusable
  contract.
- **Operator-only forever:** rejected. It leaves the long tail of sources
  unreachable for readers who cannot run code.
## References
- `backend/app/plugins/sdk.py`, `backend/app/plugins/host.py`
- `backend/app/services/ingest.py`
- `backend/app/fetch/__init__.py`, `backend/app/fetch/render.py`
- `docs/plugins.md`, `docs/extension-seams.md`
- ADR-0036, ADR-0061

## Addendum: the live desk holds the page (TASK-DK0215)

The editor first shipped with one dry run per button press. That welded two
different costs together: reading a page (an outbound request, and a browser
launch in `render` mode) and asking it a question (a selector pass over a
document the worker already holds). A reader edits a selector far more often than
a page changes, so the press paid the read every time.

**Decision.** Split them, and keep the document.

1. `POST /v1/recipes/inspect` reads the page once and holds the fetched document
   in an in-process page tab, keyed by an opaque token that belongs to one
   reader. It answers with the blocks that repeat on the page and spends the
   existing preview budget, because it is the same outbound read.
2. `POST /v1/recipes/probe` redeems the tab and resolves the recipe against the
   held document. No network, no browser, no write, no rate. The page address
   comes from the tab, never from the request, so a token can only look at the
   page its reader asked for.
3. A tab is a cache, not state. It expires after ten minutes, a reader holds at
   most three, the worker holds at most two dozen, and a document over six
   megabytes is not held at all (the reader falls back to one-off previews).
   Losing a tab returns `410 page_expired`, which the client clears by reading
   the page again. Nothing is shared between processes, so a multi-worker
   deployment re-reads when a probe lands on the wrong worker, and degrades in
   cost rather than in correctness.
4. Holding the document makes the page legible. The same document answers which
   blocks repeat and where the fields inside one block live. Every suggestion is
   checked with the `ScrapeField` rule the scraper uses, so a suggestion cannot
   promise a value a fetch would not read, and every suggestion carries a
   `{code, params}` reason the surface renders into words.

**Consequences.** The editor answers on a keystroke, and a page with a hard wall
costs one render per session instead of one per press. In exchange the host keeps
a bounded document cache, and a probe's CPU cost sits in a worker thread rather
than on the event loop. Expiry is a normal path, not an error: the surface
re-reads and the reader never sees it.

**Rejected.** Re-running the whole preview on a debounce (pays the read per
keystroke, and a browser launch in `render` mode); sending the document to the
browser and querying it there (moves the parser into the client, duplicates the
selector rule, and ships third-party markup to the reader); a shared cache such
as Redis (a new dependency and a new failure mode for a ten-minute working set).
