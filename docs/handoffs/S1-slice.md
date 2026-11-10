# S1 · One end-to-end slice: a lead and a real continuation

**Before you start:** `AGENTS.md`, `docs/adr/0072-…` (§6, §6a), `docs/paper-stance-build.md`,
`harness-local/agents/README.md`. Inline method: the four ambitious questions, three lines of
abstract thinking, a six-bullet plan, and **TDD** (test first, watch it fail).

## Why this task exists

The engine's vocabulary — seven archetypes, a banker, a sequence pass — is a **proposal**.
Building it before one trustworthy page exists is how a framework gets frozen before it is
tested. This slice produces that page, and its continuation, and uses them to decide what the
engine must be able to do.

## The slice, exactly

1. **One frozen story** from `harness-local/freeze/` (prefer `long-read`), with its source
   ranges and image identities intact. Traceability is not optional: every displayed range
   maps to the frozen input.
2. **An opening page and a continuation** — the continuation is as important as the opening.
   The reader must be able to keep reading across the page break.
3. **A small intent contract** (v0), deterministic and source-backed:
   - which item leads, and the provenance of that choice;
   - candidate sentences for emphasis (verbatim, with the range they came from);
   - candidate figures (a number the item states, with its clause);
   - a **reason to use or to withhold** each device, as `{kind, code, params}`;
   - a constraint list: no invented text, no duplicated body, no lost range, preserve context.
   It may say "withhold the gesture": a plain, dignified page is a valid outcome.
4. **A narrow plan** — not a framework. The smallest structure that can express the two pages.
5. **A renderer path**: prefer the real reader; if its seam is not ready, an explicitly
   labelled intermediate renderer, and say which one drew it.

## Acceptance (the outside judge)

1. **Traceability**: each displayed source range and image occurrence maps to the frozen input;
   nothing invented, nothing duplicated, nothing silently omitted.
2. **A real continuation**: reading proceeds beyond the opening; the break is honest.
3. **Intent with uncertainty**: every device used *or withheld* carries a structured reason;
   no claim that a deterministic heuristic understands the article.
4. **Legibility at the actual scale**: 15px body in the model is not proof — test the real
   interaction at 1440 and 390, and say what the phone actually renders (the reader scales the
   sheet; a scaled sheet can be unreadable while technically correct).
5. **Variation without a quota**: run the same slice on a **sparse** and an **image-heavy**
   snapshot. Either may refuse a gesture or use a quiet page. No page is required to carry a
   quote, a picture or a dramatic front.
6. **Provenance**: state which path rendered it, what was measured, viewports, and what still
   needs the owner's visual verdict.
7. **A decision from evidence**: end with `docs/studies/slice-s1.md` naming what the engine must
   be able to do, what the slice proved, what it did not, and which abstractions are now earned.
   Do not turn S2 into a renamed checklist.

## The reference, used correctly

`docs/studies/directions.html` (the Broadside sheet) is an **art-direction reference, not a gold
standard**. It contains nine copies of one paragraph and 10.5px body text; matching it exactly
would reward repetition and a density the reading floor rejects. Use it to judge hierarchy,
character and editorial impact — not pixel parity. A mismatch may come from the material, the
selection, the fonts, the renderer, the grammar or the reference itself; the report must say
which one it believes and why.

## Rules

- **Do not build the seven archetypes**, the banker or the sequence pass. If the slice needs a
  second page type to be honest, add it and say so.
- Keep the legacy composer untouched. Keep the reader's views.
- Browser: headless first; headful only when the interaction genuinely needs it, and say why.
- **Ask the supervisor, do not guess** (`ask_user_question`, up to three, each with a
  recommendation).
- Run `make verify-fast` once and report it; do not run `make verify-full`.
- **Time box: 45 minutes.** Stop and report what the slice proved so far.

## Report back

1. The two pages, captured at both widths, with the path that rendered them.
2. The intent contract, in the shape it was implemented, with one real example of a device
   **withheld** and why.
3. Traceability: ranges displayed, ranges in the source, picture occurrences — counted.
4. The sparse and image-heavy runs: what changed, and what was refused.
5. `docs/studies/slice-s1.md`: what is earned, what is not, what the engine must be able to do.
