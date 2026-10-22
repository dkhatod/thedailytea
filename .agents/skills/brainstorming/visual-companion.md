---
name: visual-companion
description: Co-design UI and visual decisions with the user by asking targeted questions and showing real, configurable visual options in the browser, then converging on a decision. Use when the question is about how something should look, feel, be laid out, or move (UI mockups, layouts, navigation, design polish, side-by-side comparisons, diagrams, state machines), or when the user asks for variations, "show me options", "experiment", or hands over a mockup for suggestions. Escalates from a simple mockup to a multi-axis live "lab" with a control panel when taste is the question. Do NOT use for requirements, scope, tradeoff lists, API or data-model decisions (ask in text), or for implementing a finished spec.
---

# Visual Companion

People react to real UI far better than to prose. Use the browser when seeing beats reading,
and stay in the terminal when the answer is words.

## 1. Per-question routing (decide each time, not per session)

Test: would the user understand this better by seeing it than reading it?

- **Browser:** UI mockups, layouts, navigation structure, look-and-feel, spacing, hierarchy,
  side-by-side design directions, diagrams, flowcharts, state machines.
- **Terminal / text:** requirements, scope, conceptual A/B/C choices, tradeoff lists,
  technical decisions, clarifying questions.
- A question *about* UI is not automatically visual. "What kind of wizard?" is conceptual.
  "Which of these wizard layouts feels right?" is visual.

## 2. Read first

- Read every attached or referenced file in full (truncated views hide the middle).
- Keep what already works (copy, motion, structure); build variations around it.
- Fix real defects silently and report them at the end: contrast, focus states, clipping on
  short viewports, missing autocomplete, no reduced-motion fallback.
- If the repo has a reference mockup, read it and match its tone before writing anything.
- Follow any available frontend/design skill for aesthetics.

## 3. Ask before building

- Use the tap-to-answer question tool when available; otherwise numbered options in text.
- 1-3 questions, 2-4 options each. Batch when answers are independent; go one at a time
  when an answer changes the next question.
- Ask about structure and interaction (how the main object is presented, how states change,
  what the variations should explore), not colours.
- End with a multi-select: "what should the variations explore?" Those become the lab's axes.
- Skip anything inferable from the files or conversation. If the user says "I'm open to
  options", turn every option they named into an axis value and build; do not re-ask.
- If the user says "ask me before we do anything", build nothing until they answer.

## 4. Choose fidelity (escalation ladder)

1. **Wireframe or single comparison:** layout/structure questions. Two options in one file
   with a toggle or split view. Keep it simple.
2. **Lab:** taste questions with several independent axes (surface, motion, navigation,
   theme). One page, a control panel, every combination valid.

Scale fidelity to the question. Use real content (plausible headlines, names, data), never
lorem ipsum. Put a short question header on the page so the file stands alone
("Which texture feels most like paper?").

## 5. Build rules

- **One standalone HTML file.** Inline CSS and JS, no build step, no installs.
- **Create with the file tool**, not heredocs or `cat`. Edit existing files with the edit
  tool rather than rewriting them.
- **Write in batches when the file is large.** A full-page mockup with inline CSS and JS
  routinely exceeds a single write call's output budget, and a truncated write silently
  loses the tail. Budget ~15–20KB of HTML per tool call, and if the file will be bigger,
  build it in batches with the placeholder pattern:
  1. `write` the file with the first chunk (doctype, head, CSS, opening of body) ending in
     a marker comment: `<!-- BATCH:N -->`.
  2. Repeat with `edit`: replace `<!-- BATCH:N -->` with the next chunk of HTML plus
     `<!-- BATCH:N+1 -->`.
  3. On the final batch, replace the marker with the closing chunks (script, `</body>
     </html>`) and no marker.
  Keep each batch a coherent unit (one component, one mode, one script section) so a
  retry after truncation re-sends a whole unit, not a half one. Verify at the end that no
  `<!-- BATCH:` marker remains and the JS passes the syntax check.
- **CDNs:** allowed (e.g. Google Fonts), but name each one and why in the hand-off. Surface,
  never veto.
- **Iterate in place.** One file per mockup; git is the history. Only in environments with
  no repo (plain chat) use `-v2` suffixes so rounds stay comparable.
