# Reading-led notebook: Svelte interaction study

A development-only, fictional-data study, not a production notes system. The
canonical UI is this Svelte demo, not a separate HTML mockup. Design rationale
and remaining production recommendations live in `docs/reading-notebook-design.md`;
implementation scope/evidence live in `harness/tasks/active/TASK-DK0061-svelte-reader-notebook-navigation.md`.

## Open

```sh
cd frontend
npm ci
npm run dev -- --host 127.0.0.1 --port 5191
```

Visit **http://127.0.0.1:5191/studies/notebook**. No API/account is required.
The loader returns 404 outside development. The article surface is the real
`ArticleReader`; its opt-in study presentation leaves production defaults intact.
Only fictional material belongs here: browser storage is not a backup.

## Layout contract

- A fixed **rail** names the panels: notes library, reference margin, new note.
  A panel toggle is pressed, not a route. There is no separate Library or
  References navigation button.
- **Left is navigation.** The library lists notes with a date on each card.
- **Right is context.** One margin with three tabs: **Marks** (annotations from
  the note's own sources), **Article** (the split reader), **Links** (incoming
  links and notes built from the same sources).
- **View** holds appearance only: theme (Paper/Sepia/Slate), mark intensity in
  the article (Quiet/Balanced/Visible) and note-list density
  (Comfortable/Compact). Each is remembered locally.
- Below 900px the margin takes the whole viewport and keeps its own back control.

## Try one coherent journey

1. Read first. Highlight with selection tools or focus a paragraph and press H.
   Press N for a comment. Marks are **quiet by default**: an underline at rest,
   the tint returns on hover or when its comment opens. Choose the intensity in
   **View** or in the reader's **Aa** panel. Deleting offers Undo, which restores
   the original mark identity and every note that kept it.
2. Mark the same sentence twice, or mark a range that overlaps an existing one:
   the ranges **merge into one mark**. The earlier comment survives and a second
   comment is appended, never discarded.
3. Choose **Notebook**, the reader's single notebook entry. If you have no writing
   about this article, choose **Start a source note**. Opening Notebook or
   attaching a source never silently creates a document.
4. Creation immediately saves a browser-local **Untitled** note. Rename inline;
   Enter confirms and focuses writing, Escape cancels. The rail's **New note**
   also creates an immediately recoverable Untitled entry.
5. Write in real **Live Preview**, the default. Markdown syntax reveals around the
   caret/selection. The `</>` control is a **toggle** between Live Preview and
   Markdown source, with `aria-pressed`; it is not a menu. The book icon switches
   to **Read**; the pencil returns to **Write**. Modes keep one editor instance
   and its undo state.
6. Search the library by plain text, `title:`, `tag:`, `[property]` or
   `[property:value]`; terms combine with AND. The **?** control lists the
   operators in plain language. Type `#` to see your subjects. Unsupported or
   unclosed syntax reports an error instead of inventing matches.
7. Type `[[walk` in your writing and select a note. Internal note IDs preserve links
   across renames and disambiguate duplicate-title completion. Legacy ambiguous
   title-only links stay unresolved rather than guessing a target.
8. Expand **Properties**. Tags and `list` values are **chips**: type, press Enter,
   remove with the chip's × or Backspace on an empty field. Type a `type` value
   such as `source` or `moc`. An incompatible type change is rejected rather than
   discarding a value. Attach **The long way home** by title or publication.
9. Open **Marks**. Marks are grouped per article and each group collapses. The
   header states the truth once: `N marks · M with comments` — a comment is an
   attribute of a mark, so the numbers are a set and a subset, never a sum.
   Filter with **All marks / With comments / Without comments**.
10. Click an article **title** to read it inside the margin, or click a quote to
    jump to its passage. Read, highlight and comment there without leaving your
    writing. **Open in full reader** pops the same article out to the route reader;
    **← Marks** returns to the list.
11. **Keep** pins a mark to the top of the margin for this note. **Set aside**
    sinks it into a collapsed, dimmed group at the bottom of its article. Both
    are per-note opinions about a shared mark, and a mark is only ever in one of
    the two lists.
12. Remove the walking source: its unkept browsing marks disappear, while kept
    quote/comment/reader access, written quotations and original article
    annotations remain unchanged. Choose **Back to notebook** from the full
    reader: writing, caret and independent article reading positions survive.
13. Resize the margin with its divider or focused Left/Right arrows.

## Persistence and explicit limits

- Browser-local fixture data under `tdt-study-notebook-v1`; new payloads are v4
  (adds the per-note set-aside list). Existing v1/v2/v3 work is read compatibly
  without a reset. Failed writes retain in-tab work and show a warning; unreadable
  data is not overwritten. Download remains available. No account storage, sync,
  multi-tab conflict handling, production annotation writes or notebook API.
- The editable study uses CodeMirror 6 and the pinned alpha
  `codemirror-live-markdown` package. This is a reversible study choice, not a
  production editor decision. Callouts are not rendered inside Live Preview; they
  render in Read mode only. No editor/CDN network requests are needed; remote
  Markdown images are deliberately not fetched. Read/reference rendering remains
  an escaped fixture subset: headings, paragraphs, lists, quotes, callouts, basic
  inline emphasis/code and wiki links, not full Markdown compatibility.
- Properties/types are per-note. No global property schema, global conversion,
  property-name registry/autocomplete or reusable query blocks. Chip entry covers
  `list` values; typed values stay validated by their native control.
- Sources searches the two fictional **articles** only. Source-note relationships,
  duplicate-article picker data and external importing are not implemented. Current
  article associations remain title-valued; annotations/reader state use source IDs.
- Discovery is a local linear scan, not Omnisearch, fuzzy/relevance ranking or an
  indexed production engine. A generated 10,000-note unit case checks filtering
  and logs timing; that is not realistic-corpus/browser scale qualification.
  Visible library results are bounded to 50. Broader search operators are rejected.
- Download includes the note ID, current body, title, source/tag lists, typed
  property records and available creation/update timestamps as JSON-compatible
  YAML. It is not a linked-vault export/import or agreed Obsidian synchronisation
  format. Kept arrangements/capture contents and target documents are not bundled
  and fixture source names are not real article URLs.
- No automatic daily entries, calendar, streaks, passage-to-long-form-note markers
  or bookmark/collection overhaul. Writing regularly can build a reading history
  without imposing a daily-journal model.
- Firefox, physical touch, IME and assistive-technology checks remain manual.
  Chromium/WebKit results are not Firefox evidence. No motion/usability claim.

## Repeatable checks

```sh
cd frontend
npm run check
npm run test:unit -- --run
npx playwright test --config=playwright.study.config.ts
npm run build
```

The `.study.ts` browser checks use a separate development-server configuration;
normal production-preview e2e discovery does not select them. Study navigation
waits for hydration so cold SSR controls cannot accept lost clicks. Repository
`make verify-full` remains independently required before formal review.
