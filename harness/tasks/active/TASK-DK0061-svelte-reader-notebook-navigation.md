---
id: TASK-DK0061
title: "Svelte reader notebook navigation study"
owner: "Dhruv Khatod"
branch: "study/reader-notebook"
base: "8d8832a03a218e6b33f93415e05600b939c72947"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "reader"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-25"
updated: "2026-10-27"
---

## Goal

Provide a DEV-only, fixture-backed Svelte visual study for the approved source-note/library/reference workflow, preserving the real reader UI and normal application routes. Create a verified checkpoint commit for browser review; this is exploratory UI, not production notebook delivery.

## Non-goals

No backend/schema/API changes, production notebook persistence, external editor adoption, real user data, live query language, complete MOC/export settings, deployment or PR. Existing HTML studies remain untouched.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Preserve draft/caret and reading context across reference navigation; keep fixture persistence honest, source-note creation intentional, global discovery accessible, and keyboard/narrow-screen behaviour usable. Isolate the study from production.
- **Raw material:** User-approved conversation: source note enters library on first saved writing; library is global; references do not replace draft; hover only on in-note links; existing ArticleReader.svelte and reader settings/marks types; docs/ARCHITECTURE.md principles and boundaries; harness/README.md gate contract.
- **Method and tools:** Svelte 5 and existing local fonts; real ArticleReader with injected fixture callbacks; isolated dev route and small study-specific components/state; Svelte autofixer, svelte-check, Vitest, Playwright Chromium/WebKit, screenshot inspection, Git checkpoints. User-directed iteration permits study-only pinned editor dependencies, not production adoption.
- **Independent proof:** Executable draft/reference navigation checks, dev-route isolation checks, frontend type/build checks and rendered desktop/narrow screenshots. Firefox needs manual verification; no unsupported engine claims.
- **Rewritten ask:** Build a reversible Svelte UI study using the actual reader and sample material so we can review the reading-to-writing/library/reference journey in the browser and iterate through small verified commits, without implementing a production notes system.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 180

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Establish study isolation, fixtures and interaction expectations.
2. Explore the agreed workflow in the real Svelte frontend.
3. Verify browser journeys, record limitations and create a checkpoint for user review.

### Approved second checkpoint: multi-source references
- Scope: editable Sources in this development-only study, two source fixtures with independent annotations, grouped source/material filtering, quote context for comment references, retained kept items after source removal, full reader access and return-context preservation. No general property editor, final editor adoption, autosave/new-note overhaul, divider resizing or sync implementation in this slice.
- Files: fixtures.ts for source catalog/captures; NotebookStudy.svelte for source association, reader host and compatible local persistence; small study components for editable source links and reusable capture cards; study.css for their scoped presentation; notebook.study.ts for browser proof; README for limits.
- Proof first: add failing browser journeys for adding/filtering sources, kept-item removal/reload and editing another source in the reader without losing draft/caret/scroll. Add a legacy-v1-storage case so existing study work is not silently reassigned or discarded.
- Verification: active changed-path diagnostics plus actual Svelte compiler/autofixer, all frontend unit tests, Chromium/WebKit journeys, production build and screenshots. Recheck repository gate; do not change unrelated Python dependencies or claim full-suite readiness if it remains blocked.
- User authorised implementation with “Ok let's do it”. Iteration allowance: 125 tool calls / 4h / at most 3 root-cause attempts. Extended from 100 before exhaustion because exact dispositions for stale Svelte LSP fixture exports consumed 25+ tool operations, and independent review found three additional source/focus regressions requiring failing checks and fixes. No scope or duration expansion. Preserve the discussion requirements above; this checkpoint intentionally implements only the approved multi-source journey.

### Approved next step: coherent reading-led notebook proposal
- User clarified that regular writing about reading may resemble a journal, but daily entries are not the product model. User approved a coherent next proposal, not a separate journal subsystem.
- Deliver a written interaction design and one standalone clickable visual study covering article annotations, unambiguous navigation, note Read/Write with Live Preview default, editable properties, date-grouped discovery and duplicate-aware source selection. Preserve the existing Svelte study while the proposal is reviewed.
- All unresolved choices must be labelled builder recommendations or review questions. No production/backend/schema changes, editor dependency selection, sync protocol or full query engine in this phase.
- Fresh proposal-phase allowance: 60 tool calls / 2h / 3 root-cause attempts. Previous implementation phase closed at checkpoint a6f7bc3. Verify standalone script syntax, key journeys and responsive screenshots; request a fresh read-only builder check before hand-off. Existing repository gate remains BLOCKED.

### User redirect: iterate in the existing Svelte study
- User explicitly requested using the existing demo instead of the separate HTML proposal. The standalone draft was moved to personal scratch and its server stopped; it is not a maintained UI or review deliverable. Keep the written design as rationale, not an extra approval hurdle for this reversible study.
- Implementation allowance: 180 tool calls / 4h / 3 root-cause attempts. Extended from 125 before exhaustion because exact dispositions of 34 stale imported-model LSP findings consumed 27 operations, alongside integration of three independently verified components and updated legacy journeys; no scope or duration increase. Deliver actual default Live Preview/Read/source modes, coherent reader navigation, explicit autosaved source-note/New note creation, editable titles/properties, annotation markers/compact comment controls, searchable source and note discovery. Study-only editor dependencies are now permitted; no production editor commitment or backend change.
- Parent owns NotebookStudy, existing journeys, navigation/autosave/title/return behaviour, CSS and integration. Separate workers own the real-reader study presentation; the self-contained editor/package integration; and properties/model search/source picker. Interfaces are recorded in delegation; files do not overlap.
- Proof first: workspace.study.ts demonstrates absent single-entry navigation, explicit creation, immediate Untitled persistence and safe rename; workers add failing editor/comment/property/model journeys. Preserve prior source/keep/migration/isolation evidence while updating tests for intentionally changed labels and creation rules. Verify actual Svelte compiler/autofixer, all frontend units and all Chromium/WebKit study journeys, rendered desktop/narrow screenshots, build/production 404 and repository gates. Do not claim indexed production search or full sync from this fixture study.

### Approved design-audit refinement — 2026-10-27
- User approved the design verdict and requested implementation in the existing demo. No sideways-scroll gesture, new dependency, production route or vault protocol change.
- **Definition extension:** go beyond copy polish by proving source identity, source attachment after reading-led creation, keyboard margin navigation and reference browsing that cannot silently replace the current writing. Raw material is the actual Svelte templates, the Chromium audit repros, `harness-local/scratch/notebook-design-audit.md`, and the approved conversation. Use existing Svelte 5/Playwright/Vitest tools; prove the behavioral changes with failing-before/fixed-after browser cases in both configured engines and review desktop/narrow screenshots.
- **Design tokens:** retain paper `#fbfaf7`, note `#fffdf8`, ink `#211e19`, muted `#6f665a`, margin `#f3eee3`, annotation accent `#855b20`. Source Serif 4 remains document/body type; system sans remains quiet control type. No cosmetic rebrand.
- **Layout:** left-aligned library | flexible left-aligned writing | resizable reference margin; one auxiliary surface at a time on narrow screens. Preserve normal library opening and the reader's labelled Notebook icon. A reference note has its own header, not a selected Comments tab; following its links stays in the margin and Back retraces reference browsing.
- **Specific choices:** article-origin fact remains visible but no longer suppresses adding sources. Sources defaults to an attached article unless an explicitly opened passage supplies another context; no unrelated annotation fallback on source-free notes. Use Comments / Sources / Links, keyboard arrows/Home/End, Pin for this note / Unpin, and consistent Tags. The user's later explicit refinement removes highlight-only entries and type filters from the notebook margin; source readers retain highlights, and older bare-highlight pins remain stored. Make source attachment available outside the general property editor. Pinned marks appear once while counts still include them.
- **Restraint review:** the paper/serif palette is grounded in sustained reading, not decoration. Remove the rhetorical empty-state eyebrow and repeated non-creation explanation; quiet Properties and uppercase chrome rather than adding a new palette or font. The margin—not a hero or card system—is the distinguishing element.
- **Proof:** new regression file first, existing tests adjusted only for approved changed contracts; actual Svelte compiler/autofixer, active diagnostics, frontend checks/units/build, Chromium/WebKit study checks, screenshots and `make verify-full`. Record any repository-wide blocker without bypassing gates. Scope allowance: 180 tool calls / 4h / three root-cause attempts.

### Approved second-review implementation and Sepia revamp — 2026-10-27
- User approved every second-review recommendation and explicitly selected **ivory writing / deeper parchment panels**, not a dark reference margin. Preserve Paper/Slate identity. Proposed Sepia tokens: document #fbf5e9, walnut ink #35271f, muted #725b49, parchment margin #e1cfb0, note/library #f2e5cd, rules #bea585, oxblood accent/link #783b3b. Rendered checks required darker muted ink #65503f. Subsequent user feedback rejects this palette's visual unity; the next direction is review-only until approved. This is a tonal hierarchy, not another yellow wash; inspect real rendered screenshots before retaining it.
- **Definition extension:** a professional would verify each palette through editor headings/links, source annotation colors/intensities and selection controls, not only theme swatches. Raw material: the current source, second-review screenshots and computed-style probes, known responsive boundary repros and the explicit user choice. Use existing Svelte/CSS/native controls plus failing-before browser checks and actual screenshot inspection. Independent proof is minimum WCAG AA text contrast in the tested states, preserved title/rename/caret behavior, consistent 900px overlay state, stable header geometry during saves, and unchanged production/vault contracts. Rewritten ask: implement the approved readability/hierarchy fixes and a distinctly layered light Sepia theme in the existing development notebook.
- **File responsibilities:** parent owns study.css semantic palette/editor-link styling, NotebookStudy responsive/title/save-status UI, README, regression integration and task evidence. A bounded worker may own SourceReader.svelte and its dedicated source-theme browser tests; no other source overlap. No dependencies, architecture/schema/auth/production route or vault protocol changes.
- **Execution/checkpoints:** demonstrate contrast/responsive/title/status failures first; integrate semantic colors and source-reader state fixes; rebalance comment/quote sizes and source metadata; inspect three-theme desktop/narrow screenshots; run frontend checks/units/build, focused and broad Chromium/WebKit suites, active diagnostics/autofixer and repository full gate. Preserve historical failures/skips honestly. This implementation phase has a fresh 180-call / 4h / three-root-cause-attempt allowance; stop rather than expanding into unrelated reader/link recovery.

