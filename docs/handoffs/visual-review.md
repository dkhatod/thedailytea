# The visual review loop

Visual work is not accepted by a subagent's opinion. It is accepted by **the owner's eyes**
on a packet the manager assembles. This file defines the packet, the questions the owner
answers, and what happens to the answer.

## Who does what

| role | responsibility |
|---|---|
| **subagent (implementer)** | produces the artifact, the captures, and the stress-test line; never declares it good |
| **manager (the vision holder)** | checks provenance and evidence, assembles the packet, presents it, records the verdict, converts taste into a task |
| **owner** | looks at the packet and answers five questions; owns taste, settings, and any seam decision |

A subagent may say "this is ready for visual review". It may not say "this looks good".

## Captures happen at gates, not per change

A subagent does **not** capture screenshots as part of a fix. The proof of a fix is a test, a
measured number, and the ledger. Images are made for **review gates only** — two per gate, not
per page and not per pass:

| gate | what to capture |
|---|---|
| the owner's visual pass | the opening and one representative continuation, each width |
| a claimed visual change | before/after of the same page, same width |

If a fix's claim needs an image this pass, the report says `Viewed: not viewed in this pass` and
the visual question moves to the gate. Capture loops are the single biggest time sink we have had.

## Review images: WebP, small, and separate from the evidence

Attaching a 1.6 MB PNG to a review is useless — the reader cannot open it. Two artefacts per
page, with different jobs:

| artefact | format | size | job |
|---|---|---|---|
| evidence | **PNG**, full size | as captured | stays on disk, hashed, cited in the report |
| review | **WebP**, ~620–760 px wide, `-q 45` | target **under 100 KB**, ideally under 40 | the thing a human actually looks at |

```bash
cwebp -quiet -q 45 -resize 760 0 page-01-a4.png -o review-p01.webp
```

A tall continuation page compresses badly at that width; crop to the top 1400 px *and* ship the
full-size WebP, or split it into two review images. Never downscale the evidence: the review image
is for eyes, the PNG is for the record.

**A 100 KB WebP can still be rejected by the image reader.** Produce two review files per page:

| file | size | use |
|---|---|---|
| `review-pNN-top.webp` | top ~1000 px, ~620 wide, target **under 16 KB** | the one that reliably attaches |
| `review-pNN.webp` | full page, ~760 wide, under 100 KB | detail, when the reader accepts it |

If you cannot open the image, say so and write *"the DOM and measurements say X; I have not
visually judged it"* — never that the page is inviting or beautiful.

## The packet (what a subagent must produce)

For every visual change, in `harness-local/review/<task>/`:

1. **Captures**, full page, no crop:
   - A4 at **1440 wide**, one file per page;
   - phone at **390 wide**, one file per page;
   - for a change, **before** and **after** of the same pages, same viewports.
2. **The stress line** for the sheet or edition, pasted verbatim:
   ```
   over 0px · smallest 10px · invisible 0 · widest ~N chars
   ```
   plus the command that produced it, so it can be re-run.
3. **A provenance header** (`docs/baseline-provenance.md`): artifact (A / A′ / B), code
   revision, which stages ran, reader route, viewports, and the result or refusal.
4. **The claims**, each on one line, each falsifiable by looking:
   `page 3 · the pull quote balances the columns · rows free before 14, after 1`.
5. **What the change costs**: type sizes touched, pages that got shorter, anything the reader
   sees that they did not before.

A packet without captures or without the stress line is returned, not reviewed.

## The eight standing tests (a page-level rubric)

Used for every visual pass, and quoted in the handoff so the reviewer and the implementer judge the
same things. Each is a pass/fail on the sheet, not on the code.

1. **Every sheet earns its place.** A page carries text, a picture that earns it, or a device with
   a reason. A page whose only content is an announcement, a divider, or a held list on its own
   sheet is a fail.
2. **The opening gives a start.** Headline, deck and 8–12 lines of the lead's body when the
   material permits; a target, with a recorded exception when it cannot.
3. **A continuation is a page.** Continued title or named destination, real body, a break a reader
   would accept. A page that is 40% text and 60% air fails.
4. **Nothing invented, nothing falsely promised.** Quotes verbatim and labelled; a figure with the
   clause that gives it meaning (`42 states`, not `42`); no "held for the next edition"; no link
   without a destination.
5. **The break survives reading.** No paragraph split after a line, no stranded heading, no widow.
6. **The phone stands on its own.** A column that reads, pages that end with content, no screen
   that is mostly air under two lines.
7. **The page tells the truth about what it is.** If it carries a second story, sponsor material or
   closing matter, the running title says so — or the page does not exist.
8. **You can say why this material is on this page.** One sentence per page, chosen at random. If
   the answer is "because the next blocks had to go somewhere", the page is placed, not composed.

Tests 7 and 8 are the editorial ones. They are the difference between a paper that is true and a
paper that is authored, and they cannot be automated by counting.

## The five questions the owner answers

The owner reads the packet in the real reader if possible, then answers — briefly, in their
own words:

1. **Does page one invite?** Name the sentence or image that does it, or say it does not.
2. **Does it read?** Any page where the type, measure or leading makes you work.
3. **Is it curated?** Is there a page that has one thing leading and something to look at
   that is not a paragraph — and a page you would cut?
4. **Is anything fake?** A number, quote, caption or deck that the source does not support.
5. **Would you open tomorrow's?**

Plus one optional line: **the one thing you would change**, and **the one thing you would
keep**.

## What happens to the answer

The manager records the verdict as data, in the same shape the workbench already uses for
curation:

```json
{"task": "F5", "artifact": "A'", "revision": "…",
 "verdict": "keep|revise|reject",
 "notes": {"invite": "…", "read": "…", "curated": "…", "fake": "none", "tomorrow": "yes"},
 "change": "…", "keep": "…"}
```

- **keep** → the change is merged and added to the goldens.
- **revise** → the "change" line becomes the next task's first sentence, with a page
  reference. It does not become a rewrite.
- **reject** → the manager writes one paragraph on what the direction learned, and the
  artifact stays in `harness-local/review/` as evidence.

A verdict of "revise" is not a failure. A verdict of "reject" on a well-evidenced attempt is
also not a failure — it is the loop working. What is a failure is a visual change that
reached review without captures, or a verdict that disappeared into chat.

## When the owner is the one unsure

The manager brings **two to four candidates** on the same frozen material, not one:

- same content, different direction (a stance comparison);
- or same direction, different gesture spend (with/without the field);
- each captured at both widths, each with its stress line.

The question then is comparative: *which of these is the paper, and what would you take from
the one you did not choose.* That is a better question than "is this good", and it is the
same method the workbench already uses (`tasting walls`, `steering ledger`).

## The rule that keeps it honest

**A screenshot proves a look, never a composer.** If a claim is about procedural quality —
"the banker can always end a page cleanly" — the packet must carry the run, the pages it
produced, and the pages it failed on. The owner reviews looks; the manager reviews evidence;
both are required before a visual change ships.
