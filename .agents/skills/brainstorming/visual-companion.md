# Visual Companion Guide

Browser-based visual brainstorming companion for showing mockups, diagrams, and
options. No server, no tooling: you write standalone HTML files into
`docs/mockups/`, the user opens them in their browser, and feedback comes back
in the terminal.

## When to Use

Decide per-question, not per-session. The test: **would the user understand this
better by seeing it than reading it?**

**Use the browser** when the content itself is visual:

- **UI mockups** — wireframes, layouts, navigation structures, component designs
- **Architecture diagrams** — system components, data flow, relationship maps
- **Side-by-side visual comparisons** — comparing two layouts, two color schemes,
  two design directions
- **Design polish** — when the question is about look and feel, spacing, visual
  hierarchy
- **Spatial relationships** — state machines, flowcharts, entity relationships
  rendered as diagrams

**Use the terminal** when the content is text or tabular:

- **Requirements and scope questions** — "what does X mean?", "which features
  are in scope?"
- **Conceptual A/B/C choices** — picking between approaches described in words
- **Tradeoff lists** — pros/cons, comparison tables
- **Technical decisions** — API design, data modeling, architectural approach
  selection
- **Clarifying questions** — anything where the answer is words, not a visual
  preference

A question *about* a UI topic is not automatically a visual question. "What kind
of wizard do you want?" is conceptual — use the terminal. "Which of these wizard
layouts feels right?" is visual — use the browser.

## Where Files Go

All mockups live in `docs/mockups/` — committed, so the team can open them too.
`docs/mockups/newspaper-2x2-zoom.html` is the reference for quality and style:
read it first if you haven't, and match its tone (real content, print-grade
typography, no framework dependencies).

## The Loop

1. **Write a standalone HTML file** to `docs/mockups/<name>.html`:
   - Full document: `<!DOCTYPE html>`, inline `<style>`, inline `<script>` if
     needed. No build step, no dependencies that require installation.
   - External CDNs (e.g. Google Fonts) are allowed, but present them: in the
     handoff message, name each CDN the file loads and why. The user decides.
     Never let the rule block a mockup — surface it, don't veto it.
   - Semantic filenames: `edition-layout.html`, `reader-nav.html`
   - Use your file-creation tool — never cat/heredoc (dumps noise into terminal)
   - For side-by-side comparisons, put both options in one file with a simple
     toggle or split view

2. **Tell the user what to expect and end your turn:**
   - Give the file path (e.g. `docs/mockups/edition-layout.html`)
   - Give a brief text summary of what's on screen (e.g. "Showing 2 layout
     options for the edition page")
   - Ask them to open it in a browser and respond in the terminal

3. **On your next turn** — after the user responds in the terminal:
   - Their terminal message is the primary (and only) feedback channel

4. **Iterate in place** — if feedback changes the current mockup, edit the same
   file. One file per mockup; don't accumulate `-v2`/`-v3` copies. The final
   version is what gets committed. Only move to the next question when the
   current step is validated.

5. **Unload when returning to terminal** — when the next step doesn't need the
   browser, say so in text. There is no stale browser tab to clear; the file
   just sits in `docs/mockups/`. When the next visual question comes up, write
   (or extend) a mockup and point the user at it again.

6. Repeat until done.

## Writing Mockups

- **Scale fidelity to the question** — wireframes for layout, polish for polish
  questions
- **Explain the question on the page** — a short header ("Which layout feels
  more professional?") so the file makes sense on its own
- **2-4 options max** per mockup
- **Use real content when it matters** — for a newspaper layout, use plausible
  headlines and bylines, not lorem ipsum. Placeholder content obscures design
  issues.
- **Keep mockups simple** — focus on layout and structure, not pixel-perfect
  design
- **Self-contained interactivity** — if options need to be clickable or toggleable,
  write plain inline JS; no libraries

## File Naming

- Semantic: `edition-layout.html`, `reader-nav.html`, `source-config.html`
- One file per mockup; iterate by editing, not by versioned copies
- Prefix with a topic when a mockup is a study, not a decision artifact:
  `study-typography.html`

## Cleanup

Mockups are committed artifacts, not session trash. At the end of the
brainstorm, tell the user which files in `docs/mockups/` are decision artifacts
(worth keeping) and which are throwaway studies (candidates for deletion).
Delete throwaway files only with the user's go-ahead.
