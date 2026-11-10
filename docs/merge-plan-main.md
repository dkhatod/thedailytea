# Merge plan: `origin/main` → this branch (revision 2026-11-10)

Not a decision to merge now. This is the map, so the merge is a task rather than a surprise.

## What is coming

```
origin/main  209392d   (8 commits ahead of the merge base)
  anilist   plugins/anilist/   __init__.py 539 lines + config.schema.json + plugin.toml   (ADR-0045)
  youtube   plugins/youtube/   __init__.py 709 lines + config.schema.json + plugin.toml   (ADR-0046)
  + backend/app/core/sources, services/sources.py, api/v1/sources.py, docs/plugins.md,
    4 test files, and 9 frontend files (sources.ts, sourceActions.ts, SourceSetupCard,
    SourceManager, add-menu e2e)
  32 files, about 3,970 lines added
this branch  292 commits ahead of the merge base, including the plugin/source rework
```

## The good news, measured first

The two new plugins were written against the **legacy SDK surface**, and I checked what they actually
use rather than assuming the worst:

| what they touch | in our SDK 1.5.0? |
|---|---|
| `ctx.http.get/post/head` | **yes** |
| `ctx.now()` | **yes** |
| `from app.plugins.sdk import FetchResult, Item, TypedFailure` | **yes** |
| `ctx.state` | **yes** — ours is `dict[str, object]`; theirs does not use it at all |

So this is **not a port**. Both plugins should run on the reworked SDK unchanged, and the proof is
`backend/tests/test_plugin_anilist.py` and `test_plugin_youtube.py` passing after the merge.

What our branch changed in the SDK is **additive**: `1.3.0 → 1.5.0`, the `refused` failure kind, `scrape`
on `FetchContext`, `ScrapeField` (ADR-0069). Their `sdk: ">=1.0,<2.0"` in `plugin.toml` already admits it.

## The conflict surface

Files **both** sides changed — these are the real work:

```
backend/app/api/v1/sources.py            ours +531/-13   theirs also changed
backend/app/services/sources.py          ours +155/-...   theirs also changed
backend/app/core/sources/__init__.py     ours +3
backend/tests/test_plugins_host.py
backend/tests/test_source_plugin_add_db.py
backend/tests/test_main.py
docs/plugins.md
frontend/src/lib/paper/sources.ts        (and sources.test.ts)
frontend/src/lib/paper/SourceManager.svelte
frontend/src/lib/server/sourceActions.ts
frontend/src/lib/settings/SourceSetupCard.svelte  (and setup-card.render.test.ts)
frontend/src/routes/sources/add-menu.e2e.ts
```

## How to resolve, in one rule

**This branch owns the convention; main's call sites adapt to it.** Their two plugin *bodies* are kept
whole — they are the content of the merge. Their *registrations* and anything that speaks the old source
convention is rewritten to the reworked one, not the reverse. Never "take ours" on a file where theirs adds
a source: take their behaviour, express it in our convention.

Order of operations, when the time comes:

1. **Merge `origin/main` into this branch** (do not rebase 292 commits onto main).
2. Resolve the three backend source files first, then `docs/plugins.md`, then the frontend set.
3. Adapt the two plugins' registration only; keep `__init__.py` bodies byte-identical where possible, and
   say where they are not.
4. Run, in this order: the two plugin test files, `test_plugins_host`, `test_plugins_manifest`,
   `test_plugins_sdk`, `test_sources_rules`, `test_source_plugin_add_db`, then `make verify-fast`, then
   `make verify-full` (the add-menu e2e is part of it).
5. Add a **parity test**: each new plugin produces its items through the reworked host and its items reach
   the composition ledger. A plugin that loads but never composes is the failure this branch exists to
   prevent.

## The invariant to re-check on their code

**Repo scoping.** Every repository query takes `user_id`. `services/sources.py` on main references
`user_id` 27 times, which suggests they followed it — but the merge is the moment to assert it rather than
trust the count, with the existing cross-user tests plus one new case for each new source type.

## Sequencing

- **After** the current four refactors land (intent, reader, harness, release/recovery) — merging into a
  tree with four agents in it is how we lose a day.
- **Before** the complete-edition experiment, because two new source types (video, list) are exactly the
  material that tests whether the composer generalises beyond articles.
- The edition experiment then gets a fourth snapshot: a YouTube day or an AniList list day, frozen.

## Not decided here

Whether the two new sources get plugged into the composed paper immediately or only after the edition
experiment shows the composer can carry a non-article source. That is an owner call, and it belongs with
the edition brief rather than this map.
