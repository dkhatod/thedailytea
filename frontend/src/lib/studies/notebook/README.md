# Reading-led notebook: Svelte interaction study

A development-only, fictional-data study, not a production notes system. This
Svelte demo is the canonical UI. Earlier design rationale lives in
`docs/archive/reading-notebook-design-2026-10.md`; this README owns the current interaction
contract. Scope and evidence are recorded in
`harness/tasks/active/TASK-DK0061-svelte-reader-notebook-navigation.md` (retired with `harness/tasks/`; recoverable from git history).

## Open

```sh
cd frontend
npm ci
npm run dev -- --host 127.0.0.1 --port 5191
```

Visit **http://127.0.0.1:5191/studies/notebook**. No account is required.
The loader returns 404 outside development. The article surface is the real
`ArticleReader`; its opt-in study presentation leaves production defaults intact.
Only fictional material belongs here. Browser storage is not a backup.

## Layout contract

- **Left is navigation.** The library opens notes for writing. Its always-visible
  margin action opens a note as a reference instead. Ctrl/⌘-click on a library
  row also previews it. Ordinary opening stays ordinary opening.
- **The centre is your writing.** The note bar holds history, open-note tabs,
  New note and reading/Markdown controls. Top-bar panel toggles report pressed
  state; they are not routes. There is no separate navigation rail.
- **Right is context.** The margin has **Comments**, **Sources** and **Links**.
  Comments contains responses to passages, not highlight-only passages. Sources
  retains the article and all its highlights. Links finds incoming links and
  notes built from the same reading.
- **Note references have their own header.** A preview is not a kind of comment.
  Following a reference's links stays in the margin. Back retraces that browsing,
  then returns to the previous margin tab and focuses it. **Edit this note** is
  the deliberate action that changes the central writing target. Links-panel
  rows also open references; modified body links open background note tabs.
- **Settings** holds theme, article-mark intensity, library density and vault-save
  behaviour. At 900px and below the margin overlays the writing; below 1280px
  the library is an overlay instead of consuming a document column. Fresh entry
  closes these overlays; opening one does not squeeze the writing.
  Covered controls are inert. Closing the margin returns focus to its toggle;
  the search shortcut replaces a narrow margin with the library.
- Margin tabs support Left/Right with wrap, Home/End, selected state and roving
  keyboard focus. The selected tab labels its panel.
- **Three palettes, one interaction model.** Paper is neutral daylight: soft
  off-white writing (`#f8f8f6`), lighter navigation (`#f4f4f1`), pearl context
  (`#ececea`) and lifted cards (`#fdfdfb`), with graphite ink and restrained
  ink-blue links/controls. Pinned cards keep the same neutral surface instead
  of the mockup's gold treatment. This revamp is scoped to Notebook; the
  standalone reader retains its existing light palette.
  Slate keeps its dark surfaces with readable headings, links and annotations.
  Sepia builds from the full reader's warm cream (`#f8efdb`), not neutral white
  and gray. Lighter library/chrome (`#f3e9d4`) recede beside writing; reference
  context (`#eee4d1`) has a clearer tonal boundary. Brighter cream comment cards
  (`#fcf3df`), normal and pinned alike, stand out with the reader's warm rules
  (`#d8c6a5`). Distinction comes from lightness rather than added yellow
  saturation. Walnut ink, oxblood links, type and layout stay unchanged. Comments
  use larger response text than quotation context. Quiet marks keep a restrained
  wash and a contrasting edge; Balanced and Visible increase the fill, not reduce
  text legibility. Selection toolbars use paired theme colors.

## Try one coherent journey

1. Read first. Select text or focus a paragraph and press H to highlight, N to
   comment. The reader's labelled notebook icon is the single **Notebook** entry.
   There is no sideways-scroll navigation gesture.
2. Enter Notebook. If this article has no writing yet, **New note** explicitly
   creates an immediately recoverable **Untitled** note with the article attached.
   Opening Notebook or attaching a source alone never creates a document.
3. Rename inline: the native title field wraps to its content. Enter confirms
   and focuses writing; Escape cancels. A new note from the library or note bar
   starts without a required source. Sources/Add source share a compact row.
4. Write in real **Live Preview**, the default. The `</>` toggle exposes Markdown
   source; the book switches to Read and the pencil returns to Write. These are
   presentations of one editor, not separate documents.
5. Use **Add source** beside the writing to find an article without opening the
   full Properties editor. Properties also offers Sources. An article-origin
   note keeps its Article fact but can attach more articles just like other notes.
