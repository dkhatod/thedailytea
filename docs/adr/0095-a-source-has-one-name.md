# ADR-0095: a source has one name, and the reader sets it in one place

- **Status:** accepted (owner, 22 November 2026, including the manager's rulings on its three questions: `sources.name` stays internal, editions freeze the name, only the source panel edits it)
- **Date:** 2026-11-22
- **Deciders:** the owner (the order and the panel, 22 November 2026: ADR-0088 amendment 10
  §8); drafted by `NamesADR` for `TASK-DK0459`
- **Related:** ADR-0088 amendment 10 §8 (the name order and "a source has one name
  everywhere") and its Consequences ("the schema version rises in the tasks that change the
  shape"), ADR-0069 (`web_recipe`),
  ADR-0091 (a feed fetches its story), `docs/plugins.md` §2–§3, `docs/schema.md` §3.3,
  `docs/data-model.md` §4, `docs/auth-and-api.md` §3–§4,
  `docs/mockups/curated-edition/settings-v5.html` (the source panel)

## Context

Amendment 10 §8 fixes the order a page uses for a source's name: the reader's alias, then a
name the source states, then the literal domain, then none. The order is already implemented
in one place, the curated facts builder. Everything else still prints the owner's internal
label. The same source therefore has four different names in four places:

| where it prints | code | today |
|---|---|---|
| the curated paper | `curated/facts/build.py:71,159-180` → `curated/flow/source_lines.py:17-29`, printed at `flow/desks.py::_row` and `flow/furniture/end.py:339` | stated (per item) → domain. Correct order, no alias |
| a stored edition, in the reader and the browser | `services/edition_header.py::edition_header` freezes `frozen_sources[alias].name`; `api/v1/edition_entries.py:74,103-118`; `frontend/src/lib/reader/ReaderArticle.svelte:105` | the owner's label — `theverge`, `YouTube BBCNews` |
| the Library and the source settings card | `api/v1/source_shapes.py:81-85` (`SourceOut.name`); `frontend/src/lib/settings/data.ts:14`; `settings/SourceSettingsCard.svelte:226` | the owner's label, as the card's `<h1>` |
| the notebook's stored-reading search | `repositories/item_search.py:21` (`s.name AS source_name`), matched at `:37`; `notes/SourceDiscovery.svelte:146` | the owner's label |
| a curated "capped sources" note | `services/curated_compose.py:544,559` | the owner's label |

The label is not a publisher. It is derived from the pasted address when the source is
added: `core/sources/feed.py:50-51` takes the first label of the host
(`label = host.removeprefix("www.").split(".")[0]`) and `core/sources/substack_links.py::normalize_substack`
does the same for a handle, so `name` and the per-paper slug `profile_sources.alias`
(`docs/schema.md:301-312`, `core/sources/substack_links.py::alias_from`) are made from one string.
`services/sources.py:207,234` write it to `sources.name`; `repositories/sources.py:80`
stores it.

The stated name is known but not kept. `plugins/feedparse.py:98-125` reads a feed's
`channel`/`feed` `<title>` and writes it onto **every item's payload** as
`payload.source_name`; `plugins/youtube/youtube/__init__.py:299,505` keeps a video's
`channel_title` under `payload.video`, never as the source's name. Nothing stores it on the
source, so it is lost as soon as a payload is rebuilt: **all 773 versions** in the refetched
corpus carry no `payload.source_name`, and 522 of them print the domain while 251 print a
stated name (the YouTube channel title) — `evidence/r11-clean/{mining.md:45,diff.md:26}`.
AniList, `web_recipe` and `all_events` state no publisher name at all.

So three things are needed at once, and each one crosses a seam: the plugin reports what the
source states, the source keeps it, the reader can name the source, and one resolver serves
every surface.

## Decision

We will keep one stated name per source and one alias per source, resolve the name in one
function, and print that resolver's answer everywhere.

### 1. One resolver

```python
# backend/app/curated/contracts/facts.py::source_display_name — the tiers are the fact's own
# source_name_kind, which is why the resolver reads a name and a kind, never a database
NameKind = Literal["stated", "label", "domain", "omitted"]


@dataclass(frozen=True)
class SourceName:
    text: str | None  # what a surface prints; None means print no source line
    kind: NameKind  # which rule supplied it


def resolve_source_name(
    *, alias: str | None, stated_name: str | None, address: str | None
) -> SourceName: ...
```

The order is the owner's: a non-empty `alias` (kind `alias`), else a non-empty `stated_name`
(`stated`), else the literal host of `address` with `www.` removed (`domain`), else
`(None, "omitted")`. It never invents words: `theverge.com` stays `theverge.com`.

It lives in `app/core/sources/` because a source is a sources-domain fact, not the curated
engine's. **Every caller resolves; nothing else chooses.** A surface that already holds a
resolved `(text, kind)` prints it and does not call the resolver again:

- the curated paper — `services/curated_compose.py` fills `StoredVersion.source_name` and
  `source_name_kind` once per source, from `sources.display_alias`, `sources.stated_name`
  and the item's address, and `curated/facts/build.py` **copies** them into `ItemFacts`
  instead of choosing. This keeps the import-linter contract "The curated facts import only
  the contracts" intact (`pyproject.toml`: `app.curated.facts` may not import `app.core`), keeps facts
  pure and hand-makeable, and leaves `printed_source_name` (`flow/source_lines.py`) as the
  paper's only name reader. Clean's rule in `facts/build.py:_source_name` **moves** to the
  resolver; it is not rewritten in a second place.

  One trap comes with it: the facts builder uses the resolved name twice more, for the
  title's own trim (`facts/build.py:76-84`) and as a chrome name that may be removed from the
  body (`:87-90`). The **alias is not one of those names**: it is the reader's word for the
  source, so feeding it to `without_furniture` would let a nickname delete a real sentence
  that happens to match. `StoredVersion` therefore carries the stated-or-domain name for
  those two rules and the printed name (which may be the alias) for the page.
- a stored edition — `services/edition_header.py` freezes the resolved name into
  `frozen_sources[alias]` at compose (`{"name": …, "kind": …}` beside `source_id` and
  `priority`), and `api/v1/edition_entries.py:103-118` returns it, dropping its own lookup
  into the label.
- the Library, the settings card and the source panel — `services/sources.py` resolves for
  `SourceOut`.
- stored-reading search — `repositories/item_search.py` also selects `s.display_alias` and
  `s.stated_name` (`:21`), and `services/item_search.py:search` resolves each row before it
  builds `ItemSearchResult`, so the row prints the name the reader sees. The keyword still
  matches the stored `s.name` (`:37`), so search keeps working for a slug the reader typed.

`app/curated/probes/review.py:675-689` calls the resolver itself, since a hand-made JSON item
has no database row.

### 2. The plugin reports the title, through the fetch result (the plugin boundary)

A plugin that knows the publisher's own name writes it as `payload.source_name` on each item
it returns — the channel or feed `<title>` for `rss` and `substack` (already done,
`plugins/feedparse.py:120-124`), and the channel title for `youtube`
(`plugins/youtube/youtube/__init__.py:299,505`, which must now also set
`payload.source_name`). No new SDK type, no new `FetchContext` member, no database handle:
`backend/tests/test_plugins_sdk.py` keeps asserting the member set, and this decision adds
nothing to it.

This is an **additive SDK contract** documented in `docs/plugins.md` §3: SDK 1.6.0
(`backend/app/plugins/sdk.py:SDK_VERSION`), inside every manifest's existing `>=1.0,<2.0`
range, so no installed plugin needs a new manifest.

The host then **lifts** it: `services/ingest.py` reads the first non-empty
`payload["source_name"]` from a successful run and writes it to the source's `stated_name`
in the same run, beside the state it already persists. A plugin never writes a table; the
host owns the row. A run with no items simply learns nothing, which is correct — the next
fetch that lists a title refreshes it.

### 3. Storage: two columns on the source, both user-scoped

```sql
ALTER TABLE sources
  ADD COLUMN stated_name   TEXT,   -- the publisher's own words, as of the last fetch
  ADD COLUMN display_alias TEXT;   -- the reader's name for this source; NULL = not set
ALTER TABLE sources
  ADD CONSTRAINT sources_stated_name_nonempty
    CHECK (stated_name IS NULL OR btrim(stated_name) <> ''),
  ADD CONSTRAINT sources_display_alias_len
    CHECK (display_alias IS NULL OR (btrim(display_alias) <> '' AND length(display_alias) <= 60));
```

Both ride `sources`, so both are user-scoped by construction and every repository query
already takes `user_id` (`repositories/sources.py:1-6`). `sources.name` stays, unchanged, as
the **internal locator**: it is the title-trimming outlet (`facts/build.py:81`), the frozen
label's provenance, and log material — and it is never printed again.

The column is `display_alias`, not `alias`, because `profile_sources.alias` is already a
per-paper routing **slug** (`docs/schema.md:301-312`). Two columns named `alias` with two
meanings is a trap; the API keeps `alias` for the slug and adds `display_name`.

`SourceOut` gains `display_name: str | null`, `name_kind: NameKind` and
`stated_name: str | null` (the panel's provenance line needs the third). `name` keeps its
meaning for one release and is removed when no surface reads it.

### 4. The API: set, reset, 404

- `PUT /v1/sources/{source_id}/name`, body `{"name": string | null}` — a non-empty name of at
  most 60 characters sets `display_alias`; `null` resets it (the brief's "Reset"; one route,
  one shape). It returns the updated `SourceOut`, so the panel repaints from the server's
  answer and not from its own guess. 422 for empty, whitespace-only or over-long names.
- Another user's source is a **404, not a 403**: the repository's `get` is scoped
  (`repositories/sources.py`, `NotFoundError`), as `docs/auth-and-api.md` §3 requires.
- `openapi.json` and the generated client change (`doc_triggers` tier **auto**).

### 5. The settings-v5 source panel, exactly as the owner chose

The panel is `docs/mockups/curated-edition/settings-v5.html:892-910` (the desktop side
panel) and `:913-927` (the phone sheet). Today its title is the label (`${S.name[i]}`).

- The panel's **title is the name, and it is editable in place**. It holds the resolver's
  answer, selected on focus, saved on Enter or blur. One place edits a name; the paper, the
  Library and the reader are read-only.
- A **provenance line** sits under it, in the panel's existing `sub` line style:
  - kind `stated` — `From the feed's title`
  - kind `alias` — `Your name · feed says <the feed's title>` (when the source stated one),
    else `Your name`
  - kind `domain` — `From the address`
  - kind `omitted` — no provenance line
- **Reset** appears only when kind is `alias`, and returns the name to the stated name, or to
  the literal domain when the source states nothing.
- An empty name is refused at the field, not sent: the resolver needs a value or `NULL`.

### 6. `source_name_kind` gains `alias`

`ItemFacts.source_name_kind` is `Literal["stated", "domain", "omitted"]`
(`curated/contracts/facts.py:300-303`) and becomes
`Literal["alias", "stated", "domain", "omitted"]`. This is a contracts shape change, so
ADR-0088's rule applies: the curated `SCHEMA_VERSION` rises and ADR-0088 amendment 10 §8
records it. Two consumers already behave correctly and need only a case: the flow's
`printed_source_name` (`flow/source_lines.py:26`) tests `!= "omitted"`, and the editor's read
buckets the kind (`curated/probes/editors_read.py:88-104`: anything not `stated` or `domain`
is a label, so an alias is not mistaken for a slug). The tests that state the closed set
extend: `backend/tests/test_{facts_subeditor,curated_clean_names,curated_ledger_source_lines,curated_desk_flow,edition_source_name,curated_editors_read}.py`.

### 7. Rollout

1. **Backfill once, from what is already stored.** The migration lifts
   `stated_name` from the newest stored version of each source whose
   `payload->>'source_name'` is non-empty. Nothing is derived from `sources.name`, and no
   domain is ever prettified — a source that states nothing keeps `stated_name` NULL and
   prints its literal domain.
2. **Refresh at every fetch.** From the first run after the upgrade, ingest lifts the title
   the plugin reports (§2). A source whose feed title changes follows it; a source that stops
   stating a title keeps the last one it stated (the column is only written when a title is
   present).
3. **A source with no alias and no stated name prints its literal domain** until either one
   exists. That is the order working, not a regression.
4. **Old editions keep the name they printed.** `editions` and `item_versions` are
   immutable; a rename applies to editions composed after it. Resolving at read time would
   rewrite history and break that invariant.

### The seams this crosses, and who must review

| path | doc trigger tier | why |
|---|---|---|
| `backend/app/plugins/`, `backend/app/fetch/` | **gated** | the plugin boundary and an SDK contract change (SDK 1.6.0); a human merges the ADR with the code |
| `backend/migrations/`, `backend/app/repositories/`, `docs/schema.md` | **gated** | schema change and row scoping |
| `backend/app/api/`, `openapi.json` | **gated** (api) + **auto** (openapi) | a public route; the client is regenerated by CI |
| `backend/app/curated/` | **gated** | a contracts shape change: raise the schema version, amend ADR-0088 |
| `backend/app/core/sources/` | no rule | not a reserved seam; `docs/extension-seams.md` §1–§3 lists neither names nor sources |
| `frontend/src/` | no rule | no `doc_triggers` path; `make check-sizes` still applies |
| `docs/` | **gated** | this document |

**No `spec`-tier path is touched** (`backend/app/features/`, `backend/app/decision/`): this is
not a reserved seam, and no `docs/extension-seams.md` row changes. Every gated row above
needs the owner or a human reviewer at merge time, as `AGENTS.md` states.

## Consequences

### Positive

- One name per source, in the paper, the Library, the reader and search, from one function.
- The owner's label stops appearing where a publisher belongs; 522 of 773 corpus items stop
  printing a domain once their feed's title is backfilled.
- The stated name survives a re-fetch, a payload rebuild and a re-version — the failure the
  refetched corpus shows (773/773 without `payload.source_name`).
- The reader can fix a bad name in one place, and the panel says where the name came from.

### Negative

- One more column pair on `sources`, and one more writer in ingest.
- An alias can be a name that also appears in a body, so the chrome rules must not consume it
  (named in §1); the guard is a test, not a convention.
- Every curated plan changes for a source with an alias: `source_name_kind` gains a value and
  the printed line changes, so baselines and the judge's name check rebaseline once.
- A title learned at fetch time is as good as the feed's metadata; a feed that states a
  marketing name gets a marketing name printed, unless the reader renames it.
- Two name columns and one label on one row ask a reader of the code to know which is which;
  the docstring on `sources.name` must say "never printed".

### Neutral

- The resolver is a pure function with no state: it is testable from a table of cases.
- `SourceOut.name` survives one release as a migration bridge; removing it is a separate
  change.

## Alternatives considered

- **A per-paper alias (`profile_sources.alias` as the display name).** Rejected by the owner
  on 22 November 2026: a source has one name account-wide, and one source can serve several
  papers. `profile_sources.alias` stays a routing slug and never prints.
- **Prettifying a domain** (`theverge.com` → "The Verge"). Rejected by the owner: it guesses
  words nobody stated. The resolver prints the literal host.
- **Keeping the stated name only in `payload.source_name`.** Rejected: it is per item, it is
  lost on every payload rebuild (773/773 in the refetched corpus), and no reader could see it
  before an edition printed.
- **Widening `FetchResult` to a `FetchedSource{items, stated_name}` record.** Rejected for
  now: it changes the signature of every installed plugin and every host call site to carry
  one string that the payload already carries, and a run that returns no items still has
  nothing to report. The payload key plus the host's lift costs no type change
  (`docs/extension-seams.md`: do not build an interface for an ordinary change).
- **A `sources` side table for names.** Rejected: two columns on an existing user-scoped row
  beat a join, and no retention rule applies to `sources`.
- **Resolving the name at read time for old editions.** Rejected: it rewrites an immutable
  edition's printed furniture.
- **A new `FetchContext` member (`ctx.title`).** Rejected: `test_plugins_sdk.py` guards the
  member set on purpose, and the payload channel already exists.

## References

- ADR-0088 amendment 10 §8, the owner's decisions (22 November 2026)
- `harness-local/agent-workflow/evidence/r11-clean/{mining.md,diff.md}`
- `docs/mockups/curated-edition/settings-v5.html`, shots under
  `harness-local/review/shots/settings-v5/` (`desktop-source-panel.png`, `source-sheet.png`)
- `TASK-DK0459` (the implementation), `TASK-DK0450` (the rule this moves out of facts)