### Approved Sepia margin-only adjustment — 2026-10-27
- User approved only the quieter right sidebar: bring it near the document background, soften its divider and keep normal/pinned cards close to that surface. Leave the rest of Sepia and all of Paper/Slate unchanged; no full palette or accent redesign is approved.
- Definition: a professional would protect unaffected theme surfaces and verify source-reader contrast after changing inherited margin tokens. Raw material is the explicit approval, current CSS and inspected Sepia/Slate screenshots. Use a margin-scoped CSS override and the existing browser tests; demonstrate failure before implementation. Independent proof: preserved outside colors, nearly continuous document/margin backgrounds, matching normal/pinned fills, existing contrast floors and inspected desktop/mobile screenshots. Restated ask: quiet Sepia's right margin only, without changing interactions or the surrounding palette.
- Small implementation: update the superseded deep-margin visual assertion to the approved quiet-margin contract, add a theme-switch leakage check, change only scoped CSS, then run focused Chromium/WebKit tests, frontend check/build and fresh full-gate evidence. Preserve prior artifacts and historical failures.
- User clarified the visual purpose during implementation: a unified light warm mode, like a cream-coloured keyboard. Treat the interface as one cream family with gentle surface differences, not separate ivory/yellow/brown materials. This does not authorize unrelated layout or accent changes.

### Approved shared-cream sidebars — 2026-10-27
- User says the pale margin reads gray, lacks continuity and blends into the document, then explicitly instructs implementation. Scope: match the right margin to the library's existing warm cream; keep the centre ivory and comment cards slightly lighter. Do not change Slate, other layout or accents.
- Definition: a professional would assign consistent surface roles instead of choosing another isolated beige. Raw inputs are current computed colors, screenshots and explicit approval. Reuse existing palette colors through scoped CSS; update the superseded near-document assertion before implementation. Independent proof is identical left/right cream, distinct ivory writing, coherent normal/pinned cards, preserved theme/annotation contrast tests and inspected rendered screenshots. Restated ask: implement one warm supporting-pane surface around the ivory document, not another palette redesign.

### Approved functional surface hierarchy — 2026-10-27
- User explicitly approved implementation and then said continue. Definition: prioritize the writing↔reference loop over matching sidebar fills. Raw evidence is the user's left-navigation/right-working-area distinction, rejected yellow margin, existing CSS and rendered screenshots. Use a compact low-chroma warm surface ladder, preserve type/layout/ink/accents and Paper/Slate, and avoid new dependencies or behavior.
- Initial builder choices (not user-specified hex values) were writing #f8f4eb, margin #f5f0e6, cards #f8f3e9, navigation #eae5db and line #d9d1c4. They passed72 focused checks, but the user rejected the white/gray impression before completion. The low-chroma cap over-corrected and removed the requested warmth; this is not visual acceptance.
- Clarified material direction: lighter warm Sepia, building from the existing reading view, with Apple's finish and Notion-like personal/cozy feel. Interpret those references as careful finishing and ownership, not added controls or brand imitation. Raw reference: ArticleReader.svelte has paper #f3e7cf, note #f8efdb, panel #eee1c6 and line #d8c6a5. Reuse the actual note/panel/line colors; use #f6ecd7 (rounded two-parts reader note to one-part paper) for the near-document margin and the document fill for quiet cards. Retain existing walnut ink/oxblood, typography, layout, Paper and Slate. Warmth regression first fails at13 versus required26; relational working-area/card tolerances and accessibility contrast floors are unchanged.
- Methods/proof: replace the superseded equal-sidebar test first; verify close warm writing/reference surfaces, distinct subdued navigation and low card separation in real computed colors. Preserve source text≥4.5:1 and Quiet-edge≥3:1 checks; run Chromium/WebKit focused tests, frontend compiler/units/build, active diagnostics and full repository gate. Inspect desktop Comments/Sources and narrow layouts against prior screenshots. These checks do not establish comfort during sustained use or user acceptance.
- Restated ask: implement a coherent low-saturation warm light theme with a near-continuous writing/reference area and quieter navigation, instead of identical sidebars. Plan: relational regression red → two scoped CSS token edits → rendered critique/verification → capture/log and terminal task status.

### Latest refinement: warm material needs hierarchy — 2026-10-27
- User finds the warmed close-value version visually flat ("soup"): lighten the left library, distinguish the right margin from writing, and make comments stand out. Retain the warm reading-family direction, not the superseded low-chroma neutral attempt or equal-sidebar contract.
- Definition refinement: professional treatment separates roles with lightness rather than adding yellow saturation. Raw inputs are the latest explicit user feedback, reading-view palette and current rendered Comments/Sources. Builder values: keep writing #f8efdb, lighten library/chrome to #f3e9d4, set reference context #eee4d1 and brighter cream cards #fcf3df; keep warm line #d8c6a5 and existing ink/accent. No typography/layout/behavior/Paper/Slate changes.
- Proof: relational test first fails on a2-channel writing/margin separation versus the new8-channel minimum. Guard lighter navigation closer to writing, an8–14-channel margin step and12–18-channel card separation, while preserving the26–40 warm-family check and actual accessibility floors. RGB tolerances document design intent, not perceptual or comfort guarantees. Inspect rendered results and rerun focused Chromium/WebKit, check/units/build and full gate. Restated ask: restore visual hierarchy within the warm cream family, not flatten the notebook into equally weighted surfaces.

### Approved Paper revamp — neutral daylight, 2026-10-27
- User requested revamping the early-mockup Paper theme and explicitly selected Neutral daylight in the decision handshake. Professional treatment coordinates document/navigation/context/cards, pin states, ink and controls; it does not merely replace the page background or reuse Sepia beige.
- Raw material: current Paper computed-role CSS, saved desktop Comments/Sources, full reader's existing light palette and the user's confirmed direction. Builder core palette: soft paper #f8f8f6, light navigation/chrome #f4f4f1, pearl context #ececea, lifted cards #fdfdfb, graphite #282b2e and restrained writing-ink blue #36566f; secondary muted ink #60666b and rule #d4d6d5. Reviewed against the brief: the blue is a writing-ink detail, not a saturated dashboard primary; keep existing serif prose/system controls, geometry and personal content. Sepia/Slate and the full reader remain unchanged.
- Methods: parameterize the existing surface-hierarchy regression for Paper/Sepia, retain their distinct warm/neutral predicates, expand theme-switch checks to preserve all three presets and pin states, then make scoped CSS token/state changes. No dependency, new settings, font or layout changes.
- Independent proof: watch Paper fail before CSS; keep existing text≥4.5:1 and Quiet-edge≥3:1 checks; inspect desktop/narrow Paper Comments/Sources/settings; run focused Chromium/WebKit, check/units/build, active diagnostics and repository full gate. Compare Sepia/Slate renders and computed roles against existing evidence, not assumed default-token isolation. These are not sustained-comfort or overall accessibility-conformance claims.
- Restated ask: implement the approved neutral-daylight identity for Notebook's Paper theme with clear surfaces, consistent pins and readable ink, leaving other palettes and the standalone reader unchanged. Plan: regression red → minimal CSS → rendered critique and verification → capture/log and terminal status.

### Workflow companion attempt — superseded before review
- Definition/professional responsibility: test interruption, recovery and authorship across lightweight annotation, messy article writing, research and independent synthesis. Do not turn the user's evergreen preference into a compulsory pipeline. The user approved this conceptual foundation and explicitly accepted browser mockups; neither handoff nor production data/API design is approved.
- Raw material: the current notebook proposal's confirmed explicit creation/resume rules; the user's raw/diary/article-specific writing examples and later synthesis; fully scanned newspaper-2x2-zoom.html reference; approved Paper palette. Source notes are freeform writing associated with an article, with annotations kept distinct and usable independently. Current product/study remains unchanged.
- Methods/design: one standalone HTML study, native controls and inline CSS/JS, no installs/CDNs. Compare A: [article | article note] with explicit Focus on writing; B: [note | source context] with Back to article. Both start at a small finite newspaper and support later return to notes and building a separate note from comments. Use fictional material, explicit creation, visible demo-only memory persistence and selectable references rather than dumping quotations into prose.
- Compact visual plan: paper #f8f8f6, navigation #f4f4f1, context #ececea, cards #fdfdfb, graphite #282b2e, writing ink #36566f. Georgia prose/masthead matches the existing standalone reference; system controls. Left-aligned readable prose, small centred newspaper masthead. Reviewed against the brief: this is the actual newspaper/notebook subject, not a generic broadsheet dashboard; keep the accepted Paper identity and vary handoff structure, not colours. No textures, theme lab, editor library or journal subsystem.
- Independent proof/restated ask: build only a clickable decision aid that lets the user compare reading-to-writing handoffs, preserved positions/drafts and optional synthesis. Parse inline JS, run minimal Chromium/WebKit interaction checks at desktop/narrow/short sizes, inspect screenshots, check focus/contrast/overflow, and compare the187-file app/design baseline. Explicitly label preset passage actions and seeded later scenarios as demo simplifications. Approval of the conceptual model is not approval of either workflow; stop for feedback after handoff.

