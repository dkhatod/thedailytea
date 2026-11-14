> **Expired on 13 November 2026.** This document describes the previous composition
> direction, which the owner has retired. It is kept as a record. Do not use it to
> design or build. The current direction is `docs/curated-edition-design.md`.

# Editorial direction: an edition worth remembering

**Status:** Owner-aligned visual direction, November 2026. This document records
intent and examples. It does not change a composition contract, approve a new
setting, or claim that the designs are implemented.

**Reference:** [Seven art-direction studies](mockups/reader/edition-art-directions.html)
show an opening and a continuation for each direction. Their stories, media,
illustrations, and issue details are fictional. They test appearance, not the
composer, pagination, playback, or accessibility.

## The goal

The Daily Tea is a personal aggregator that should read as an edition, not a
feed of interchangeable cards. An edition should feel selected and composed
for its reader on that occasion. Its pages should be expressive enough to draw
the eye, but comfortable enough to read and dense enough to earn their space.

A reader might remember an edition from two weeks ago by its visual character
and want to return to it. That is the aspiration: a recognizable paper whose
individual editions can also be memorable. Do not equate a different color or
a more decorative page with a more personal edition.

## Agreed direction

### One voice per edition

Give the edition a coherent visual voice across its sections and pages. A
recurring color, image treatment, typographic gesture, or issue mark can help
it feel like one object. Keep the Daily Tea recognizable across editions too.
An edition's pages need not be identical: a quiet continuation, a dense
feature, and a media department can have different rhythms and still belong
together.

The owner preferred one edition-wide voice over separate visual themes for
each section. This does not settle how an edition receives that voice, how
many treatments exist, or whether a reader can choose one.

### A bold gesture, a readable paper

Let one editorial gesture draw attention: an image that earns its space, a
strong color field, a distinctive pairing of image and type, or another
purposeful treatment. A long read can be bolder than uninterrupted columns of
text. Give a striking moment quieter neighbors; if everything shouts, nothing
leads. Meaningful whitespace is welcome, but do not sacrifice density merely
to fill a page with atmosphere.

The owner favored the earlier visual-essay and edition-signal studies and liked
all seven final directions. In the final set, **7, the unexpected pairing**,
was the favorite for its layout, colors, and how the elements worked together.
The other six remain acceptable examples. They are a range of desired outcomes,
not seven fixed templates, a priority order, or a requirement to produce all
seven treatments.

Use hierarchy, contrast, alignment, and grouping in service of reading. They
should not make the paper feel like a uniform software dashboard or a corporate
magazine. Avoid repetitive ornament, distracting slants, excessive contrast,
and boldness that competes with the content. A quiet page is not a failure.

### Let the material guide the emphasis

The edition should feel made for this reader and this occasion, not assembled
from random decorative variation. The mix of material, a useful image, a story's
shape, or an existing reader choice might offer a reason for a treatment. An
image deserves more space when it rewards the reader; a logo or incidental
screenshot may not. Do not assume that a story is important merely because it
has an image.

This is a design goal, not proof that the system can infer a topic, discover a
connection, generate editorial framing, or personalize a visual theme. Do not
invent a connection or imply a reason the system cannot support. Any visible
explanation of an automated decision must use the project's structured-reason
contract. An LLM is not a prerequisite for this direction.

### Make room for different ways to read

The paper aggregates different kinds of material. Articles, video, audio, and
other source formats can contribute different visual textures and give the
reader natural changes of pace. A reader should be free to follow a story,
visit a media group, skip ahead, or return later. Media may feel right alongside
other material in a mixed section or as a department of its own; neither is the
only desirable presentation.

The exploration also considered a media break between pages of a long article,
and between complete stories. A break in an unfinished article could feel like
a newspaper's varied reading experience, but it could also make the article
harder to follow. **That is an open design question, not approved page-flow
behavior.** Do not infer a decision to add advertising from the owner's
comparison to the visual rhythm of newspaper ads.

## Respect the reader's paper

Readers already configure sections, their opening appearance, and page
allowances. The editorial direction should work within those choices, rather
than silently replacing them with a global theme or an imposed section design.
The exact behavior of these controls is defined by the current composition
contract, not by the visual studies. In particular, a section's page allowance
is a budget for starting reading units; story continuations can exceed it.

Archived editions must keep their frozen representation under the existing
contract. If edition identity becomes stored or generated in future work,
design and verify how an archived edition retains its appearance; the mockups
do not establish that behavior.

## Testing a treatment

A visual study can show that a treatment works for a particular story; it does
not establish an automatic rule for choosing it. Compare openings and their
continuations with the same source material. Record which choices were manual.
Before generalizing, include image-poor and image-failure cases, sparse and
multi-section editions, and reader-authored choices. Check complete source-block
coverage and reading order as well as visual hierarchy, density and accessibility.

## Boundaries and open decisions

The current design documents and accepted ADRs remain authoritative where they
specify behavior. This direction does not supersede them:

- [Paper page design](paper-page-design.md) and
  [ADR-0017](adr/0017-columnar-page-and-media-panels.md) describe measured
  stories and grouped media panels, rather than media inserted inside a story.
- [Paper flow design](paper-flow-design.md) and
  [ADR-0051](adr/0051-section-openings-and-page-limit-failures.md) describe
  section openings, page limits, and failure behavior. In particular, non-empty
  sections start on fresh sheets. The sketches do not establish that the
  composer can leave a section and later return to an unfinished story.
- [Composer design](composer-design.md) describes the frozen edition and its
  constraints. Story continuation, selection, placement, and image treatment
  must follow the applicable contract, not the visual prototype.

Future work needs to answer, with real edition content and reader review:

1. **Edition identity:** What evidence or limited visual vocabulary chooses an
   edition's character? How does it remain coherent without becoming random or
   claiming unsupported personalization?
2. **Usable material:** Which real images and media items are available, worth
   the space, and safe to render? What does a good edition look like when they
   are absent?
3. **Page flow:** Can grouped media appear between parts of a long read without
   breaking section ownership, reading order, or a clear route back? If not,
   what alternatives give the reader a change of pace?
4. **Reader choices and archives:** How do section openings and allowances
   interact with edition-wide treatments? What needs to be frozen so an old
   edition remains itself?
5. **Proof:** Can a real mix of dense, sparse, image-heavy, and mixed-media
   editions retain this character while preserving readable text, accessible
   navigation, complete stories, and the existing layout constraints?

Treat any resulting change to a reserved seam, composition contract, or
user-visible setting under the repository's normal alignment and ADR rules.
Do not treat this document or a mockup as approval of such a change.

**Owner amendment, November 2026.** The owner approved three changes to the page
contract to support this direction: one page per edition may invert the
hierarchy (`turn`), a picture that is a page's gesture may spend up to half the
sheet (`picture-lead`), and a closing page must spend its remainder or record
why (`close-short`). `docs/paper-page-design.md` rules 5, 6 and 11 carry the
wording. The implemented contract is unchanged until the page model is ported.
