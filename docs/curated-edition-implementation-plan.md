# The curated edition: implementation plan

**Status:** accepted direction; §0 is current (1 December 2026). §1–§10 are the November plan (TASK-DK0363,
TASK-DK0366), archived 17 December 2026 to `docs/archive/curated-edition-implementation-plan-2026-11.md`; where they disagree with §0, an accepted ADR or `art-direction.md`, those win. Not an ADR. The design is `docs/curated-edition-design.md`. The pages are specified in
`docs/curated-edition-page-kit.md`. The target is `docs/mockups/curated-edition/magazine.html`.

**How to read the marks.** *(decided)* is the owner's decision. *(proposed)* is this plan's
recommendation and is open to change. *(to verify)* depends on a fact about the code that
has not been confirmed yet.

## 0. The Edition 1 milestone (owner, 1 December 2026)

Edition 1 is the first edition the paper prints with every section present and correct. Some
sections are plain. It is done when all of these hold:

| Gate | What must be true | Where it is decided |
|---|---|---|
| Sections | Cover, contents, News, Anime, YouTube, the Local agenda, Long reads, More and the colophon print on every real night with no refusal. An item prints once. A News article prints on two pages at most. A desk page prints only its own items, and no desk ends in a half-empty list. | this section, ADR-0117, design §13 |
| News | A calm read: pictures where the author placed them, the opener bleed, a modest pull quote in the flow, the article's accent drawn in ink, a drop cap in its own lines (no letter prints over another), an end mark, no other story on a reading page; neighbouring pages differ in shape. | `art-direction.md` §9, ADR-0113 |
| Anime | The diptych prints at PRINT on paper and on the phone; a poster takes the full width when no native title exists, and prints at its largest sharp rendition. | ADR-0114 (later forms), ADR-0116 am.01 |
| YouTube | The desk prints on the Watching plane: a feature presentation and a wall of screens sized by running time, negotiated against each picture's crop envelope; no screen below the legibility floor; no lettering cut. | design §13, ADR-0121 |
| Colophon | The paper's making-of: its inks, its numbers and its decisions in charts a general reader understands, each under a one-sentence headline. | ADR-0119 |
| Engine | Every form, style and contract change lands with a parameter test and a second-consumer test; every taste number is style data; every choice states its reason and parameter. | ADR-0121, `AGENTS.md` |
| Pictures | A crop keeps a trusted subject or prints the picture whole; it never cuts burned-in words. | ADR-0116 |
| Text | No source chrome (pointers, credits in captions) reaches the page. | `picture-facts.md` |
| Cover | No hole at the foot. | ADR-0115 |
| Tests | 0 failing tests, slow tests included. | `testing-and-deployment.md` |
| Nightly | The 05:30 edition composes with the current engine; every printed picture is drawn or named, and every broken invariant is stated as a finding on the page plan. | ADR-0117 |
| Finish line | Three real mornings that the owner marks PRINT with no hand-tuning. | — |

Before the Edition 1 run: a model bake-off on the paper's own pictures (it improves what pictures offer, not layouts), the colophon's charts, and the edition's invariants in one place (ADR-0117). After Edition 1, in order: an anime art source keyed by the AniList id (logos, transparent character
art, key art, episode stills), a model bake-off on the paper's own pictures, the Anime form family
(ADR-0114), the shot list and the upscaler for every desk (ADR-0116), YouTube's lead frame as
material, the News loupe, pair, strip and duotone, reading the words in a picture, then the timeline,
the photo essay, the thread, the mosaic and the collage cover.

## 1. The problem, stated plainly

Archived 17 December 2026 to [the November plan](archive/curated-edition-implementation-plan-2026-11.md): §§1–10 are history only.

## 2. Five decisions that shape everything

### 2.1 The composer is the typesetter. The reader is the press. *(proposed)*

### 2.2 The page plan is a display list. *(proposed)*

### 2.3 Boxes, glue and penalties. *(proposed)*

### 2.4 Designers write sections and limits. The engine pours and fits. *(changed 15 November 2026; proved in the browser)*

### 2.5 Four parts, four contracts. *(decided in design §13; detail proposed)*

### 2.6 The fonts are fixed files, measured once. *(proposed, TASK-DK0366)*

### 2.7 The frame is part of the style. *(proposed, TASK-DK0366)*

### 2.8 Where the engine lives. *(proposed; the ADR decides)*

### 2.9 The page plan is accessible text. *(proposed)*

### 2.10 Contract rules for step 0. *(proposed, TASK-DK0366, from a cold read)*

## 3. What a block is, in the engine

## 4. Pictures

## 5. Steps

### Step 0a. The specimen book: the creative work, before any engine *(owner: do the heavy creative work first)*

### Step 0. Contracts and the ADR

### Step 1. The walking skeleton: one article, typeset on the server, drawn by the reader

### Step 2. The magazine style as data

### Step 3. Facts from real sources

### Step 4. The editor pass

### Step 5. The product path *(revised 15 November 2026, ADR-0089)*

### Step 6. The reader's choices and the new paper settings

### Steps 7 and 8. The phone, as the second style *(owner, 15 November 2026)*

### Removal can start early *(decided: larger removals are allowed on this branch)*

### Step 9. Cut-over and removal

### Step 10. Learning

## 6. How we know it is beautiful

## 7. What the reader can change

## 7a. What the code already gives this plan

## 8. Decisions to make at step 0

### 8.0 The owner's answers, 15 November 2026 *(owner)*

### 8.1 The questions as first asked

## 9. Risks

## 10. What this plan does not include
