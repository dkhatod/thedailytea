> **Expired on 13 November 2026.** This document describes the previous composition
> direction, which the owner has retired. It is kept as a record. Do not use it to
> design or build. The current direction is `docs/curated-edition-design.md`.

# The paper engine: a commission, a critic, and a board

> **Status:** workbench prototype, January 2027. Nothing here changes the published
> contract. `docs/paper-page-design.md` and `docs/editorial-direction.md` remain
> authoritative. This record says how the composition engine is aimed, so the work
> that replaces the current composer argues with a plan instead of a feeling.

## The gap the engine has to close

The current composer is a **fitter**: an ordered queue of blocks goes into the next
hole on a 12-column sheet that fits, and the edition reports what it could not
place. Judged by waste, it does well. Judged as a newspaper, it fails for a reason
no amount of fitting fixes: **a page is a packing result, not a decision.** Every
page can be full, correct and interchangeable, and that is exactly what the owner
saw.

`docs/editorial-direction.md` asks for three things a fitter cannot express: one
voice per edition, one bold gesture with quiet neighbours, and emphasis that
follows the material. All three are properties of a *sequence*, not of a page, and
a page-at-a-time fitter cannot see a sequence.

## The four objects

The engine is four objects, in strict order. Building them in another order is how
procedural papers become consistently mediocre.

1. **The commission** — what this paper is for today, in one sentence, authored by
   a person. Not a theme and not a template: an intent plus the material it applies
   to (`voice.py` surveys the issue; a look is the hand that draws it).
2. **The grammar** — what a page is allowed to be. Seven roles, each earned from
   material and each recorded with a reason: `arrival`, `immersion`, `contrast`,
   `quiet`, `second-moment`, `close`, and `whole` for a one-page edition
   (`roles.py`). A role is the page's job; a device is how it is drawn. The pair is
   the page's archetype, and an archetype that cannot be earned is not claimed.
3. **The critic** — what a reader would say, in sentences (`critique.py`). The
   judge answers "is it sound" with pass or fail. The critic answers "is it worth
   reading, and what is wrong with it" with a named fault, the pages that carry it,
   and a sentence a person can disagree with. Praise is the same shape as blame, so
   a candidate wins on named strengths and not merely on fewer deductions.
4. **The board** — the question, with the evidence attached (`board.py`). Every
   candidate composed from the same material, ranked, each opened at the page the
   critic blames hardest, with the claim written beside the drawing and a verdict
   slot under it. The verdict leaves the board as data: `{verdict, note}` per
   candidate, the shape `curation.py` already stores.

## Why the criticism is in sentences

A score cannot be argued with, so it gets accepted or ignored. A sentence can be
refuted, and refuting it is how the weights get better. This is the same discipline
as the ledger: every decision carries a structured reason, and a decision without
one is refused. The critic extends it to appearance — a fault that cannot say which
page it happens on is not yet a fault.

The vocabulary is deliberately small, and every term is already fought for by a
rule, an ADR or the owner's words:

| term | the claim | weight |
|---|---|---|
| `unled` | the widest story does not open the page, so nothing leads it | −30 |
| `hollow` | the page ends short of the foot and does not say why | −22 |
| `crowded` | four headlines compete on one sheet | −26 |
| `orphaned` | a story's last part is one or two blocks: the turn bought a paragraph | −32 |
| `monotone` | two pages do the same job with no change of pace | −40 |
| `shouted` | two pages in a row give pictures the whole gesture | −48 |
| `flat` | the edition uses fewer than three page jobs | −38 |
| `unended` | the paper stops rather than closes | −44 |
| `led`, `one-gesture`, `immersed`, `closed`, `changed-pace` | the things a paper earns | +8 … +30 |

Two rules keep the critic honest, and both are tested:

- **A run of pages over one story is a measure kept, not monotony.** Three quiet
  pages of one long read is the reader inside a story. Two quiet pages about
  different stories is a paper with no pace.
- **A fault cites pages.** The sentence names the story when the scenario holds it.

## What the first board showed

The harbour issue, three hands (`book-quiet`, `conversation`, `expressive`), one
stance (`daily`). Every candidate blamed **page 7** for the same thing: *“A small
theatre bets on a very long play” ends in 2 blocks on page 7.* Two of the three also
blamed **page 6** for putting a wide story under two narrow ones.

The finding that matters for the overhaul is not the faults. It is that **three
different hands produced the same decisions**: different ink, the same sequence.
The look parameterises the drawing, not the page choices. Until a hand can change
*which page a story gets*, the engine has one paper with several typefaces, and the
owner's review cannot tell the hands apart.

## The order of work

| step | what | why this order |
|---|---|---|
| 1 | grammar (roles + devices) and the critic | a scorecard with no grammar ranks nothing |
| 2 | make the look reach the decisions: weights over roles, devices and boundaries | the board cannot compare hands that decide the same way |
| 3 | the commission: one sentence to a stance | taste enters as data, not as an edit to the planner |
| 4 | goldens: freeze editions worth keeping, record role sequence and scores | appearance becomes a regression test, not an argument |
| 5 | promote into `backend/app/composition/` behind one plan contract | the reader and the print sheet then render the same decisions |
| 6 | the reader port, with the page-model ADR | the only step that needs a reserved seam |

Steps 1–4 are invisible in the product on purpose. They let the engine get good in
the workbench without a user-visible change to defend, and they hand the ADR in
step 6 an engine worth porting instead of a prototype.

## Non-goals

No LLM decides a page, a role or a picture's worth: `docs/editorial-direction.md` forbids
a visible reason the system cannot support, and a model that cannot be quoted cannot
carry a reason. No new page contract in this work. No automatic promotion of an
edition's appearance into the archive contract; that is step 6's ADR.

## Proof

- `test_experimental_critique.py` — a fault always cites a page; a narrow story
  beside the lead is not a fault; a wide story under a narrow one is; a run over one
  story is not monotony but a run over two stories is; a one-block tail is an
  orphan; two gesture pages in a row shout; a real composed edition is criticised
  without a traceback and compares on sentences.
- `test_experimental_board.py` — a card opens at the page the critic blames; the
  board names the story it blames; the board writes its page and a verdict stub; an
  empty verdict is not a verdict.
- `make verify-fast` as usual; the workbench suite is 363 tests.
