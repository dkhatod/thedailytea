# ADR-0088 amendment 31: a face is a style row, and the mood is a stated contract

- **Status:** accepted (manager, under the owner's grant of 1 December 2026; DECISIONS-LOG D14)
- **Date:** 2026-12-01
- **Amends:** ADR-0088 (`docs/adr/0088-the-curated-engine.md`), and by reference amendment 11
  (art direction) and amendment 25 (the style's fragments)
- **Related:** `docs/art-direction.md` §1 and §8, `docs/style-authoring.md` §5 and §6,
  `docs/composition-engine.md` (reason codes), ORDER.md C3 and C4

## Context

`docs/art-direction.md` §8 says a movement may bring its own display faces and that every face
is a style row. The engine could not do it. The nine reader families were hard-written in
`frontend/src/lib/curated/curated-fonts.css`, and `Primitive.svelte` and `Page.svelte` named the
body family in five places. A style's `fonts` map named a cut and a file, and nothing else:
no licence, no bytes, no role, no scope. So a second look could not bring a title face, and a
licence review had no row to read.

§8 also says the paper measures the day's mood and states it as a reason. No contract existed,
so a shape that reads the mood would have needed a rewrite when the measurement lands.

## Decision

1. **The face row is the style's own, and it states what a licence reviewer asks.** `fonts` in
   `styles/magazine/faces.json` holds one row per cut: `file`, `metrics_id`, `family` (the text
   or display scale), `typeface`, `licence`, `bytes`, `weight`, `opsz`, `roles` and `scope`. A
   cut is one static instance: the file carries the weight. `metrics_id: ""` means declared and
   unmeasured, and `check_style_fonts` still refuses a type role that prints it.
2. **A role resolves to a cut through the style.** `faces.roles[scope][role]` states it, for six
   roles: `display`, `numeral`, `billing`, `native`, `body`, `furniture`. The `house` scope states
   every role; a movement states only the roles it brings. `faces.fallback` is the tail of every
   stack. `contracts/faces.py` holds the rows, the lookup (`face_cut`) and the refusals.
3. **The house hand is pinned by a refusal, not by a convention.** `body` and `furniture` belong
   to the `house` scope. A style that states one in a movement's scope does not load:
   `faces.house_hand_pinned`, with `{scope, role, cut}` in `params`, the file and key in the
   message, and the fix. `Reason.kind` gains `faces` and `mood`, so a refusal states the same
   `{kind, code, params}` shape as every other reason.
4. **The reader's sheet is generated from the rows, and nothing else authors it.**
   `scripts/export_faces.py` writes `curated-fonts.css`: one `@font-face` per cut (family
   `curated-<cut id>`) and one variable per role per scope (`--curated-face-<role>`,
   `--curated-face-<scope>-<role>`). `Page.svelte` sets the four movement roles from
   `page.section`; `body` and `furniture` print through the house variable and are never
   overridden. A byte-identity test fails when the file and the style disagree.
5. **The Watching movement brings two faces.** `archivo-narrow-600` fills display and numeral,
   `archivo-narrow-400` fills billing, and `shippori-mincho-kana-400` fills `native`. All three
   are OFL-1.1, self-hosted, and made by `scripts/instance_curated_fonts.py` with a committed
   width table. The Mincho is cut to `kana` because the whole face is 8,677,284 bytes and the
   JIS X 0208 kanji set is 2,612 KB as one file: a kanji title needs a `unicode-range` split or
   a per-edition subset, and that is not built.
6. **The mood is a contract with a neutral default.** `mood.json` states `saturation`,
   `density` and `playfulness`, each between 0 and 1, and a code. `Style.mood` defaults to the
   neutral row, so every shape reads `style.mood` today and no shape needs a rewrite when the
   measurement lands. `Mood.reason()` states `{kind: "mood", code, params}` with the numbers.

## Consequences

- `Style.fonts` keeps its name and its 20 callers, so a cut's identity in the plan is unchanged.
  The row model moved to `contracts/faces.py` and `Font` is re-exported: one shape, one module.
- `styles/magazine/paper.json` no longer states `fonts`; the fragment order puts `faces` first.
- A page's faces now come from data. The falsifier in `backend/tests/test_curated_faces.py` adds
  one face row and one role mapping to a fixture style and reads the grown sheet: no engine and
  no component line changes.
- The tail of every stack now names a Mincho before a gothic, because the `native` role needs it
  and the paper is a serif paper. An ideograph on a page therefore draws in a Mincho. No body
  text changes.
- The house hand still sets no Japanese itself: `faces.roles.house.native` is the empty cut, so
  the platform's face draws it. A house Mincho is a row, not code, when the owner rules one.
- Not built: the day's measurement (Layer 4), a width table for a kanji title, and a per-section
  scope for a subsection that prints in its own type (`watching.youtube` resolves through
  `watching` until its own scope row lands).