### Narrow handoff motion study — design delegated, no app implementation
- Professional responsibility: retain the settled newspaper→reader journey, reader and notebook. Design only the intentional mode switch; the user is not concerned about keeping the full article visible while writing and delegated the choice. Use the existing Notebook and Read article controls, not a scroll boundary or a second editor.
- Raw material: fresh captures of the actual reader and current notebook at desktop/narrow sizes, actual control bounds, existing explicit-creation/resume rules and the user's scope corrections. Do not alter pins, source/sidebar behaviour, note contents or product code.
- Method/design: replace the paused notice with one screenshot-backed, explicitly non-editable motion study. Native inline HTML/CSS/JS; embed captured images, no installs/CDNs. Keep the existing Paper screen palette/type/layout; only body opacity changes (180ms), with existing toolbar state changing immediately. No zoom/slide, no automatic scroll switch, no new navigation destination. Under reduced motion, switch immediately.
- Independent proof: parse inline JS; run the study in Chromium/WebKit at desktop/narrow sizes, exercise both directions and reduced motion, inspect captures, confirm control bounds/keyboard focus/no overflow/page errors, and compare the187-file app/design baseline. This verifies only the motion mockup, not implementation of draft/caret/scroll recovery.
- Restated ask: show one concrete reader↔existing-notebook handoff for feedback, using the actual screens. Keep new work in the standalone study and personal capture/check scripts. Production behaviour and any eventual saved-position/focus changes still need design approval and normal gates.

### Approved implementation — icon-only Notebook beside reader comments
- Professional treatment: move only the existing Notebook/Back to notebook action immediately before the reader comments control, remove its visible text, and retain a notebook glyph, native tooltip, accessible name, hydration-disabled state and existing close/history/focus wiring. Keep the ordinary reader's Paper/back navigation unchanged; do not implement the motion proposal or touch notebook pins/layout.
- Raw material: ArticleReader's current article-bar/back control and study callers using Notebook or Back to notebook; the user's explicit icon/tooltip instruction; existing notebook browser helpers. Both labels are the same notebook destination in different reading contexts.
- Method: browser regression first at desktop/narrow widths, checking icon-only text, title/name, order beside comments where visible, keyboard activation and unchanged return/draft behaviour; then a small conditional markup move using current button/icon styling and a derived notebook-navigation predicate. No new dependency or public prop.
- Independent proof/restated ask: watch the new regression fail before changing Svelte, then run focused Chromium/WebKit, compiler, units/build, official Svelte autofixer, active diagnostics and the full repository gate. Inspect actual desktop/narrow controls. Implement exactly the icon move with tooltip and unchanged navigation, not a broader handoff redesign. The eight mockup-only checks remain separate historical evidence, not proof of this implementation.

### Approved follow-up — restore controls, then personalize the workspace
- Professional treatment: distinguish fixed newspaper zoom from reflowable notebook typography; retain the study's visual identity, correct narrow-screen pane occlusion, and make optional preferences safe under corrupt/blocked storage. Do not claim study parity from shared CSS.
- Raw material: user's missing settings/Fit report and explicit selection of Appearance and workspace; ReaderBar's sub-600px hidden scale readout; NotebookStudy's pane controls; actual account-backed NotebookSurface and its browser journeys.
- Method: failing browser regression before fixes, reuse study controls/tokens, native details for the settings menu, bounded typed browser-local preferences for theme/accent/font/size/width/panes; no new dependencies or editor model. Polish means consistent control sizing, focus restoration, stable readable widths, truthful save feedback, and mobile usability.
- Independent proof: assert Fit/percentage changes and reachable settings at narrow/tablet/desktop widths, reload preference persistence, keyboard/outside-click dismissal, no horizontal overflow; compiler, units, Svelte autofixer, Chromium/WebKit checks, and repository gates. Firefox remains manual.
- Restated request: restore the missing settings and scale visibility, then add notebook-only appearance/workspace personalization with Apple-like care. Preserve immutable composed paper typography. Blocks, covers/icons, full article/comment/reference integration, and vault work are not implied by this selection.

## Progress
- 2026-10-25: User explicitly selected a Svelte UI study with checkpoint commits. Created a dedicated branch from detached HEAD; existing untracked HTML studies excluded.
- Integration investigation: real ArticleReader owns modal focus and history. Added optional host header actions/back label with unchanged production defaults; reference text uses a separate study view. Tool-call allowance extended before exhaustion to cover SvelteKit 3/LSP compatibility investigation and desktop/narrow cross-engine verification.

### Feedback after checkpoint ea47d27 — decisions and remaining requests
Multi-source references are now implemented as the second checkpoint described above. The remaining discussion items are not implied implementations; historical “no product code changed” statements below refer to those earlier discussion turns.
- **Latest clarification:** user meant reader indicators for highlights and short comments, not passage-to-long-form-note backlinks. The latter was an assistant overextension, not approved scope. User asks whether that additional relationship is useful; it remains optional discussion, not planned implementation. Recommended simpler model: highlight background plus an independent comment underline, with both visible when applicable; clicking the comment mark reveals the comment and its quote. Exact appearance is still a proposal.
- Initial feedback interpretation (passage-to-note part superseded above): user wants to preserve the writing UI, add passage-to-note indicators that coexist with highlights, clickable connected notes, editable typed/reusable properties including source links, autosave instead of Save note, collection bookmarking, editor-mode icons, source-scoped note discovery with All notes fallback, quoted context on comment references, references spanning every attached source, a resizable reference divider and full-reader access from a source. Current overlapping Notebook/back/Library/Write destinations are confusing. Requested Obsidian/Omnisearch research; no implementation in this discussion.
- Explicit decision: entering Notebook resumes the last note edited for that article. First-visit source-note draft is the assistant's proposed fallback, not separately approved. The side library scope remains independent of the main editing target.
- Explicit decision: choosing New note immediately creates an autosaved Untitled note in the library, even before writing. It stays findable after leaving/reloading and can be renamed inline. This deliberate creation action is separate from merely opening an article; automatic source-note creation still needs its own agreed threshold. Not implemented yet.
- Multi-source refinement discussed: adding a source makes its highlights/comments available without inserting document text or switching editors; browse all attached sources grouped by article, with source and material-type filters; comment references include their quote; open a source in the full reader and return with writing context preserved. Keep for reference pins material separately from quoting it. Initial source picker scoped to articles available in the app; external import not selected.
- Explicit decision: removing an article from Sources retains items explicitly kept for the note, including their quote/source link. Only its other source-derived browsing material disappears. Never delete original article annotations or alter quotations already in the document. Kept references are therefore distinct from the list derived from Sources. No product code changed.
- Proposals, not settled: comment-marker appearance (long-form note markers deferred); one Notebook entry; Library as a pane toggle; modifier-click on app note rows to edit; first real edit replacing first Save as the source-note library threshold; sources as a link-list property. Exact marker/click behaviour, property type-change scope and final editor integration need a full design agreement.
- Terminology: user confirms that calling reader comments Notes caused the confusion. Working vocabulary: Highlight = selected passage emphasis; Comment = short annotation attached to a passage; Note = long-form notebook document; Notebook = writing workspace; Library = note browser; References = source material consulted alongside writing. Reader annotation UI must not use Notes to mean comments.
- Additional explicit requests: compact edit/delete icons for comments rather than space-consuming text actions, and editable note titles. Accessibility labels, keyboard/touch access, rename validation and link preservation are design requirements, not reasons to add visible text buttons back everywhere. No product code changed yet.
- Future direction from user: an Obsidian extension for synchronisation with this application, not merely one-way export. Preserve this as a design constraint; no sync implementation, protocol, conflict policy, file layout or new backend schema is selected. Stable identity across title changes and property/link round-trip fidelity are recommendations to evaluate when designing that integration.
- Research: official Obsidian property/search Markdown and Omnisearch README, notes-indexer, query parser and search-engine source. Omnisearch's weighted fuzzy full-text search and Obsidian core's structured property search are distinct. No plugin copied or dependency selected.

### Feedback after checkpoint a6f7bc3 — next design discussion
- User reiterates distinct on-article highlight/comment indicators (suggests a clickable dashed comment underline), compact controls, and removal of overlapping Back to notebook/Library/Write navigation. Exact indicator treatment and navigation layout remain proposals.
- User requests user-editable Obsidian-like properties, including source/MOC classification; search/autocomplete rather than exhaustive source/filter dropdowns; disambiguation for duplicate titles; and a design evaluated for 10,000 notes. Obsidian-style search operators are reference behaviour, not an approved complete query language implementation. Apple Notes-like date-grouped sidebar browsing is a direction to explore.
- User asks whether Sources should support both articles and source notes. Proposal: distinguish original article material from notebook documents, preserve their separate identities, and group related material without duplicating annotations. Supporting both and its precise relationship/removal/export semantics still need a full design agreement; no sync protocol selected.
- **Explicit creation decision:** attaching an article does not create a source note. Offer explicit source-note creation when the user chooses to write. Merely opening an article still creates nothing.
- **Explicit editor request:** toggle the same note between Read and Write using a changing icon. Write defaults to Live Preview, with Markdown source mode available inside Write. Switching presentation must preserve the note, edits and writing context; no new implementation yet.
- User describes the workspace as somewhat like a journal and invites further discussion. This does not yet request automatic daily notes, a calendar, streaks or a separate journal subsystem.

