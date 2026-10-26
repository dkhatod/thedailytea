# Reading-led notebook — coherent interaction proposal

**Status:** design rationale for the user-directed Svelte iteration, not a production specification.
**Task:** TASK-DK0061. **Canonical study:** `/studies/notebook`.
**Current implementation and limits:** `frontend/src/lib/studies/notebook/README.md`.

The user redirected implementation into the existing demo, not a separate HTML
companion or another proposal-approval step. The recommendations below remain
design intent where the current README explicitly lists a study limitation.

## Intent

Turn reading into personal writing without losing the original material or the
writer’s place. Regular writing produces a history, but the product is not a daily
journal: no required daily entries, calendar, streaks or journal subsystem.

The Svelte study joins two-source annotation/reference recovery to clearer
navigation, a real editable Live Preview and local discovery. It is not a
production notebook or a realistic-corpus performance qualification. Earlier
standalone proposal markup was moved to personal scratch; review the Svelte UI.

## Confirmed requirements versus recommendations

Confirmed by the user:

- Highlight and Comment have different meanings and article indicators. Comments
  are not long-form notes. A clickable dashed underline is a candidate treatment.
- Remove confusing overlap between Notebook, Back to notebook, Library and Write.
- Notebook resumes the last note edited for that article.
- Explicit New note creates a recoverable, autosaved Untitled library entry at
  once. Titles are editable. Opening an article creates no note.
- Attaching an article also creates no source note. Source-note creation is an
  explicit writing action.
- Read/Write toggles the same note, with a changing icon. Write initially uses
  Live Preview, with Markdown source available inside Write.
- Properties are editable/customisable, with source/MOC classification and
  Obsidian as a reference. Source discovery must handle duplicate titles and a
  library of 10,000 notes, rather than exhaustive dropdown lists.
- Removing a source preserves kept material, written quotations and original
  article annotations. References and discovery do not silently replace writing.
- Eventual Obsidian synchronisation matters, but its protocol is not selected.

Builder recommendations to review, not additional user decisions:

- Warm paper/serif writing surface; quiet system-font chrome, consistent with the
  current study. A date-grouped library inspired by Apple Notes.
- One Sources field accepts distinguishable article links and source-note links.
  Articles and notebook documents retain different stable identities.
- Allow duplicate note titles, not just duplicate article titles. Disambiguate
  using context; never use a title as permanent identity. This supersedes the
  study’s duplicate-title rejection if approved.
- Property names have consistent types across the notebook; type changes require
  impact/conversion preview. Classification values are extensible, not an enum.
- Library rows open a reference preview; explicit Edit this note changes the main
  editing target. This preserves the previously agreed browse-without-replacing
  behaviour, rather than silently copying Apple Notes’ row-selection behaviour.

## One complete journey

### 1. Read an article and respond to a passage

The article header offers one **Notebook** entry. Library and note-editing modes
are not competing destinations in that header.

- Highlight: background emphasis.
- Comment: independently clickable dashed underline; no forced background.
- Both: background and underline together. Overlapping comments open a list.
- Activating the comment indicator opens an anchored comment/quote panel in the
  reader. It does not navigate to a notebook document.
- The panel uses **Comments**, **Add comment**, and compact pencil/trash icons
  with tooltips and accessible names. Deletion offers Undo. Text selection still
  invokes annotation tools, not navigation; keyboard/touch must have equivalents.
- Annotation indicators never imply a link to a long-form notebook note.

Notebook resumes that article’s last edited note. If none exists, show the
notebook with an explicit **Create source note** action and existing-note search;
entering the workspace alone does not manufacture an empty document. Creating a
source note makes an autosaved Untitled note, adds the article relation and
suggests `type: source`. A normal New note has no required source.

### 2. Write without managing a draft/save distinction

The note exists from explicit creation. There is no Save note / promote-to-library
step. Show Saving, Saved in this browser (study), or Couldn’t save; preserve work
in memory after failure and expose retry/export. Never imply account persistence.

The title is editable inline. Enter/blur commits a non-empty title; Escape restores
it. An empty title becomes Untitled, not document deletion. Renaming preserves
identity, linked references, source associations and recovery state.

The centre note has one Read/Write action icon:

- While writing, a book action is labelled **Read note**.
- While reading, a pencil action is labelled **Edit note**.
- Within Write, a small code action reveals Live Preview / Markdown source.
- Live Preview is the initial writing style; remember a deliberate source-mode
  choice on return. The active style is not a separate navigation destination.

