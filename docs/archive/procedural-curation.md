> **Expired on 13 November 2026.** This document describes the previous composition
> direction, which the owner has retired. It is kept as a record. Do not use it to
> design or build. The current direction is `docs/curated-edition-design.md`.

# Procedural curation: how a page is designed, not filled

**Status:** design note, November 2026. Records a direction for turning the four studio
visions into a composer. It does not change a contract, add a setting, or approve a page
shape. `docs/paper-page-design.md` and the ADRs remain authoritative where they specify
behaviour.

**Status of this note.** Everything below is a proposal. The current prototypes are four
hand-authored sequences around selected stories; they demonstrate a look, not a working
curation system. Where this note and the code disagree, the code is what exists.

**Question.** The visions show four voices a paper could have. They do not yet show how
the paper *chooses* one — and the honest risk is that "procedural" produces a fifth,
flatter voice: every edition the same slots, filled by the same rules, with a colour
change standing in for character.

## What a curated page actually is

A printed page is not a container with regions. It is an **argument about one piece of
material**: this story deserves the top half; this picture is the subject; this list is
the remainder; this page is allowed to shout because the last three were quiet. Three
things make that argument, in this order:

1. **The material's own shape.** How much text, how many pictures, what their aspects are,
   whether the source wrote captions, whether it is one subject or a digest. The material
   constrains what a page can be before any design decision is made.
2. **The page's job in the edition.** Opening, continuation, department, close. A
   continuation must not compete with the opening; a close must spend what is left.
3. **The moves available to the voice.** A move is a designed gesture with typed
   requirements: `wall` needs a short headline; `plate` needs a picture that can fill the
   measure; `strip` needs two or more pictures that read as pictures; `index` needs a
   whole edition; `field` needs a sentence worth setting at 52 px; `mark` needs the
   edition's counts.

A template is a page with fixed slots. A curated page is a **sentence in a grammar**: the
moves are chosen for this material and this position, and the choice is recorded with a
reason.

## Why the four visions are the right kind of evidence

Each vision is a small grammar, not a skin:

| vision | moves it owns | what it refuses |
|---|---|---|
| Broadside | wall, reversed column, placard index | pictures as the page's argument |
| Ledger | index rail, plates page, audit page, remainder | a page without a countable fact |
| Spread | plate, colliding headline, colour field, strip | quiet pages that do not read |
| Signal | cover mark, wide measure, quote as structure | ornament that claims nothing |

That is why "pick a direction" is a real decision and "pick a theme" is not. The moves
differ; the tokens only carry them.

## The procedure

Five passes, each of which can refuse:

1. **Read the material.** For each item: text length, block kinds, picture count,
   picture aspects (already recorded by `image-aspects.mjs`), whether captions exist,
   whether the source has a deck, and the item's shape (single subject, digest, list).
   Output is a material profile, not a layout.
2. **Assign roles to the edition.** Which item opens, which continues, which is a
   department, which closes. Each role is a reason with parameters, not a slot index:
   `opening` because it is the longest read and carries a landscape plate; `department`
   because it is a digest.
3. **Choose moves per page.** A move is admitted only if the material satisfies its
   requirements: `wall` needs a headline of at most six words; `plate` needs a picture
   whose aspect can fill the measure; `strip` needs two distinct pictures; `field` needs
   a sentence between 90 and 190 characters. When no move applies, the page falls back
   to the plain reading page — air is the fallback, never the design.
4. **Compose and measure.** The chosen moves print in a fixed order with measured boxes.
   The measurement loop is the one already in `measure-study.mjs`: content against the
   sheet, elements below the foot, overflow inside a column box, pictures whose drawn box
   departs from their aspect. A page that fails is recomposed, not shipped.
5. **Critique the sequence.** Before publication, the edition is judged as a sequence:
   one loud page at most, no two adjacent pages with the same opening move, the close
   spends its remainder, no picture repeats, no excerpt pretends to be an ending.

Each refusal is a structured reason (`{kind, code, params}`), the same contract the
composition engine already uses. A reader can then be told *why* a page looks the way it
does, which is the difference between curation and decoration.

## The scarcity rule

The temptation is to give every page a move. That is how a paper becomes a template: each
page is expressive in the same way, so none is memorable. The rule that keeps a
procedural paper from flattening is **scarcity**:

- one loud page per edition (`turn`), already in `docs/paper-page-design.md` rule 11;
- one picture-led page per edition (`picture-lead`), already rule 5;
- these pacing rules are experiments with a stated shape, not laws for every edition: a
  paper of ten stories and a paper of one story are not paced the same way;
- one gesture per page: a wall *or* a plate *or* a field, never two;
- a quiet page is the default and does not need a reason; a loud page does.

Scarcity is also what makes the voices differ. The Spread can afford a colour field
because its reading pages are plain. The Ledger cannot spend a field, because its subject
is the count; it spends the boldness on a page that prints no story at all.

## What is derived, not chosen

Some design decisions should come from the material rather than a rule of taste, because
derivation is what makes an edition feel made for its occasion:

- **The mark.** The Signal's rings are the number of stories; the bars are block counts.
  A derived mark cannot lie about the edition, and it changes every day.
- **The strip's height.** It is solved from the pictures' aspects so the row fills the
  measure: the material decides the height, the designer decides that there is a strip.
- **The plate's fate.** A picture that can fill the measure becomes a plate; one that
  cannot becomes a picture with text beside it, or waits for the next page. That is a
  material fact, not a preference.
- **The measure of a page.** Three columns where the text is long, two where it is short,
  one where the page is a placard.

## What must never be procedural

- **A caption.** A picture without a source caption gets no invented one. The corpus
  fills alt text with the story title; printing that is a lie about the picture.
- **A standfirst.** A deck borrowed from the body repeats a sentence the reader is about
  to read; a paper that does this looks machine-set.
- **An ending.** A page that prints an excerpt says so. "End" belongs to a story that
  actually ended.
- **A promise about the material.** A cover that says "10 stories" must have ten; a mark
  that counts rings must count stories.

## The open question the owner must answer

Does an edition get **one voice for its lifetime** (chosen from the material at
composition time and frozen with the edition), or **one voice per occasion** (the reader
can ask for a quieter or bolder paper)? The visions support the first. The second needs a
setting, a way to explain it in one sentence, and a rule for what happens to archived
editions. `docs/editorial-direction.md` records that the owner preferred one edition-wide
voice; until the owner says otherwise, treat that as the answer and keep the choice out of
the UI.
