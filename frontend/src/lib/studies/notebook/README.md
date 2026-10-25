# Reader → notebook: Svelte interaction study

An isolated, fictional-data UI study, not a production notebook. User-authorised
scope and verification live in `harness/tasks/active/TASK-DK0061-svelte-reader-notebook-navigation.md`.

## Open

From the repository root:

```sh
cd frontend
npm ci
npm run dev -- --host 127.0.0.1 --port 5191
```

Visit **http://127.0.0.1:5191/studies/notebook**. No API or account is required.
The server loader returns 404 outside development; preview/production intentionally
cannot display the study. The sample reading surface is the real `ArticleReader`.
Its optional header-actions snippet and back label have unchanged production defaults.
The side reference document is study-owned, not a second modal reader.

## Try one journey

1. Highlight a passage with selection tools, or focus a paragraph and press H.
   Add a short comment through the real reader's Notes controls.
2. Choose Write. The source note starts as a draft, not a saved library entry.
3. Browse or search all notes, including thoughts from other articles. Open a
   note beside the draft; use Write in this note only to change editing targets.
4. Filter highlights/comments and keep material for reference. Inspect a passage
   or the full sample source without leaving the writing workspace.
5. Type `[[walk` to find a note; choose a result or use arrows/Enter. New note
   titles reject cosmetic duplicates and offer resuming an existing note.
6. Save adds the source note to the sample library. A note saved from that source
   also makes its source index available. Drafts remain resumable and searchable,
   even if a newly named draft is still empty.
7. Open the sample subject map; follow or hover over links inside its note body.
   Library entries never trigger automatic hover previews.

Library and references can collapse. On narrow screens the library is a drawer;
references open below writing, initially closed to leave enough space for editing.

## Explicit limits

- Browser-local fixture storage only, under `tdt-study-notebook-v1`. No account
  storage, production annotation writes or notebook API. Failed writes show a
  warning and do not falsely add a saved library entry. Corrupt stored data is
  preserved rather than automatically overwritten. Multi-tab conflict resolution
  is not implemented; don't use this study for irreplaceable work.
- A native Markdown **source** field, not the final Live Preview editor. The
  study-only escaped renderer handles fixture paragraphs, headings, lists,
  blockquotes, callouts and wiki links, not the full Markdown specification.
- Source-derived related notes and one authored MOC illustrate organisation.
  Editable query blocks and customisable export templates are not implemented.
- Download exports the current note with basic YAML properties. It is not a
  linked-vault export; target notes are not bundled and fixture source names are
  not real article URLs.
- Firefox, real touch/IME and screen-reader checks remain manual. Chromium and
  WebKit results are not Firefox evidence. No motion quality claim is made.

## Repeatable checks

```sh
cd frontend
npm run check
npm run test:unit -- --run
npx playwright test --config=playwright.study.config.ts
npm run build
```

The study's `.study.ts` browser tests have a separate development-server config;
normal production-preview e2e discovery does not select them. A first cold request
can show SSR controls before hydration, so study-only reader actions stay disabled
until their handlers are attached.