Mode changes keep content, logical caret/scroll position and undo history. Live
Preview is genuinely editable with rendered formatting, not a read-only preview
placed beside a raw textarea. The companion only illustrates this: its small
contenteditable renderer is not the editor to promote into the product. Final
editor technology remains a builder spike/decision, not a selected dependency.

### 3. Find notes while retaining the current writing target

Library is the left-pane toggle within Notebook. It is not another workspace.
Desktop: date-grouped list, title, short preview, kind/source context. Default to
last-edited groups Today, Yesterday, Previous 7 days, Older, with real dates in
older groups/tooltips. Search replaces grouping with relevance-ordered results.
An optional user `date` property does not rewrite actual created/modified times.

Selecting a library result opens its formatted reference preview on the right.
The preview offers **Edit this note**; only that deliberate action changes the
centre note. Hover previews belong to links in note bodies, not every library row.
Back/close on a reference returns to material browsing, not a different centre
note. Main note, caret and library query remain stable throughout browsing.

Search has one underlying query. Clickable filters and typed operators express
the same constraints; visible chips explain scope. Plain text must work alone.
The proposed first subset is text, `title:`, `tag:`, `[property]` existence and
`[property:value]` matching, with quoted values and clear invalid-query feedback.
`file:`/`path:` wait for genuine file/folder semantics; `line:`/`section:` need a
separate matching/indexing design. Do not claim Obsidian search compatibility
from a small subset. Suggestions and help disclose supported syntax.

The source picker is a searchable relationship field, not a select over the
whole library. Show three initial matches, an honest result count and **Show all
results**. Expanded results are bounded/paged, keyboard navigable and retain the
query. Type badges, article publication/date and source-note origin/modified date
disambiguate names; inspecting a result does not attach it.

### 4. Edit properties and attach material

Properties is collapsible and editable in Write, compact in Read. Rows have a
name, type affordance and inline value. Add property autocompletes existing names
or creates a new name. Initial types: text, list, number, checkbox, date, datetime,
tags and note/article relationship lists. Do not require metadata before writing.

`type` is an ordinary text classification with suggestions such as source, moc
and note; users may choose other values. A label is not the authority for whether
a document has an original article. Actual source relations own that capability.
Stable internal IDs/created times are not user-editable classification fields.

A property name’s type is consistent within a notebook. Changing it previews the
number of affected notes and conversion failures. No silent truncation, deletion
or lossy global conversion. Safe cancellation is required. Renaming a property
must distinguish “this note’s key” from a global rename; global schema editing is
not a one-click side effect of editing a value. The companion only edits fixture
rows; global conversions are described, not simulated as real operations.

**Proposed dual-source behaviour:** an article link brings original captures;
a source-note link brings that document plus its related original article when
one exists. Group by stable article identity, without repeating its captures.
Keep note contents as separate documents. If two source notes refer to one
article, both remain independently inspectable.

Removing a link removes that contribution, not the original article/document.
An article can remain available through another attached source note: show that
remaining relationship rather than making the material appear inexplicably stuck.
Removing the last relationship to an article removes only unkept browsing items.
Kept quotes/comments remain labelled with their origin and reader access; quoted
text in the main document stays untouched. Unkeep is not Delete annotation.
These dual-source removal semantics are a recommendation requiring review.

References is now **Marks**: every annotation from this note's own attached
sources, grouped per article, each group collapsible, with the article title as
the control that opens it beside the writing. There is no separate “Open in
reader” button; the title and the quote already lead there. Aggregate counts
state the truth once — `N marks · M with comments` — because a comment is an
attribute of a mark, so the second number is a subset, never a term in a sum.
The filter is a single **All marks / With comments / Without comments** choice,
not three addable totals.

**Keep** pins a mark to the top of the margin for this note. **Set aside** sinks
it into a collapsed, dimmed group at the bottom of its article. Both are per-note
opinions about a shared annotation: a mark lives in at most one of the two lists,
and neither changes another note. Keep and Quote remain different actions.
Comment cards always show their quoted passage.

Touching or overlapping ranges **merge into one mark**, as a paper marker would.
The earlier comment survives and a later one is appended, never discarded.
Selecting text inside an existing mark opens that mark instead of creating a
near-duplicate.

### 5. Inspect a source and return

Open article enters the real full reader. When entered from Notebook, the sole
return action is **Back to notebook**; do not add another black Write button or
Library destination there. An article opened from the paper instead retains
Back to paper and the one Notebook entry.