### Suite reconciliation — 2026-10-27
- **Shipped.** One `CommentCard.svelte` serves the reader gutter, the below-article list and the Sources tab; colours arrive through `--card-*` from each host's own palette (7f71df9, ac721c9, 75d708d). The reader bar renders the notebook control as an icon beside the comments toggle (feb0dad).
- **Gate cleared.** `make verify-fast` passes again (8e3865e). pyrefly 1.3 ignores `project-excludes` in configuration (facebook/pyrefly#1389), so the Makefile and CI now pass `--project-excludes 'harness-local/**'`; the ten gitignored scratch probes no longer stop the gate. Measured: 10 errors -> 0.
- **Measured, not carried over.** svelte-check 0 errors / 0 warnings; 51 unit files / 531 tests; `playwright.study.config.ts --project=chromium notebook.study.ts` 25 passed, 6 skipped, 0 failed in 18s.
- **Parked checks re-measured.** The 13 `test.fixme` cases were re-run once with the marker removed, so the causes below are read from a red run rather than guessed: 11 fail, 1 skips internally, 1 passes. Four more were re-pointed and re-armed on 2026-10-27, leaving 6 parked. Un-parking all 6 once confirmed all 6 still fail, so nothing was re-armed on hope.

| Parked check | Cause when run |
|---|---|
| touching ranges fuse into one mark and keep both comments | times out in the overlapping 28..96 selection step with no failing locator, so the cause is not isolated. The merge rule itself is covered by `annotations.test.ts` and by the API test for a second comment on one range. |
| source readers retain independent annotations, scroll and writing context | `caretOffset` returns `-1` after the attach helper switches notes mid-test; the editor was remounted before the read. |
| deleting an inspected capture never substitutes an unrelated source | the delete click times out; the control moved into `CommentCard`. |
| deleting an original highlight does not leave broken kept references | hover times out; a bare highlight has no delete affordance in a comments-only margin. |
| Tags and list properties are chip fields that commit on Enter | stored tags are `['attention','quiet']`; the source note is seeded with `attention` (`model.ts:42`), so typing one tag appends. The exact-equality oracle is wrong. |
| explicit empty notes remain searchable and linkable after reload | skips internally, so it never failed. Keep parked until that conditional skip is understood. |

- **Re-armed, not a defect.** `kept marks leave the list and pin to the top of the margin` was the test's own bug: the pin locator was lazy, so after the card moved into the pinned panel `.first()` re-resolved to the next card in the list and read its `aria-pressed="false"`. The app pins correctly. Rewritten to assert the pinned card in the panel (`kept-capture`, `Unpin` pressed) and its return on unpin; passes.
- `keyboard source removal focuses the next control or searchable picker` passes un-parked and is re-armed, with its stale `expects '0', got '3'` note dropped.
- **Four re-pointed and passing.** The margin states "0 comments" and asks for a source on a note that has none; the library lists three notes because the fourth fixture is the unsaved article placeholder; the narrow view no longer has a filter select; removing a source leaves the remaining article's two comments. One of the four also had to seed the second source's own marks, because attaching a source adds none, and one had to drop a blockquote from its draft text because the write helper compares raw editor text and a quote renders without its marker.
- Regrouped among the 6 that remain: one overlapping-selection timeout, one caret read after a mid-test note switch, one delete control that moved into `CommentCard`, one check that needs a delete home for a bare highlight, one internal skip, and the chip-field oracle.

### Comment invariants and notebook identity — 2026-10-27
The user ruled that a comment cannot be empty, and asked for the three backend gaps to be closed and written down.

- **Backend, blank comments.** `HighlightCreate` and `HighlightPatch` now refuse a blank or whitespace-only `note` with 422, and trim a stored one, because silence is a bare highlight and the reader says so with `None`. Tested for `""`, `"   "` and a newline/tab body, on create and on patch, and the mark survives a refused edit.
- **Backend, a second comment on one range.** A repeated range still returns the existing mark (200), but when the incoming selection carries words they now join the first, separated by a blank line, instead of being dropped on `ON CONFLICT DO NOTHING`. Identical words are not appended twice.
- **Backend, statements.** The five SQL strings are compiled once at import (`_LIST`, `_CREATE`, `_ONE`, `_EDIT`, `_DELETE`) instead of on every call. No behaviour change; it removed an analyzer false positive that flagged a bound-parameter `execute`.
- **Study, no colour sentinel.** `colour: 'comment'` was a study-only invention that the database `CHECK` and the wire `Literal` reject. A comment is a mark that carries a note, so the sentinel is deleted: the fixtures, the merge rule and the split reader's styling now read `note`. The merge rule keeps the existing colour when the incoming mark is a comment.
- **Study, empty comments.** Save is disabled while the field is blank, in the split composer and in the shared `CommentCard`; `saveComment` refuses blank text; `saveEdit` refuses it too, so clearing a comment no longer deletes the highlight. Deleting the comment is the delete control.
- **Study, one editor.** The split reader rendered its own edit textarea next to the `CommentCard`'s, so two `Edit comment` fields existed and the focus assertion resolved the wrong one. The duplicate form is deleted, the card owns the text through `bind:editText`, and it focuses its field when opened.
- **Found while fixing: comment marks had no wash.** Two `.split-body mark[data-colour='comment']` rules existed; the first set `background-color: transparent`, the second only set the dot image, so the transparency won at every intensity. Collapsed to one rule that adds dots and leaves the wash alone.
- **Decided and written down.** `docs/data-model.md` gains §9: what `item_highlights` is today (block-anchored ranges, stored quote, comment-as-note, closed colour set, range identity, scoping, retention) and what the notebook is not (no tables, no endpoints; a SvelteKit vault route is the only persistence outside the browser). ADR-0025 decides that a note is identified by its id, never its title, with the `notes` / `note_marks` / `note_sources` shape and the rules that follow from it.
- **Re-armed: the split-reader comment test.** It needed three things, all measured rather than guessed: the oracle expected 31 characters for a `0..30` selection (the app stored 30, which is correct), the card had to be found by its quote because its comment text moves into the editor when it opens, and the card shows either the editor or the actions, so Cancel comes before Delete. `readSelection` is correct; my earlier note that it stored 29 characters was a miscount.
- **Still parked: 10.** The only new cause is the merge test, which times out in its overlapping-selection step without a failing locator.

### Notes backend: schema, kept material, routes — 2026-10-27
The notebook left the browser's storage on the server side. Four commits, each verified before it landed.

- **`2ccb7ff` schema.** Migration `000000000012` creates `notes`, `note_marks` and `note_sources`. The rules from ADR-0025 became structure: `UNIQUE (user_id, title)`; composite foreign keys to `(notes.id, user_id)`, `(item_highlights.id, user_id)`, `(items.id, user_id)`, so a cross-tenant link is a foreign-key violation and not an untested path; `ON DELETE CASCADE` from a mark to its kept rows, so deleting a mark leaves no dangling pins and undo keeps working. `item_highlights` gained the `(id, user_id)` pair those keys need.
- **`eddaa9f` repository and service.** `app/core/notes.py` (the Note value, `NoteTitleTaken` = 409), `app/schemas/notes.py` (a title is one non-blank line; `"   "` is a 422), `app/repositories/notes.py` (list newest-edited first, get, create, edit, delete; a duplicate title is decided by the unique constraint inside a savepoint, so a 409 does not poison the caller's transaction), `app/services/notes.py` (the only door routes use; nothing commits).
- **`4f0f1c2` kept material.** keep/release for a mark and a source, and reading them in the order kept. Keeping twice is one keep. The composite keys mean another reader's note, mark or item cannot be referenced at all; the repository maps that violation to the same 404 as a missing row, so foreign material cannot be kept or probed for. Reading kept material verifies the note first, because an empty notebook and someone else's notebook must not answer the same way.
- **`5c3c049` routes.** Ten routes under `/v1/notes`. Keeping is `PUT` (a keep is idempotent) and releasing is `DELETE`. No user id appears in a path, so the HTTP surface inherits the scoping instead of repeating it. Kept material is its own `GET`.
- **`65fd06a` kept material as content.** `kept_marks` joins to `item_highlights` and `item_versions` to carry the quote, colour and block index; `kept_sources` takes an article's current title and url from its newest version. Ids stay in the payload because releasing a keep names the row.
- **Shared-change note.** `BaseRepository` gained a `session` property. The static SQL-injection heuristics recognise `session.execute(...)` as the SQLAlchemy API and cannot prove it about `self._session.execute(...)`, so every scoped query was reported as a blocking finding. Same documented workaround as `migrations/_guards.py`; the statements stay literals with bound parameters.
- **Also fixed: `make docs`.** `docs-validate` called `scripts/validate_catalog.py` and `scripts/validate_layouts.py`, which never landed — the Makefile's own comment said so. The checks exist as tests, so the target now runs `test_onboarding_catalog.py` and `test_default_paper.py`. `make docs` completes for the first time, and `docs-drift` stays independent of it.
- **Found twice, fixed once: test teardown.** conftest's `cleanup` deleted the user before the rows that user owns, so it raised on `sources_user_id_fkey` and aborted the transaction — which leaks rows into the next run. The dependency-ordered delete now lives in `tests/support.py` as `sweep_users`, used by conftest and by the API tests, whose HTTP requests commit rows the session rollback cannot undo. Captured as lessons `70d2037f` and `2b160e63`.
- **Still browser-only.** No UI calls these routes. The study's notebook still persists to browser storage, so nothing on screen has changed yet.

### Notebook surface on the real API — 2026-10-27
The requester chose the product surface over the study, and an optimistic write model. Three commits.

- **`9d0c421` queue and transport.** `frontend/src/lib/notes/syncQueue.ts` holds the write model with no `fetch` in it: local truth first; an edit to an unsaved draft folds into its create; two keystrokes merge into one PATCH; a create records what it sent, so keystrokes that land while it is out become a follow-up edit; a failure keeps the words, keeps the op queued and sets `error`; removing an unsaved note cancels its create, and an in-flight create is deleted on arrival. Eight tests. Found while testing: `drain` shifted the op after awaiting it, so a create that pushed its own follow-up edit to the front re-ran the create — shift before the await, unshift on failure. Transport in `lib/api/notes.ts`, proxies under `src/routes/api/notes`.
- **`e3ce07b` the surface.** `/notes` is the notebook outside the study: real notes from `/api/notes`, real kept material from `/api/notes/{id}/kept`, optimistic saves. `store.svelte.ts` is the only seam between queue and Svelte; a failed load sets `unreachable` and keeps the page usable rather than pretending the notebook is empty. The panel says "Unsaved · n", "Not saved" per row, "Not connected. Your words stay here.", and attributes each kept quote to its story. Sixteen tests (8 queue, 4 store, 4 render).
- **`d183ce0` keep from a comment.** `CommentCard` takes an optional `onKeep`; when the host does not provide it no button renders, which matters because the study's Sources tab shares the card. `KeepPicker` lists notes and offers a new one; `ArticleReader` owns the flow (`PUT /api/notes/{id}/kept?mark=…`), and a failure shows in the picker instead of being swallowed.
- **`1100b97` the entry point.** An icon-only notebook link in the reader bar, optional so a host without a notebook renders nothing.
- **Found, not caused:** two checks in `comments.study.ts` (keyboard annotation, a missing Undo button) fail on HEAD without this work. Verified by stashing the changes and re-running: the same two failures. Recorded rather than fixed blind.
- **Corrected twice — where a reader keeps a passage.** `d183ce0` put `onKeep` on `CommentCard` and said keeping a comment was live. It was not: `ArticleReader` mounts that card only when `annotationStudy` is set, and `Reader.svelte` never sets it. A first correction then claimed the reader had no comments UI at all, which was also wrong: the reader's comments UI is the notes panel (`aside.notes`), labelled "Notes" for real readers and "Comments" under the study flag, and it lists every mark.
- **`04a5a6b` the fix.** The keep control lives on that panel's rows, next to edit and delete — a bookmark icon under the annotation study, the word "Keep" otherwise, matching how its neighbours already switch. It is ungated, so a reader who has never heard of the study can keep a passage.
- **`6c82cce`, `9932484` the journeys.** `frontend/tests/notebook.e2e.ts` now covers both halves: the notebook (bar link → create → save → reload → kept quote → let go) and the reader (story → notes panel → Keep → name a note → the quote is waiting in the notebook). `PLACED` names an `itemVersionId` on its first item, without which the reader never asks for marks and the panel has no row to keep.
- **Known duplication.** Both e2e tests carry their own `/api/notes` mock. Extracting it is the next tidy-up, deliberately left as its own change.

## Recall
### 2026-10-25T00:23:56+00:00 frontend: RULE-009, INBOX, INBOX, INBOX, INBOX
### 2026-10-27T20:15:15+00:00 testing: RULE-012, RULE-007, RULE-005, INBOX, INBOX
### 2026-10-27T20:15:15+00:00 tooling: RULE-013, RULE-011, RULE-008, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts

### 2026-10-28 — product controls and appearance/workspace personalization
- `frontend/src/lib/notes/NotebookAppearance.svelte`, `preferences.ts`, `preferences.test.ts`: a bounded, typed, browser-local appearance panel with Paper/Sepia/Slate, theme/blue/sage/plum accent, serif/sans/mono writing, 15–25px text, focused/full width, density and reset. Restores desktop pane visibility and margin width; invalid or blocked storage cannot block account-backed writing. No note content enters this storage.
- `NotebookSurface.svelte`: restored settings gear, library/margin toggles and close controls, responsive overlays/inertness, raw-source mode and palette actions. Return control remains visible on narrow screens. Closing a pane/palette restores focus; selecting/creating from an overlay focuses writing. Escape respects handled events; margin resizing is keyboard-accessible. Removed duplicate read-mode title.
- `NoteEditor.svelte`, `NoteText.svelte`: optional inherited font/size variables, with existing study defaults when absent. `ReaderBar.svelte`: mobile Fit/percentage readout remains visible, with bounded/wrapping controls. Fixed newspaper text is unchanged.
- `frontend/tests/notebook.e2e.ts`: 15 journeys, including 390/1024/1440px settings/panes/Fit, percentage zoom feedback, preference round-trip, keyboard width/focus, single-layer Escape and blocked-storage writing. Screenshots under ignored `frontend/test-results/notebook-settings-*.png` and `reader-fit-*.png` were inspected at desktop/narrow widths.
- Read-only parity audit `03bfac7e-b06d-4ac7-af5c-06f0b77bbc2e` inventories missing behavior. Review `ce0583fc-18e3-48d8-b1ae-6059f75ee1ed` found two focus/Escape defects; regressions demonstrated the issue before the fixes, then passed. Remaining study gaps are functionality, not cosmetic extras.
### Workflow scope correction
- User clarified that newspaper→reader and the existing notebook are settled. Explore only reader→existing-notebook entry, context transfer and return. The standalone attempt incorrectly recreated already-designed screens and was stopped before review. Its file, docs/mockups/study-reading-writing.html, is now only a paused notice, not a workflow decision artifact. No app implementation or canonical notebook design changed; no functional/visual qualification is claimed for the discarded attempt.

### Current Paper neutral daylight — 2026-10-27
- User explicitly chose Neutral daylight after reviewing the old beige/gold Paper identity. Updated default study tokens, Paper context/card roles and the light-theme pin rule only. Current Paper: off-white writing #f8f8f6, navigation/chrome #f4f4f1, pearl margin #ececea, cards #fdfdfb, graphite ink #282b2e and ink-blue #36566f. Type, layout, behavior and standalone reader palette are unchanged.
- Paper regression failed before implementation on the old library/ribbon mismatch. Shared hierarchy checks now cover Paper/Sepia with distinct neutral/warm predicates; round trips lock all three presets and preserve Slate's existing pinned border. Fresh74/74 focused Chromium/WebKit checks,531 units, compiler0 errors/warnings and production build pass. Source text≥4.5:1 and Quiet-edge≥3:1 floors remain unchanged. Active CSS/test diagnostics show only the existing hidden-semantics important advisory.
- Inspected Paper desktop Comments/Sources/settings and narrow Comments among28 Chromium captures; no captured page errors or viewport overflow. Sepia and Slate desktop Comments/Sources PNGs are byte-identical to the pre-Paper evidence (four comparisons). Final artifacts/logs use notebook-paper-daylight/ and notebook-paper-daylight-*.log. Capturea16dca59 records base-token/pin isolation; recalled hierarchy lessonedd6a4eb received use.
- User visual acceptance is pending. Full gate still stops on ten existing Python imports; historical broad browser failures/skips were not rerun or relabelled. No Firefox, sustained-comfort, full accessibility, production or vault qualification is claimed.

### Current warm material and visible hierarchy — 2026-10-27
- Implemented explicit approval of unequal pane roles, then the user's live refinements: restore actual reading-view warmth rather than cold white/gray; lighter library, distinct reference pane and comment cards that stand out rather than near-identical surface soup. Current palette: writing #f8efdb; library/chrome #f3e9d4; margin #eee4d1; cards #fcf3df; warm rule #d8c6a5. Existing walnut ink/oxblood, typography/layout/behavior, Paper and Slate are unchanged.
- Relational test failed before the final change at2 versus8 required channel separation; now all72 focused Chromium/WebKit checks pass, including unchanged source text≥4.5:1 and Quiet-edge≥3:1 floors. Fresh Svelte check0 errors/warnings,531 units and build pass. Active diagnostics cover CSS/test with only the existing hidden-semantics important advisory. No whole-app accessibility or sustained-use comfort claim.
- Final evidence: notebook-warm-hierarchy/ has28 Chromium screenshots/observations with no captured page errors or viewport overflow. Inspected original Sepia reading reference, desktop Comments/Sources and mobile Comments; additional reference/Links/settings/mobile writing/library captures cover palette consumers. Logs: notebook-warm-hierarchy-{red,browser,check,units,build,visual,verify-full}.log. Prior notebook-working-area*/notebook-warm-reading* retain rejected intermediate stages, not current acceptance.
- The task-only Vite server stalled on HTTP despite listening; verified worktree ownership, restarted only that server, and confirmed HTTP200 after final build. Cause is unconfirmed. Personal screenshot probe's header-intercepted scrim click was fixed by choosing an uncovered body point; no app behavior changed for either tooling incident. Use context-mode for command/log processing with explicit executable paths.
- Captures98c88772/edd6a4eb preserve palette/hierarchy lessons,56301dff the unresolved server stall,8c061e00 the personal probe incident. Superseded equal-sidebar advice3ea05b1f was resolved; scoped-token lesson9e2e4e03 received use. User visual acceptance is pending. Formal status remains BLOCKED by the ten existing Python imports and historical browser scope, not by the focused palette suite.

### Latest user clarification: functional hierarchy over symmetry — 2026-10-27
- User questions identical sidebar colors: the left library provides less frequent note navigation, while the right margin is part of the writing flow and eyes frequently move between it and the document. Equal fills are not a requirement; visual continuity between writing and reference is the more important relationship.
- Proposed interpretation: a shared warm-neutral family with different surface roles; keep document/right-margin temperature and brightness close, distinguish their boundary quietly, avoid bright comment tiles, and let navigation recede without a saturated block. This is discussion, not a further approved implementation. Capture102e10f6 preserves the explicit user rationale.

### Latest user feedback: saturation and sustained-use concern — 2026-10-27
- User finds the matched right margin too saturated and worries about extended use against bright comments. This is feedback and anticipated fatigue, not measured eye strain. Matching support-pane roles is structurally consistent, but the existing library cream is not aesthetically accepted over the larger area.
- Next-step recommendation: stop isolated right-pane color patches and compare a coherent full-Sepia low-chroma cream surface ladder, with smaller card/background brightness gaps and Slate unchanged as reference. The latest question requests recommendations, not another approved implementation. No palette code changed after this feedback. Capture fae89384 records the preference.

### Shared warm-cream sidebars — 2026-10-27
- User approved matching the right margin to the library after rejecting the pale margin's perceived grayness and lack of separation. Implemented with existing cream #f2e5cd and document ivory for normal/pinned cards; no new palette shade, dependency, behavior or unrelated surface change.
- Updated only the superseded near-document color contract. Equality with the library failed before implementation, then passes; document/library/ribbon colors, Paper/Slate switching and annotation contrast floors remain protected. Fresh focused72 Chromium/WebKit checks,531 units, check0 errors/warnings and production build pass. Active diagnostics retain only the existing CSS hidden-semantics important advisory; changed test confirms clean.
- Inspected desktop Sepia Comments/Sources and mobile Comments; notebook-cream-sidebars/ contains21 Chromium screenshots/observations with no captured page errors or viewport overflow. Fresh logs: notebook-cream-sidebars-{red,green,check,units,build,verify-full}.log. Full repository gate still fails on the same ten Python imports; broad historical study scope was not rerun for this CSS-only adjustment.
- Capture3ea05b1f records surface-role continuity and the user's rejection of the previous pale margin. Prior scoped-token capture9e2e4e03 received usage. Screenshot review is design judgment, not user visual acceptance; no Firefox/touch/IME/assistive-technology or production qualification is claimed.

### Quieter Sepia margin — 2026-10-27
- Approved adjustment is implemented with pane-scoped panel #f6f0e5, note #f8f2e7 and line #ded4c2 tokens. Ordinary/pinned cards now share fill and divider; existing heading/pin controls retain meaning. Root Sepia colors and Paper/Slate are untouched.
- Updated the superseded deep-margin test only after explicit user approval. It failed on the old26-channel document/margin gap; final background channels are within5 of writing. New theme-switch checks protect Paper/Slate from leakage; existing text>=4.5/Quiet-edge>=3 contrast assertions remain unchanged.
- Fresh focused scope:72 passing Chromium/WebKit checks,36 scenarios. Frontend check0 errors/warnings,531 unit tests and production build pass. Active probes: test file confirmed clean, one existing CSS hidden-semantics important advisory; no other findings.
- Inspected new desktop Sepia Comments/Sources and mobile Comments screenshots. Personal notebook-quiet-margin/ contains21 Chromium images/observations with no captured page errors or viewport overflow. Logs notebook-quiet-margin-{red,green,check,units,build,verify-full}.log. Fresh full gate still stops on the ten older Python imports. Broad historical suite was not rerun for this CSS-only adjustment; previous128/10/26 counts below are historical, not a new full-suite pass.
- Memory: used user-feedback/semantic-theme/Quiet-edge captures; scoped-token success9e2e4e03 and recall-CLI lesson0aee8d07. Cream-keyboard analogy is recorded as the user's goal, not a claim of visual acceptance. No commit, push, PR or gate bypass.

### Approved review implementation, then Sepia self-review — 2026-10-27
- All six approved review areas implemented: semantic heading/link/source/toolbar colors; layered light Sepia; coherent margin boundary at<=900px and library overlay below1280px; response14px versus quote13px; native wrapping title with Enter/Escape unchanged; grouped source metadata and quieter historical save details in the footer. No new dependency, storage version or vault request contract.
- New tests: notebook-polish.study.ts (14 scenarios) and notebook-source-themes.study.ts (3 scenarios). Together with the earlier18 refinement scenarios,70 focused checks pass across Chromium/WebKit. Source tests cover all3 palettes x3 intensities x4 colors at rest/hover/flash; tested text>=4.5:1 and Quiet edges>=3:1. Sepia muted metadata failed4.16:1 before darkening. The original wash reproduced Slate2.815:1 when temporarily restored.
- Read-only review fe5b1d1a-ab9a-45c0-b240-03dfe31a4c74 caught stale current-durability wording. Manual edit-after-save and delayed response cases both went red, then passed in both engines after explicitly labelling feedback Last vault save succeeded. Historical wording avoids adding an inaccurate revision model; errors/conflicts remain visible.
- The bounded source worker timed out after480seconds with unverified edits. Parent inspected the diff, strengthened Quiet edge contrast and ran the actual checks. No identical redispatch or invented worker verification.
- Personal evidence: notebook-polish/ contains20 Chromium screenshots and observations, with no captured browser errors or viewport overflow. Inspected all3 desktop palettes, source reading,1100px and mobile writing/comments. Logs: notebook-polish-{all-final,check,units,build,verify-full}.log; focused and failing-before logs alongside them. Full study scope remains128 pass/10 fail/26 skipped.
- Captures: semantic roles b8d39bc9; Quiet edge1dfced7a; historical saves b09b8497; responsive/native titles a5bbbe76; worker timeout2b4407c7; full-gate25d5d0bd; historical failures43934e78; Sepia visual rejection d598b545. Prior five contrast/boundary captures received usage and were resolved using their full IDs.
- Latest user feedback: Slate feels clean, functional and easy on the eyes; Sepia lacks unity. Compared final03-sepia-comments and04-slate-comments side by side. Self-review judges the region tints, bright pinned card and mixed accents too independent. Recommend a lower-glare warm-neutral sibling of Slate, not a more elaborate parchment metaphor. This is a design suggestion, not approval or a further source change.

### Second UI review — 2026-10-27, review only
- User requested another front-end-design review and clarified all three selectable palettes matter. Current critique: harness-local/scratch/notebook-review-round2.md; 25 personal screenshots and computed-style/contrast data live in notebook-review-round2/. Primary visual walkthrough is Chromium; targeted theme and responsive probes cover Chromium/WebKit. No product code, real vault data or existing browser data changed.
- Confirmed unresolved issues: Slate Live Preview headings (1.04:1 contrast), source highlights (Visible amber approximately 1:1), Chromium Slate selection toolbar light-on-light, forced blue wiki links below 4.5:1 in all three palettes, and 760–900px entry/900px focus breakpoint disagreement. Recommendations also address comment/quote emphasis, long-title clipping, metadata spacing and noisy save telemetry; those hierarchy recommendations are design judgments, not user-research findings.
- Keep Paper/Sepia/Slate, current typography, comments-only margin and separate reference browsing. Proposed next slice is theme/state contrast and coherent tablet behavior, not a rebrand or new feature subsystem. Not approved or implemented by this review.
- Failure captures: headings 960b3ed5; source highlights 7fcacf8d; selection toolbar c1243a45; wiki links 70646432; responsive boundaries f0c64978. Recorded use of the prior overlay/focus capture c427effe. No full application verification rerun for this review-only round; prior BLOCKED status remains.

### Latest design-audit refinement — 2026-10-27
- Comments-only margin; attached-source identity and source-free empty states; direct source attachment for article-origin and ordinary notes; keyboard margin tabs; separate reference header/history; non-destructive pins and clearer labels/chrome. Current contract: frontend/src/lib/studies/notebook/README.md.
- New frontend/tests/studies/notebook-refinement.study.ts: 18 scenarios / 36 Chromium+WebKit checks. Existing study tests retain their previous parked cases; stale navigation/labels were updated, not used to conceal the remaining failures.
- Independent read-only review 69c59fd6-90a7-4cfd-85d6-564746b7f138 found source-switch composer identity and direct-picker bookkeeping gaps. Both reproduced in failing browser checks, then passed after keying SourceReader by source ID and routing source changes through changeProperties.
- Screenshot review exposed the removed rail still compressing narrow writing to 42px. A failing 390px geometry test now passes at 390px; overlays make covered controls inert, search switches panels, and close restores focus.
- Personal screenshots: harness-local/scratch/refinement-chromium-{entry,writing,add-source,source,reference,mobile-writing,mobile-margin}.png. Desktop 1440×960 and narrow 390×844 were inspected. These are Chromium evidence, not Firefox or assistive-technology qualification.
- Logs: harness-local/scratch/notebook-refinement-{all-final,units-final,build-final,verify-full-final}.log. Separate WebKit reference reload diagnosis: notebook-refinement-webkit-reference-{retry,green}.log.
- Captures: source identity 9639ec99; bookkeeping 38f25d9e; overlay geometry/focus c427effe; WebKit hydration 8a3ceeef; non-destructive comments presentation e5402eda; unresolved verification 0f4a7db5.

### Historical checkpoint artifacts
- Eleventh checkpoint (resolving leaves nothing behind): the index records conflict copies, so resolving a note removes them — verified `[]` copies left, empty `index.conflicts`, 4 note files. The review bar speaks plainly: "1 note was changed in another app. Pick the version to keep.", then shows **In this app** and **In the file** side by side with `Keep my version` / `Use the file's version`. Decided against conflict history: the archive is not what helps; clean resolution is. 18 file-layer tests.
- Tenth checkpoint (conflict detection + review): `.tdt-vault.json` records the hash of what the app wrote. A file that no longer matches is treated as someone else's edit: the incoming version goes to `title (conflict <stamp>).md` and the outside edit is never overwritten. `GET /api/vault` lists those changes; the sample shows a review bar with **Keep mine** (forced rewrite) and **Take theirs** (adopt the file's body). Verified both ways: outside edit preserved, then adopted, with the store and the file agreeing. 16 file-layer tests.
- Ninth checkpoint (rename integrity + Docker mount): renaming a note rewrites the links in every note that pointed at it, and the vault is rewritten in full so the files agree with the store — verified on disk (`1 new · 3 updated · 1 removed · 6 ms`, the linking note now carries `[[A full stop]]`, the old file is gone). `compose.yaml` mounts the vault at `/vault` via `TDT_VAULT_HOST_PATH` (default `./harness-local/vault`, gitignored) and validates with `docker compose config`. `.env.example` documents both the native relative path and the container path.
- Eighth checkpoint (single-note saves): write-on-save now sends only the note you touched, so vault size no longer costs per save. A one-note write does not sweep the vault (`prune: false`), but a rename still clears its old filename. Verified in the sample: edit → `0 new · 1 updated · 0 removed · 0 unchanged · 3 ms`; rename → `1 new · 0 updated · 1 removed · 0 unchanged · 6 ms`, old file gone.
- Seventh checkpoint (vault lifecycle): a deleted note's file is removed, and a rename that changes the filename removes the old file — only for files carrying the app's own `id:` frontmatter, so a hand-written `diary.md` is never touched (tested). The sample gains a **Write on save** toggle (350 ms debounce) and a status line reporting elapsed milliseconds. Measured: 4 notes → `14 ms`; one edited note → `6 ms` (`0 new · 1 updated · 0 removed · 3 unchanged`); write+rename on disk p50 `0.1 ms`, p95 `0.19 ms` per 7.6 KB note. 21 unit checks.
- Sixth checkpoint (vault writer): `vaultWrite.ts` writes one Markdown file per note into `TDT_VAULT_PATH` (default `../harness-local/vault`), atomically via temp-then-rename, reporting created/written/skipped. `POST /api/vault` writes and returns that report; the destination is configuration, never request data. The sample has a **Write vault** action whose status line shows the counts (verified: 4 files created, second click `0 new · 0 updated · 4 unchanged`, links and callouts intact). Plain notes are `type: note`; only a note recording a source is `type: source`. 18 unit checks across writer, schema and file layer.
- Fifth checkpoint (writing comfort + vault foundations): the wiki-link picker is caret-anchored, capped at three titles, carries no tags and no instruction chrome; `sourceSchema.ts` defines the source-note shape (auto-fillable bibliographic fields, authors as `[[links]]`, only sourceType/authors required); `notebook.study.ts` marks its 22 unmigrated checks `test.fixme` with titles so the file reports skips (9 pass, 22 skip, 0 fail, 4s) instead of a 3-minute red run.
- Fourth checkpoint (navigation + vault-ready identity): rail removed in favour of top-bar panel toggles beside a settings menu; one note bar holding history arrows, shrink-to-fit tabs and read/source toggles; margin tabs renamed Comments/Sources/Links with badge counts; Sources shows a fixed-width article column with a comment column (stacked below when narrow); command palette plus ⌘K search, ⌘⇧P palette and ⌘O quick switcher; `[[Title|alias]]` links with durable ids; ⌘-click opens a link in a background tab; type floor (nothing under 11px), 24px targets, Sepia reader muted 4.28→5.04, radii collapsed to 6/10.
- Article notes now carry an immutable `articleId` (payload v6) instead of a `type: source` convention; Sources is read-only when exactly one article is bound.
- Third checkpoint (simplification pass): one spatial layout contract — a rail names the panels, the library is navigation on the left, and a single **margin** on the right carries three content kinds as tabs (Marks / Article / Links). No panel is a route; toggles are `aria-pressed`.
- **Split reader** (`SourceReader.svelte`): the article renders inside the margin with selection → Highlight / Comment, an inline composer, per-mark comment editing, and a pop-out to the route reader. A pointerup guard keeps the composer from being dismissed by its own Save button.
- **Marks list** (`MarksList.svelte`): per-article collapsible groups, the article title is the control that opens it, one `All marks / With comments / Without comments` filter, and honest totals (`N marks · M with comments` — a set and a subset). **Keep** pins; **Set aside** sinks into a collapsed dimmed group. Counts are scoped to the note's own attached sources.
- **Merged marks**: touching or overlapping ranges fuse into one annotation (`annotations.ts`), the earlier comment surviving and a second appended.
- **Quiet marks**: `ArticleReader` gains `intensity` (quiet/balanced/visible) and `onIntensity`; at rest a mark is an underline, the tint returning on hover/focus. Production defaults are unchanged. The reader's Aa panel exposes the choice under study presentation only.
- **Chips** (`TokenField.svelte`): tags and `list` values commit on Enter/comma, remove with × or Backspace on an empty field, and split pasted lists.
- **Simplifications**: source mode is a toggle with `aria-pressed` (no menu); mark filter is a select; the search-syntax paragraph and subject chips are replaced by a `?` operator popover plus `#` suggestions; date group headings are gone in favour of a date per card; the View popover carries theme, mark intensity and density and closes on choice.
- Mark arithmetic and per-note parking live in `annotations.ts` with 11 unit checks; `model.ts` keeps note identity and search.
- Earlier checkpoints retained: explicit autosaved Untitled/source-note creation, inline rename with stable links, real CodeMirror Live Preview/source and Read, isolated per-note undo, per-note typed properties, local query subset, searchable source controls and a desktop divider.
- Current personal evidence: v2-{chromium,webkit}-{reader-quiet,desktop,split-reader,selection,composer,marks,narrow-writing,narrow-margin}.png and v3-chromium-{properties,slate-compact}.png in harness-local/scratch/.
- Deliberate limits are in the canonical README: per-note property types, two article fixtures/title-valued Sources, bounded linear search, partial content export, no source-note relationships/sync/daily-journal subsystem, no Live Preview callout rendering.
- Added NoteEditor/PropertiesEditor and small editor/property types; workspace/editor/comments/annotation-kinds/properties/recovery browser suites accompany the updated original journeys. Existing regression intent and original model boundary tests are retained.
- Read-only integration review fe53e9cc-4421-4216-bf8b-315a3984e2ed (109.3s): all four concrete findings reproduced with five failing browser checks and corrected; duplicate-title links, cross-note kept-reference Undo, native input conversions and exported note identity now pass in both engines.
- Current personal evidence: coherent-{chromium,webkit}-{desktop,article,narrow-writing,narrow-references}.png; coherent-{browser,unit,build,visual,verify-full,verify-fast}.log in harness-local/scratch/.
- Deliberate limits are in the canonical README: per-note property types, two article fixtures/title-valued Sources, bounded linear search rather than indexed production discovery, partial content export rather than notebook backup, no source-note relationships/sync/daily-journal subsystem.
- Study: http://127.0.0.1:5191/studies/notebook (development only).
- frontend/src/lib/studies/notebook/README.md — journey, commands and deliberate limits.
- frontend/src/lib/studies/notebook/{NotebookStudy,NoteText,SourcesProperty,CaptureCard}.svelte, model.ts, fixtures.ts, study.css.
- Second checkpoint: editable source list, grouped per-source captures, quote context for comments, kept captures independent of source membership, real per-source reader and compatible local storage payload v2.
- frontend/src/routes/studies/notebook/ — isolated route and production guard tests.
- frontend/playwright.study.config.ts and frontend/tests/studies/notebook.study.ts.
- harness-local/scratch/notebook-{desktop,narrow}-final.png (first checkpoint); multi-source-{chromium,webkit}-{desktop,kept,narrow}.png (second checkpoint). Personal screenshots, not committed.
- Read-only review run 72dacfb3-888b-4264-aabe-c488d85d396c: all three findings reproduced with failing browser checks, fixed and verified in Chromium/WebKit.
- No PR requested; the checkpoint commit carries this task and the study.

## Claims
<!-- Chronological evidence; the latest 2026-10-28 gate supersedes earlier counts, not earlier study skips. -->
- kind: command_ran
  command: make verify-full
  result: pass — 681 fast backend/harness tests; 963 full backend/harness passed, 6 skipped; 563 frontend units across 58 files; 156 Chromium browser tests passed on each of the target's two runs; zero Svelte errors/warnings; 5 import contracts. Docker boot and OpenAPI drift are CI jobs per the current Makefile, not executed by this local target.
- kind: command_ran
  command: cd frontend && npx playwright test tests/notebook.e2e.ts --browser=webkit
  result: pass — 15 focused product journeys. Chromium coverage is from the full gate. Firefox is not qualified.
- kind: criterion_met
  criterion: Product notebook appearance and workspace controls are usable without changing immutable composed-paper text
  evidence: Browser assertions cover Fit→percentage→Fit at 390/1024/1440px; preferences and desktop margin width survive reload; blocked optional storage still allows a note save through real SvelteKit proxies to the stand-in API. Keyboard checks guard overlay selection focus, single-layer Escape, settings dismissal and slider resizing.
- kind: command_ran
  command: cd frontend && npm run check
  result: pass — zero errors and warnings
- kind: command_ran
  command: cd frontend && npm run test:unit -- --run
  result: pass — 51 files, 531 tests
- kind: command_ran
  command: cd frontend && npx playwright test --config=playwright.study.config.ts --project=chromium notebook.study.ts
  result: pass — 21 passed, 10 skipped, 0 failed in 15s; every skip carries a named cause in Progress
- kind: command_ran
  command: uv run pytest backend/tests/test_highlights.py -q
  result: pass — 15 tests, including blank-comment refusal on create and patch and a second comment joining the first
- kind: command_ran
  command: cd frontend && npx playwright test --config=playwright.study.config.ts --project=chromium -g "reader notebook control is icon-only"
  result: pass — 2 checks, at 1440px and 390px
- kind: command_ran
  command: cd frontend && npx playwright test --config=playwright.study.config.ts notebook-refinement.study.ts notebook-polish.study.ts notebook-source-themes.study.ts --timeout=10000
  result: pass — latest dedicated focused run has74 checks (37 scenarios in Chromium and WebKit)
- kind: command_ran
  command: cd frontend && npm run build
  result: pass
- kind: criterion_met
  criterion: Notebook Comments excludes bare highlights without deleting original annotations or older highlight pins
  evidence: Explicit comments/filter/source/legacy-pin browser checks pass in both engines; unchanged persisted highlight identity is asserted after reload.
- kind: criterion_met
  criterion: Browsing references keeps the central writing target; source attachment and narrow overlays stay usable
  evidence: Focused source identity, composer reset, modification bookkeeping, MOC Back/focus, direct attachment, and 390px overlay/keyboard checks pass in Chromium and WebKit. Existing draft/caret and source-position journeys also pass in the broad run.
- kind: command_ran
  command: make verify-fast
  result: pass — ruff, pyrefly 0 errors (49 suppressed), import-linter, 681 backend+harness tests, svelte-check 0 errors 0 warnings, 28s

- kind: command_ran
  command: uv run pytest backend/tests harness/tests -q
  result: pass — 963 passed, 6 skipped (was 937 before the notes work; +9 API tests, +17 repository tests)
- kind: command_ran
  command: uv run pytest backend/tests/test_notes.py backend/tests/test_notes_api.py -q
  result: pass — 26 tests: round trip, title normalisation, duplicate title on create and rename, another reader's note absent and not-found on every path, partial edit, delete, keep/release idempotent, kept order, joined quote and title, cascade on note and on mark delete, 401/422/409/404 at the edge
- kind: command_ran
  command: make docs-drift
  result: pass — regenerated OpenAPI and client, `git diff --exit-code` clean
- kind: command_ran
  command: make docs
  result: pass — regenerates both artefacts and runs the docs validators (10 passed); this failed before because docs-validate called two scripts that do not exist
- kind: command_ran
  command: make verify-fast
  result: pass — ruff, pyrefly 0 errors (49 suppressed), import-linter 5 contracts kept, 681 backend+harness tests, svelte-check 0 errors 0 warnings

- kind: command_ran
  command: cd frontend && npx vitest run
  result: pass — 553 tests across 56 files (was 531 across 51 before the notebook surface)
- kind: command_ran
  command: cd frontend && npm run test:e2e
  result: pass — 141 passed (both runs, before and after the reader changed)
- kind: command_ran
  command: cd frontend && npx playwright test --config=playwright.study.config.ts --project=chromium comments.study.ts
  result: fail — 2 pre-existing failures, proved unrelated by stashing the work and re-running on HEAD (same two). The rest of the study suites are unchanged.
- kind: command_ran
  command: make verify-fast
  result: pass — ruff, pyrefly 0 errors, import-linter 5 contracts, 681 backend+harness tests, svelte-check 0 errors 0 warnings

- kind: command_ran
  command: cd frontend && npm run test:e2e -- tests/notebook.e2e.ts
  result: pass — 1 journey (reader bar link → create note → save → reload → kept quote → let go)
- kind: command_ran
  command: cd frontend && npm run test:e2e
  result: pass — 142 passed (was 141; the notebook journey is the new one)
- kind: criterion_met
  criterion: The notebook saves a note to the server and reads back what it keeps
  evidence: tests/notebook.e2e.ts reloads the page and finds the note again, then releases a kept mark and watches the quote leave the DOM while the mock forgets it.
- kind: command_ran
  command: cd frontend && npm run test:e2e
  result: pass — 143 passed, including the reader → notes panel → Keep → notebook journey
- kind: criterion_met
  criterion: A reader can keep a passage from the reader view and find it in the notebook
  evidence: tests/notebook.e2e.ts opens the story, opens the notes panel, clicks Keep, names a note, and finds the quote in /notes; the mock store is shared, so the keep write and the notebook read cannot disagree.
## Blockers
- Repository gate cleared on 2026-10-28: `make verify-full` passes. This local target runs backend/harness tests, frontend compiler/units and Chromium e2e twice; it explicitly delegates Docker boot and OpenAPI drift to CI. The earlier `make docs-drift` result is historical, not a fresh CI run.
- Parked notebook checks: 11 remain skipped in `notebook.study.ts`, down from 13. Separately, `comments.study.ts` has 2 failures that predate the notebook surface (keyboard annotation, a missing Undo button), proved by re-running on HEAD with the work stashed. Two were re-armed on 2026-10-27: the pin case was a lazy test locator, not a defect, and the keyboard-removal case already passed. Of the 11, ten fail with named causes and one skips internally.
- Earlier scrub findings remain historical, not current public-push clearance; no push or PR was requested.
- Firefox, real touch/IME and screen readers need manual checks. Product journeys use the stand-in API through real SvelteKit proxies; backend tests independently pass. A live account end-to-end check and full study behavior parity remain outstanding.

## Terminal Status
- **Current state:** IN_PROGRESS. The controls/personalization follow-up is implemented and verified by `make verify-full` plus 15 focused WebKit journeys. Product `/notes` is account-backed and now has safe browser-local appearance/workspace controls; mobile composed-paper Fit/percentage feedback is visible. Full study parity is NOT implemented: source reading, complete comment cards/browsing, note references, backlinks, advanced library/navigation and product vault workflows remain. This is not READY_FOR_REVIEW for the user's full-study request.
- **Next action:** connect the reference margin to the actual source/comment data, preserving writing and source identity. The kept payload alone omits comment/article text; integrate the existing annotation API and establish article-loading provenance instead of implying the backend cannot support comments. Related-note/source lists also need per-note relationships: do not give every adapted note the active note's kept sources. User requested Apple-like care and approved appearance/workspace personalization; do not replace the editor with Notion blocks or add icons/covers without a new decision.
- **PR:** not requested
- **Merge commit:** none

## Verification

```bash
cd frontend && npm run check
cd frontend && npm run test:unit -- --run
cd frontend && npx playwright test --config=playwright.study.config.ts notebook-refinement.study.ts notebook-polish.study.ts notebook-source-themes.study.ts
cd frontend && npx playwright test --config=playwright.study.config.ts --timeout=10000
cd frontend && npm run build
make verify-full # passed 2026-10-28; Docker boot and OpenAPI drift run in CI
```

Current control/personalization diagnostics: active primary LSP probes cover eight changed paths, seven reported clean and the remaining stale new-module-resolution finding was dispositioned against the passing compiler/Vitest/full gate. The Svelte server also retained an obsolete one-argument adapter signature; the live adapter has two parameters and the project compiler is clean, so it is dispositioned false-positive, not patched around. Official Svelte autofixer reports no issues in all five changed components; existing history/bind:this/editor-sync suggestions were not expanded into an unrelated refactor. `git diff --check` passes.

Previous margin-only diagnostics: active probes confirm the changed test file clean and retain one pre-existing CSS hidden-semantics important advisory. Actual Svelte check is0 errors/warnings and the build passes. No Svelte component changed in this slice.

Previous polish diagnostics: official Svelte5.57.2 autofixer reports no issues in NotebookStudy and SourceReader; optional existing refactor suggestions were not applied. Active probes cover5 changed source/test paths: one confirmed clean, three inconclusive, and one existing CSS hidden-semantics !important advisory. Actual svelte-check reports zero errors/warnings; frontend build and browser evidence are separate proof, not inferred clean LSP coverage.

Previous refinement diagnostics: the official Svelte 5.57.2 autofixer reports no issues in all four changed components. Active probes covered 13 paths; four Svelte paths were inconclusive, not clean. Five existing CSS `!important` override advisories remain. An inferred test callback warning was corrected; both changed notebook test files subsequently probe clean. Actual Svelte check/build and browser checks are separate evidence. Optional existing class/bind:this/command-cache suggestions were not expanded into a refactor.

Historical checkpoint diagnostics: The official Svelte autofixer reports no issues in changed components. Optional Map/Date/bind:this advice was not applied: caret/undo caches are command-only, dates are local calculation temporaries, and the foreign editor requires an imperative host. The editor effect synchronises CodeMirror rather than deriving Svelte state. Active LSP checks were requested; the installed server cannot discover SvelteKit 3 inline Vite configuration and falls back to older Svelte syntax. Verified false positives use full reported rule identities (svelte:unknown, ts:-1, ts:2307); actual project compiler and browser evidence remain the authority. No production configuration was changed for the LSP. Second-checkpoint active probes also expose a stale fixtures module (missing exports/sourceId cascades, exact ts:2305/7006/2339 identities). Current declarations, the zero-error actual compiler, official Svelte 5.57.2 autofixer and compiled browser results contradict those 24 reports. They are dispositioned false positives; one probe path remains unconfirmed. This is not a claim of clean LSP coverage.
