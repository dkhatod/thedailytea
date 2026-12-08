# ADR-0038: One authoring vocabulary, and a structured layout editor

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

| | |
|---|---|
| **Status** | Accepted |
| **Date** | 2026-11-01 |
| **Deciders** | Dhruv Khatod |
| **Related** | TASK-DK0075, TASK-DK0096, TASK-DK0098; ADR-0013; `docs/composer-extensibility.md` §2, §3 (E1, E2); `docs/composer-design.md` §3, §13; `docs/layout-and-rendering.md` §1–§4, §10; `docs/extension-seams.md` §3 |

## Context

Three descriptions of a layout disagree:

- `docs/layout-and-rendering.md` §1–§4: schema 2. Modules with a fixed
  position, a `span` 1–12, a 13-name `style` enum, and "the page must be full".
- `docs/composer-design.md` §3 and §13: schema 3. Sections → blocks, "no span,
  no style", selection nested under `selection`.
- The code (`arrange.blocks_of`, `services/compose.py`, `core/papers.py`):
  schema 3 with a block `style` that names a role (`lead`, `story`, `brief`,
  `rail`, `panel`) and flat section keys (`feed`, `types`, `window`, `rank`,
  `cap`, `repeat`, `empty`).

ADR-0013 proposed that `composer-design.md` supersede
`layout-and-rendering.md` §1–§4 and §9. It has stayed *Proposed* since, so the
amendment never happened.

No reader can change a layout. Every paper gets the `front_page` preset at
creation. There is no save path and no validator. Every planned reader control
(looks and width, spare-space settings, routing sources to sections) needs one.

## Decision

1. **`docs/composer-design.md` owns the authoring vocabulary.** §3 and §13 are
   corrected to the shape the code reads. The canonical write form is the one
   the preset writes: `feed: {aliases, tags, types}` on a section or in a
   block's `selection`. Readers stay tolerant of the older top-level `tags` and
   `types`. The optional block keys `look` and `width` are added (ADR-0039).
2. **`docs/layout-and-rendering.md`** keeps rendering, chrome, print,
   accessibility, customization and sharing. §1–§4 shrink to a pointer plus
   "schema 2 is a migration input only".
3. **`docs/extension-seams.md`** "Layout `style` values" is corrected: the
   closed sets are the block roles and the look names.
4. **A structured layout editor ships before any reader composer control**
   (TASK-DK0098). It saves through SvelteKit to an internal FastAPI `PUT`,
   scoped by `user_id`. Save-time validation refuses unknown keys and values,
   enforces the last-section-only dynamic rule and `EDITION_PAGES_MAX`. No raw
   JSON appears in the settings UI. A change applies to the next edition.

## Consequences

### Positive
- One document per fact; the docs match the code.
- One save path and one validator, built once, for every later setting.
- A reader can route sources to sections without learning tag syntax.

### Negative
- The editor is a sizeable frontend task before the first visible composer
  control.
- Readers keep accepting two selection shapes until old layouts are rewritten.

### Neutral
- Schema stays 3. No migration.
- ADR-0013's amendment of `layout-and-rendering.md` is carried out here.

## Alternatives considered

- **`layout-and-rendering.md` owns the vocabulary** (the DK0075 draft): it
  describes schema 2, which no code implements; moving schema 3 into it would
  rewrite two documents to land where `composer-design.md` already is.
- **JSON in the settings UI first:** fast to build, but not intuitive, and
  every later control would replace it.
- **Nested `selection` as canonical** (`composer-design.md` §13 today): the
  preset and the matcher use flat keys; changing them is churn without a
  reader benefit.

## References

- `docs/composer-extensibility.md` §2 (findings 1–3), §3 (E1, E2), §9
- Capture b75c22a0 (section matching by tag and type is broken)