Return restores the centre note, writing style, caret, reference query/filters,
pane sizes and that article’s independent reading position. Missing/deleted
capture IDs clear the inspector; never substitute another article as a fallback.
Focus returns to the invoking control or useful editor/heading/library fallback.

## Layout and accessibility

**One spatial contract, and the margin is the innovation surface.**

```
[rail]  [ library ]  [ writing ]  [ margin ]
 46px    navigation    ⌘E mode      Marks | Article | Links
```

- The rail names the panels. A toggle is `aria-pressed`, not a route: the earlier
  “Library” and “References” bar buttons read as navigation and duplicated the
  panels they opened.
- Left is navigation, right is context. One margin carries three content kinds
  rather than three destinations: marks, the article, and links.
- The article inside the margin makes “beside your writing” literal. Highlighting
  and commenting happen there; **Open in full reader** pops the same article out
  to the route reader for long reading.
- Below 900px the margin becomes a full-pane overlay with its own back control
  rather than squeezing the writing column.
- Density is a two-state control (comfortable/compact) in **View**, not a
  per-note setting. Theme and mark intensity live there too.

Marks are quiet by default: an underline at rest, the tint returning on hover,
focus or an open comment. Quiet/Balanced/Visible is a reader choice because the
alternative is deciding for every reader how loud their own annotations are.
Comment bodies never enter the body text.

Every control remains reachable by keyboard: tabs are a real `tablist`, group
toggles and disclosures expose `aria-expanded`, chips are removable buttons with
names, and panel toggles return focus to themselves when closed.

Desktop keeps library / centre note / references distinct. The reference divider
is resizable with pointer and keyboard controls, bounded to preserve writable
space. Closing a pane retains its size and query. On narrow screens, only one
auxiliary pane is shown at once, with an explicit close/return; avoid squeezing
writing between two overlays or forcing half a screen of properties on startup.

No hover-only controls, colour-only distinctions or tiny icon hit targets. Visible
focus, Escape/return, picker arrow-key behaviour, reduced motion, and sensible
focus after row removal are acceptance criteria. No animation is required by this
design. Chromium/WebKit evidence is not Firefox evidence; manual Firefox, touch,
IME and assistive-technology checks remain necessary.

## Identity, portability and scale boundaries

- Article IDs, note IDs and annotation IDs are separate. Titles may duplicate or
  change without moving an association. Unknown/ambiguous legacy title links
  remain unresolved with a repair choice; never guess the first matching title.
- The Svelte study needs compatible migration from title-valued Sources before
  this relationship model lands. Preserve current bodies, kept references and
  stable note IDs; do not require users to wipe browser storage.
- Obsidian note relationships should have a portable note-link representation;
  article relationships need URLs/provenance, not app-only IDs. Do not create
  empty wrapper notes only for export. Exact filenames, round-trip encoding,
  conflict handling and sync transport are deliberately not selected here.
- The later study must exercise 10,000 realistic generated documents, repeated
  titles and mixed properties. Record query latency and result/DOM bounds on
  stated hardware. The small visual companion proves none of that performance.
- Production search needs indexed/incremental retrieval and bounded rendering;
  no new backend, database schema, hosted search dependency or API is authorised
  by this proposal. Those changes require their own reviewed design/seam checks.

## Independent evidence for a later implementation

Use the existing unit/browser harness and actual Svelte compiler. Verify the full
article → comment → explicit note creation → Live Preview → Read → source mode →
source inspection → return journey. Also verify duplicate-title resolution,
zero-source notes, user-defined properties, failed saves, rename/link safety,
kept material after last-source removal, compatible stored-study migration,
keyboard-only use and a fresh narrow viewport. Separately measure the 10,000-note
case; do not infer scalability from functional fixture checks.

Keep production routes and backend unchanged for the visual-study iteration.
Run the repository gates before formal review. Current full/fast gates remain
blocked by older ignored Python scratch probes; a documentation/mockup review does
not remove that blocker or make the existing implementation production-ready.

## Open review calls

Review the coherent journey rather than approving each individual button:

1. One Sources field supporting both articles and source notes, including the
   explicit remaining-link behaviour on removal.
2. Duplicate note titles allowed with stable identity/context, rather than the
   current study’s duplicate-title rejection.
3. The proposed initial search subset and the boundary between this UI study and
   production indexed search.

These remain production/relation-model review calls, not blockers on the
user-authorised reversible demo. The study allows duplicate note titles and a
bounded local search subset; dual article/source-note relationships remain
unimplemented. Its alpha editor dependency is a study choice, not production
adoption. Use the canonical README to distinguish implemented behaviour from
recommendations in this document.
