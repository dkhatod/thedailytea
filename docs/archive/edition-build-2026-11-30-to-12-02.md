# Edition build notes, 30 November to 2 December 2026

> **Expired as guidance.** These snapshots record the build on the dates shown. See the [current direction](../README.md#current-direction) for active guidance.

**Where the build stands (30 November 2026, night).** Landed: the house palette, the More
catalogue, release facts, the cover with one lead, a shared compose cache keyed per stage, sections
as records (`style-authoring.md`), the main article (ADR-0088 amendment 29, accepted: a real
article with an honest byline, desk minutes that count what is printed, openers chosen from the
picture's facts, a soft picture as a column figure), and page shapes for Watching (the numeral in
the show's own colour, the two-show page and the marquee's building blocks as style rows). Composing
an edition is about 5× faster. In progress: the Watching marquee and koma grid, the picture supply
(the right picture, at full size, with its kind known), filling the main article's last page, and a
green test suite. The owner's decisions of 30 November (the PRINT bar, length, the Watching window,
Sunday) are in `curated-edition-design.md` §13. Since then (1 December, night): the art direction (`art-direction.md`, approved), pictures that
state their kind, true frame, subjects and an anime enlargement stored for print, readable type on
art under every glyph, pick-and-crop by subject, and the failing tests down from 176 to 94. On 1 December
(day) the foundations landed: typefaces and the day's mood are style rows (ADR-0088 amendments 31 and 33), a
desk's character is its row and the engine names no desk (amendment 35), an art-direction judge checks every
page and prints its findings on the morning review (amendment 32), Watching prints the episodes that aired
(amendment 34), a source declares its own behaviour (ADR-0110), and a picture states its baked text, its quiet
ground, its credit and its native title (ADR-0094 amendments 02–05). Failing tests: 35. Next: the Anime room
as the poster study's diptych with a fit check, the other Watching rungs, then News in the engine (columns as
data, the photo essay, the thread), then Edition 1.

On 1 December (afternoon) the owner set the art direction for building pages
(`art-direction.md` §9–§10). A picture is material: the engine may cut, layer, crop
and tone it (a figure breaks its frame, type stands behind the figure, one picture
gives several camera shots, banners become strips). Pages are designed by an artist's
process (references, many thumbnails, an outside critic) before the engine builds
the blocks that they need. Watching is bold and curated to its source. News is a
calm, memorable read: two comfortable columns, each picture where its author placed
it, a modest pull quote in the flow, one chapter plate, the article's accent taken
from its own pictures, and no other story on a reading page. The fit law landed: a
shape that does not fit is refused before it draws, and the page falls back to the
next shape that fits and says why. A source's studio and native titles are facts.