- **Naming:** semantic (`reader-nav.html`); `study-` prefix for explorations that aren't
  decision artifacts.

### Lab panel
- Fixed, collapsible `<details>`; one row per axis, 2-5 pill buttons, `aria-pressed` on the
  active one. Closed by default on narrow screens.
- Max ~7 axes in round one. Group: Layout, Navigation, Surface, Motion, Theme/Time.
- Every axis independent; test the corner combinations.
- Defaults are your best guess. Include a "Current" option on any axis that changes
  something they already had.
- **"Copy my picks"** button writes the state as JSON to the clipboard so the user can paste
  exact settings into the terminal as feedback.
- Repo mockups may persist panel state in localStorage (try/catch, handle empty). Never in
  claude.ai artifacts.

### Wiring
```js
const st = { pres:'stack', nav:'tear', edge:'deckled', tone:'bright', time:'auto' };
function apply() {
  root.dataset.pres = st.pres;                        // structural -> data-* + CSS selectors
  stage.style.setProperty('--edge-filter', EDGE[st.edge]); // visual parameters -> CSS variables
}
```
- Set per-variant variables as **inline styles** on the element; a stylesheet rule on that
  element otherwise beats a value inherited from a parent.
- Generate textures procedurally (SVG feTurbulence/feDiffuseLighting into a data URI) so
  coarseness, light angle and depth are parameters. Re-centre lit output on white
  (slope/intercept) so `multiply` adds tooth without greying. Size lit textures to the
  element instead of tiling them (tiling shows seams).
- Edge effects on a `::before` underlay via `filter: url(#svg)`; grain on `::after` with
  `pointer-events:none`, so text stays crisp between the layers.
- Multi-state navigation: one `go(state)` that dispatches on the current mode (tear, tabs,
  flip, fade), with an `animating` guard.
- Theme/time backdrops: a `::before` overlay driven by a `--light` variable per mode; keep
  the focal object above it.
- **Make every state reachable** (errors, success, loading, empty) with obvious fake rules
  (e.g. password `teatime` succeeds) and tell the user the rule.

### Baseline quality (always, unrequested)
Visible `:focus-visible`, AA contrast on small text, labels tied to inputs, `autocomplete`,
`prefers-reduced-motion`, no horizontal scroll, no clipping on short viewports.

### Verify
Syntax-check inline JS (e.g. `new Function(js)` in node). If you haven't seen it rendered,
say so; never claim visual results you didn't check.

## 6. Hand-off, then stop

End your turn after:
1. The file path (or file link in a chat environment).
2. A short summary of what's on screen and, per axis group, what the options are and your pick.
3. Any demo rules (credentials, triggers) and any CDNs loaded and why.
4. Defects you fixed.
5. One ask: "Open it, play with the panel, then paste Copy my picks and tell me what felt off."

Their terminal reply (plus pasted picks) is the feedback channel. Keep under ~25 lines.

## 7. Iterate and converge

- Edit the same file. Remove rejected options; add axes only where feedback opened a new
  question. Each round has fewer, finer options ("fine / finer / finest"), not more panels.
- Move to the next question only when the current step is validated.
- When the question returns to words, say so: the browser is no longer needed.
- On commit: bake the chosen state in as defaults, delete the panel and unused option code,
  keep only the chosen variant's CSS, and report what was removed. Keep the lab as a
  `study-` file if the user wants a fallback.
- Offer the next states (errors, empty, loading, forgot password) in the chosen style.

## 8. Cleanup

Mockups are committed artifacts, not session trash. At the end, tell the user which files
are decision artifacts (keep) and which are throwaway studies (candidates for deletion).
Delete only with their go-ahead.

## 9. Project config (edit per repo, or move to CLAUDE.md)

- Mockups live in `docs/mockups/` and are committed.
- Quality and tone reference: `docs/mockups/reader/newspaper-2x2-zoom.html` (real content,
  print-grade typography, no framework dependencies). Read it first.

## Anti-patterns
- Showing a visual for a question that's really about scope or tradeoffs.
- Asking five questions, or asking about things visible in the files.
- Building one best guess and defending it.
- Variations that differ only in colour; vary structure, material or motion too.
- Panels so large the user can't tell what changed.
- Accumulating `-v2`/`-v3` copies in a repo.
- Rewriting working code the user didn't ask to change.