6. Open **Comments**. Responses are grouped by article and groups collapse. Counts
   are comments only; there is no highlight/comment-type filter. A source-free
   note does not borrow annotations from unrelated reading.
7. **Pin for this note** moves a comment above the groups; **Unpin** puts it back.
   A pinned comment appears once. **Set aside** moves it to a collapsed group for
   that article. These arrangements belong to the current note, not the original
   article or another note. Pinned note references remain available too.
8. Open an article title or a comment's quote to read the source in the margin.
   **Sources** defaults to an attached article; removing the displayed attachment
   selects a remaining one. A deliberately inspected passage from a removed
   source says it is not attached and offers Add source. Bare highlights remain
   visible in this reader; they are not entries in the notebook's Comments list.
   Switching articles clears a pending selection/comment composer so it cannot
   save the previous article's passage against the newly selected article.
9. Pin a comment, remove its source, then reload: the pinned response and its
   source access remain. Stored older highlight-only pins are preserved but are
   not presented as notebook comments. Removing a source never edits your prose
   or deletes original article annotations.
10. Read an older note or a map from the library's margin action. Explore its
    links beside the current writing; Back retraces reference browsing. Normal
    library selection still opens a note in the centre.
11. Search with plain text, `title:`, `tag:`, `[property]` or `[property:value]`.
    Terms combine with AND. Focusing an empty search offers supported operators;
    `#` suggests tags. Unsupported or unclosed syntax reports an error.
12. Expand Properties for tags, optional classifications and typed values.
    Incompatible type changes are rejected rather than silently losing data.
    Properties is not a prerequisite for writing.
13. **Open in full reader** expands the article; **Back to notebook** restores
    writing and its caret. Resize the desktop margin with the divider or its
    focused Left/Right arrows.

## Persistence and explicit limits

- Browser fixture storage is `tdt-study-notebook-v1`; current payloads are v6.
  Earlier v1–v5 payloads are read compatibly. Failed browser writes keep in-tab
  work and show a warning; unreadable storage is not overwritten. Download stays
  available. There is no account storage or multi-tab conflict coordination.
- The development vault writer can also write Markdown files through `/api/vault`
  to the configured local vault. **Save to vault** is the explicit action; Settings
  chooses automatic or manual writing. This is not Obsidian sync or production
  notebook persistence. The fictional-data ribbon does not make vault writes inert.
  Routine footer feedback is explicitly **Last vault save succeeded**, with
  counts/timing in expandable details. It records the previous accepted request,
  not a promise that later edits reached the vault. Errors/conflicts stay visible;
  routine feedback does not move the top-bar navigation.
- The editor uses CodeMirror 6 and pinned alpha `codemirror-live-markdown`. That is
  a reversible study choice, not a production editor decision. Read/reference
  rendering supports a fixture subset, not complete Markdown. Remote Markdown
  images are not fetched; callouts render in Read, not Live Preview.
- Note completion currently inserts title-valued wiki links. Renames rewrite
  matching titles, but duplicate-title identity safety is not established. The
  older ID-based recovery assertions still fail; do not claim a durable linked
  vault or lossless duplicate-title completion.
- Properties/types are per-note. There is no global property schema, global
  conversion or reusable query-block system. Sources searches two fictional
  articles; source-note relationships, duplicate-article picker data and external
  importing are not implemented. Source associations remain title-valued.
- Discovery is a bounded local linear scan, not an indexed production search
  engine. Visible library results are capped at 50. The generated 10,000-note
  unit case does not qualify realistic-corpus/browser performance.
- Download includes note identity, body, title, source/tag lists, typed property
  records and available timestamps as JSON-compatible YAML. It is not a full
  notebook backup, linked-vault import/export or agreed synchronisation format.
- Reader inline Undo and keyboard commenting after hiding comments have existing
  failing browser cases. This refinement does not change the real reader's
  annotation controls or claim those gaps are fixed.
- No daily entries, calendar, streaks, passage-to-long-form-note markers or new
  collection subsystem. Firefox, physical touch, IME and assistive technology
  still require manual checks. Chromium/WebKit results are not Firefox evidence.

## Repeatable checks

```sh
cd frontend
npm run check
npm run test:unit -- --run
npx playwright test --config=playwright.study.config.ts notebook-refinement.study.ts notebook-polish.study.ts notebook-source-themes.study.ts
npx playwright test --config=playwright.study.config.ts
npm run build
```

The focused refinement checks and the broader historical study suite are separate
evidence: the former does not erase failures or parked cases in the latter.
Study checks use a development server and are not selected by normal production
preview e2e discovery. `make verify-full` is independently required before formal
review; older ignored Python scratch probes currently block it at Pyrefly.