Edition 1 (owner, 1 December evening) carries the cover, the contents, News, Anime, YouTube, a
Local agenda page for events, Long reads, More and the colophon. Each section must exist and be
correct; some will be plain. News pages vary: the material of each article chooses its shape
(one, two or three columns; a picture opener or a type opener), and the judge reports two
neighbouring pages with the same shape. The article's accent comes from its story photographs,
or from a colour its words name. The bold Anime page, the timeline, the photo essay, the thread,
the mosaic and the collage cover come after Edition 1. The scope until the finish line is the
design's §13 sections "The engine direction (29 November 2026)" and "The reading and watching
direction (30 November 2026)". The engine's decisions are
ADR-0088 and its amendments (`adr/0088-amendment-*.md`; all accepted by the owner on 1 December 2026), ADR-0100 (sections are records), ADR-0107 (one token
sheet is the house style), ADR-0113 (a picture's colour, its treatment and a page's rhythm are shared
foundations), ADR-0114 (a count band holds several forms), ADR-0115 (the front matter has one author),
ADR-0116 (a crop is a shot the picture offers), ADR-0117 (the edition's invariants are checked once, last), ADR-0119 (a chart is a primitive drawn from data), ADR-0121 (the page negotiates with its material: the material offers, the layout asks, the choice states why), ADR-0122 (the page can draw anything: shapes, transforms, clips by shape or subject mask, layers, tone filters; effects are recipes in the style), ADR-0120 (a desk states its page cap; the print frame decides the words) and `extension-seams.md` (the reserved seams). When one of these
and an older document disagree, these win.

**Where the build stands (1 December 2026, night).** Landed since the afternoon: clean article text
(a page's "Read the full story" pointer is cut, a caption's credit is split from its words), picture
kinds (story, head shot, icon, logo, screenshot, illustration), a subject and lettering stated for
the pictures of the four real nights, a plate that states when its crop loses its subject, the shared
picture foundations of ADR-0113 (two tones per picture, one accent resolver, treatments as style rows,
a shape signature per page and the `rhythm.repeat` finding), the page accent named in the folio, the
Anime diptych at PRINT on paper (the hero-and-second shape is withdrawn until ADR-0114 brings it back as
a candidate), and the Local agenda page for events. The nightly edition now composes with the current
engine. In progress for Edition 1: the accent drawn in ink and the News read, crops that keep a trusted
subject or print the picture whole, the Anime page on the phone and the cover's foot, then every
failing test at zero (slow tests included). After Edition 1: the Anime form family, the shot list,
an anime art source keyed by the AniList id, a model bake-off, and reading the words in a picture.

**Where the build stands (1 December 2026, late night).** Landed since the evening: the article's accent
drawn in ink (kicker, drop cap, pull-quote rule, end mark) with stale picture measurements made loud; a drop
cap in its own three lines, sized from the face's capital height; a named colour searched in the story's own
pictures; crops that keep a trusted subject, where a picture whose lettering is 10 % or more keeps its words
(the subject stays whole at 3:2 for 3 227 of 4 864 pictures, from 2 410); the rule and the geometry for a
picture that prints whole in its own rectangle; one command that draws any page of any night through the
reader (`scripts/page_png.py`); a morning review that names every picture it could not fetch; the script
tests in the fast gate; an item that prints once, with a reading page that carries only its own
article; and failing tests down to 12, each owned by a running lane. In progress: the Anime
diptych with its followers and the cover's foot, folios drawn from their place, an article's last page that ends by design, link rows and inline code that no longer reach the page, and the whole-fit picture on
the real nights' pages. Next: the edition's invariants in one place (ADR-0117), failing tests at zero, then
the Edition 1 run.

**Where the build stands (2 December 2026, after midnight).** The engine's direction is fixed in ADR-0121: the page
negotiates with its material. The material offers (a picture's renditions and crop envelope, an article's unused
pictures, quotes and figures); the layout asks (a cell, a box, a hole); one negotiation chooses and states why, naming the
knob. Landed since the late night: every printed picture fetched before the shoot (14 of 38 missing → 0 on 1 December);
News prints its strongest articles as reads within one edition-shape row of the style (about 25 A4 pages, two to six reads,
each at most two pages; the print frame decides the words); Long reads is a desk the reader opens; the colophon as the
paper's making-of; a typed box for every crop window; addresses and version numbers keep their digits; the edition's page
numbers drawn last; Spotify Connect merged to main. In progress: YouTube on the Watching plane (a feature presentation and
a wall sized by running time, negotiated against crop envelopes); renditions for every source (AniList posters grow); an
article's last page filled by negotiation; the accent voted by the story's own pictures; main merged into integration. Next:
the model bake-off, the colophon's charts (ADR-0119), the invariants, failing tests at zero, then the Edition 1 run.

**Where the build stands (2 December 2026, night).** Landed: main merged into the build (Spotify Connect and Google News
reach a desk; one migration history); every picture fetched at the size its printed crop needs, at twice the CSS pixel, from
a host table of renditions (Anime posters print from their large covers); a cut read closes on its end mark. Decided: a read's
last page ends with its own material, and a large space may spotlight stories from More in a rationed band
(`art-direction.md` §9); More stays as it is; music becomes its own movement, Listening, built on the record sleeve
(design §13); ADR-0122 widens what a page can draw so that cut-outs breaking their frame, slants, vinyl, duotone and charts are
data. In progress: YouTube's feature page and wall on the dark Watching plane; the read's last page; the accent and the
colophon; the Listening mockups; the drawing vocabulary of ADR-0122. Next: masks that hold print size (the model study),
the invariants, failing tests at zero, then the Edition 1 run.

**Where the build stands (2 December 2026, morning).** Landed: the drawing vocabulary of ADR-0122 (shapes, transforms with
stated bounds, clips by shape, mask or cut-out, a stated order for every drawing including words, duotone, screentone, film
grain, outline and vertical type, effects as style recipes; [`drawing-vocabulary.md`](../drawing-vocabulary.md) is its specimen
book); cut-outs that state the print size their edge holds, made only for the pictures a paper prints (ADR-0094 amendment 07);
a crop is a shot the picture offers, and a box asks for one (ADR-0116 amendment 02); a desk states candidate page
compositions as data and the book chooses one and says why, so the Anime atelier is the Anime desk's page with no engine
line; YouTube's feature page and contact-sheet wall; a read's last page ends by design (balance, its own picture, a rationed
band, or designed air); the accent from the article's own pictures and the colophon's charts; native titles, running time to
the second, and loud failure for silent data. The masthead prints on the cover only. In progress: the showcases at print
quality on the real paper (cover A, the atelier), News pages as compositions after `mockups/curated-edition/mixed.html`,
YouTube's feature choice and wall, and failing tests and visible defects to zero. Next: the cover family on the real paper,
the Listening desk, the Local agenda, then the Edition 1 run.
