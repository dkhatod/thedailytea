# The reader

> Source of truth for: reader interaction — modes, camera, chrome, the article
> overlay and reader preferences. `docs/reader-design.md` is deleted; its
> surviving facts were moved here, to `docs/adr/0014-reader-state.md` (state),
> `docs/auth-and-api.md` §4 (routes) and `docs/layout-and-rendering.md` §5/§7/§8.
> The mockup that demonstrates this design is
> `docs/mockups/reader/reader-rebuild-review.html` (approved 2026-10-19, TASK-DK0032);
> product code now implements this design.

## Why

A finite paper should feel like a newspaper a person can handle, not a
slideshow or an endless feed. Open on its leading page, let the reader see the
whole edition when they choose, and let a person with low vision keep their
chosen zoom as they move. Navigation and annotation must serve reading without
covering the printed page. The present reader design says to open Newspaper on
its shelf, restrict zoom-out, offer one-column mode on narrow screens and
resume at the first unread article. The owner explicitly chose otherwise.

This is a **reader-first** rebuild: edition reading surface, article reader,
reader toolbar and preferences. The home page, onboarding, paper editor and
wider app redesign are separate. Keep the compact warm bar and paper-on-desk
look as the visual baseline; a personalized reading-nook theme may develop in
the wider app, with only restrained carryover in the distraction-free reader.

## Goals, exclusions and failure conditions

- Show the frozen composed edition, in order, with page 1 visible immediately
  in the saved mode and at the reader's saved default zoom. On a first visit
  without a saved mode, start in Single page on narrow screens and Newspaper
  on wide screens. No first-unread auto-resume.
- Three modes: Newspaper (two-page spreads and a two-column shelf), Magazine
  (an open, flipping two-page object), Single page (one focused page and a
  horizontal row overview). Each is a presentation of the same frozen pages.
- All three support pointer/touch, trackpad and keyboard navigation. The
  camera respects a reader's zoom between page changes. The paper is finite:
  navigation stops at its end, never wraps or unexpectedly zooms out.
- Clicking a focused page's story headline opens the complete article in an
  uncluttered reader with text selection, highlights and attached comments.
  Continued-story cues jump within the paper instead.
- No user-facing one-column mode, permanent minimap, previous/next toolbar
  arrows, unscrollable wall of tabs, blur/focus-style choice or unnecessary
  slideshow/turn-style settings. No endless scroll, external link styling for
  internal jumps or decorative controls over the text.
- Not in this project: a new composer, article re-pagination, social features,
  or a wholesale Readwise clone (bulk export, spaced repetition, automated
  resurfacing, etc.). Those advanced annotation ideas are later work.
- Failure conditions: a page or article becomes inaccessible without JS or
  by keyboard; motion cannot be reduced; a drag turns a page while content is
  still available to pan; changing pages resets magnification; a toolbar or
  overlay covers the article text; an edition's historical layout drifts.

## Paper and ink

The paper is **generated, not photographed**. Two stacked procedurally drawn
layers do the work, both dependency-free and asset-free:

- An **SVG fractal-noise tile** (`feTurbulence`, `stitchTiles`, ~240px,
  luminance compressed to a narrow band) repeated under
  `mix-blend-mode: multiply`. This is what makes ink look printed: glyphs
  darken the sheet instead of covering it, so the grain crosses every letter.
- **Wide radial gradients** for pulp cloudiness. Real newsprint is uneven at
  the scale of a hand, not a pixel; without this the texture reads as noise.

Rejected: a directional fibre stripe. A 1px-per-4px repeating gradient looks
like laid paper and alias-moirés at reading scale; newspaper fibre is not
visible at that size.

**Ink sinks into the sheet** through two cues, both restrained by default:

- A half-pixel light shadow below each glyph plus a sub-pixel halo in the ink
  colour. Newsprint absorbs and spreads, so type is a touch fatter and softer
  than screen type, and the lower edge catches light where the type pressed
  the sheet.
- Solids are never pure black. Rules, bars and the masthead rule carry the
  token rule colour so grain modulates them.

Do not apply an SVG displacement filter. It genuinely wobbles letter edges,
but it costs frames during the Magazine leaf turn and blurs small type;
restraint is a deliberate choice here, not an omission.

**Two tones, token-driven, never a free tint slider.** `--paper`, `--paper-hi`,
`--ink`, `--ink-soft`, rules, art and grain strength change together:

| Preset | Use | Note |
| --- | --- | --- |
| `newsprint` | Default. Warm yellow sheet | Preserves the approved warm reading surface |
| `bright` | Cleaner near-white sheet, lighter grain | Better contrast in daylight, less character |

A free paper-tint slider is refused: tint without a matching ink turns grey,
and a slider lets a reader build unreadable combinations. The choice applies to
sheets, the gallery, blank facing pages and the article overlay, and it persists
the same way the article font does.

The **article overlay is not paper** and does not share the paper palette. It
is a reading surface, closer to a Readwise or Safari Reader view: the reader
chooses its background there, and that choice is independent of the edition's
paper tone. Do not apply the sheet grain or the press mark inside it.

**Reader appearance lives in the reader, not the app settings.** A single `Aa`
control in the overlay's bar opens a short popover with background swatches,
the serif/sans choice and text size. Keep those three together because they
are read as one comfort decision. The popover mirrors the app's compact
settings panel: a caption, a control, a caption, a control. Escape closes it
before it closes the overlay. Initial themes: `light`, `sepia`, `night`, all
token-driven so the bar, rules, marks, selection menu and notes panel follow
the background rather than staying light on a dark page.

## Layout and opening

The composer, not the reader, supplies immutable pages and page assignments.
Use its ordered pages, including section boundaries. For example, a five-page
edition is `A1 A2 / B1 C1 / D1` on Newspaper's compact, row-major shelf and
has reading groups `A1–A2`, `B1–C1`, `D1`. The boundary from A2 to B1 does not
insert a blank slot. Direct navigation follows edition order without briefly
pulling back to the shelf. A lone D1 is left-aligned in its shelf row and
**centered when focused**. In Magazine it appears in the left half of an open
spread with a blank facing sheet; it is never paired again with A1. Single
page is a **continuous vertical stack** at reading scale, with no soft edge
vignette — the next page is simply the next sheet below, so nothing dims the
text a reader is working through. Left and Right arrows move one page and
settle on its top edge; Up and Down scroll freely. A scroll or drag that ends
near a page boundary **snaps** to it; a stop in the middle of a page is left
alone, because snapping must not yank a reader out of a paragraph. At overview
scale, all pages form a compact grid.

Newspaper opens on the first spread (which always includes page 1); Magazine
opens on the first open spread; Single opens on page 1. A saved default zoom
may enlarge the opening view, but its initial camera must anchor page 1 rather
than hide that lead page or change the section chosen.
Magazine has no shelf: zoom-out stops at the fitted open spread.

**Magazine has a front cover.** It is one leaf before page 1, not a page: it
carries no page number, it is not in the tab strip, and the edition's page
count does not include it. Turning back from the first spread reaches it, and
turning forward from it opens the first spread — the leaf you turn is the cover
itself, its back is the blank inside front cover, and the spread is already
underneath. While it shows, the camera frames the cover alone so the closed
magazine fills the reading area, and the camera pulls back to the spread as the
leaf opens rather than after it lands.

The cover carries the paper's name, the edition number and date, and a grid of
every page as a real miniature of that page; each one opens its page. It is the
contents while nothing else is showing, so Magazine does not need the separate
all-pages overlay that single-page and newspaper modes use. A cover made of
chrome over the edition would be a picture of a magazine instead of one — the
thumbnails are the pages, drawn by the same renderer, so the cover can never
disagree with the edition about what exists.

## Camera and movement

**Fitted paper and overview are distinct stops in Newspaper and Single page.**
The shelf/row is a navigation overview, not a free-zoom reading state.
Pinching/zooming *into* an overview or selecting a page frames its complete
focused spread/page at fit. Because the gallery reflows sheets into a different
desk, this selection settles directly rather than flying across empty desk
or magnifying a corner in the old coordinate system. A gesture begun at
overview ends at fit even if more wheel events arrive; it cannot overshoot
into magnification. Zooming out from magnified paper clamps at fit. Only a
**new zoom-out gesture after release** from fit can reveal the fitted overview;
one uninterrupted gesture cannot skip the reading stop. Other camera moves
may use a quick, gentle ease unless reduced motion is requested. Never park on
tiny half-readable pages between states. Within focus, zoom and pan are continuous and page-locked.
Newspaper pans across the **entire two-page spread** before a deliberate
outward gesture beyond its boundary advances to the next spread. Single page is
a **continuous vertical stack**: one page above the next, scrolled downwards
like a document, with no sideways page row. Small vertical movement moves the
paper immediately rather than resisting like a page turn.

**Zoom persists across navigation.** A magnified page change retains the apparent
page scale. A **fitted** page change stays fitted: moving between a lone page
and a two-page spread must not leave the view at a stale percentage of a
different fit (the review mockup showed 107%). At the next reading unit the
camera lands at its start in reading direction. Scrolling or swiping while
magnified pans first. Reaching an edge during a gesture must **never** turn
the spread. From a magnified edge, the first outward gesture gives gentle
resistance; a fresh outward gesture in the same direction turns exactly one
spread and shows it **fitted in full**, whatever the previous magnification.
The same guard applies to touch/pointer drag, keyboard movement and
trackpad two-finger motion. Arming at the edge is **persistent and visible**:
the reader must see that a turn is available (a small hint naming the next
spread) and must not have to beat a silent timer. Arming clears when the reader
pans away, zooms, changes mode, changes page, or turns. Do not expire it on a
short clock — an expiring window is indistinguishable from a broken gesture,
which is exactly how the first mockup felt.
At fit, one deliberate swipe advances exactly one
reading unit. **One gesture is one move, hard limit.** However violent the flick,
however long its momentum tail keeps arriving, and however the gesture is made
(sweep, drag, held key, wheel), the reader advances at most one spread and must
perform a new gesture for the next one. Wheel runs carry a spent flag. After
turning, a run consumes its tail in any direction until about a fifth of a
second of quiet, or until event magnitude has clearly faded and risen again
in a new push. A weak wobble in the tail must not count as a new push. Each
event in a spent run renews the quiet timer; a tail must never be allowed to
lapse mid-momentum and turn a second page. Wheel events have no portable
finger-versus-momentum marker, so a clearly distinct push is a conservative
signal, not a guarantee for every device. Every path that opens a run must
also close it: a run that is armed but never ended silently swallows every
later swipe, which is why the same bug appeared twice in one session.

**The sheet follows the gesture in Newspaper; the leaf follows it in Magazine.**
The fitted Magazine book and spine stay still during a swipe: only the turning
leaf lifts under the finger (or horizontal trackpad motion), then completes the
turn or settles back. Its camera moves only when opening or closing the cover.
A Newspaper swipe displaces the content proportionally, capped at about a third
of the stage; past roughly a
sixth the turn commits immediately, in the same gesture, and a shorter one
springs back in about 300 ms. Wait-for-a-threshold-then-jump is refused: it
feels dead because nothing moves under the finger, and the later fix that only
committed on release added a fifth of a second of dead time before the page
changed. A page change settles in about a third of a second; half a second reads
as lag, not polish.
A page change must move within a frame of the gesture crossing the point, not
after the hand stops.
At the overview, dragging/trackpad motion moves around the laid-out edition;
selecting a visible sheet focuses it. Do not let scrolling the document
accidentally trigger repeated jumps. Use established device zoom gestures
(pinch or modifier+wheel) and toolbar zoom controls; ordinary trackpad
scrolling is for movement.

**Directions.** At fit, Left/Right Arrow follow reading order in every mode
(A2 to B1 when they are on different shelf rows). While magnified, arrows pan
first and use the guarded edge rule before changing spreads. In Newspaper,
Up/Down Arrow follow the shelf's physical rows at overview and pan vertically
when magnified. Single page scrolls vertically, and its active page follows the
nearest page to the middle of the viewport. Magazine's Left/Right turn
backward/forward. Movement
stops on the last page or spread with a quiet end-of-edition marker. It never
wraps or throws the reader back to overview. Escape steps from the article to
the exact paper camera, from zoom to fit, then to overview in Newspaper/Single;
Magazine stays at the open spread.

**Magazine turn.** Two visible pages belong to one object with one consistent
spine, including while a sheet turns. Magazine may zoom into its open spread:
when magnified, a swipe pans across both pages before an outward swipe at the
edge can turn the leaf. At fitted size, dragging the outer edge follows the
finger and a deliberate horizontal swipe elsewhere completes one turn. Back and
front of the leaf show the correct outgoing/incoming pages. Do not transplant
a book demo's cover/leaf order unchanged; the throwaway
`docs/mockups/study-reader-gestures.html` illustrates a sliced double-sided
curl, to be adapted for first spread A1–A2 and the odd final page. That study
is not proof of the final motion or a required implementation technique.
Respect `prefers-reduced-motion` and the saved reduced-motion preference: an immediate, readable page replacement remains available.
Turn latency is part of the feel: a committed leaf turn should finish quickly
(a full leaf turn now takes about 450 ms, and a swipe that already lifted the
leaf only completes the remaining travel) instead of making the reader wait for
a showcase animation. It has been tuned up twice, from 280 ms and then 360 ms,
because each read as slightly rushed rather than as paper. The bound is not
just duration: **a turn must never swallow the next command.** A press or swipe
that arrives mid-turn is queued once and applied when the leaf lands, so
slowing the motion does not make it feel like an inconvenience.

**Never swap a visible page mid-turn.** The page the leaf uncovers must be
built and painted before the first animated frame; the page the leaf lands on
may only be replaced while the leaf covers it (roughly the last tenth of the
turn). A repaint that lands inside the animation is exactly what makes a turn
look like a cut, and it is invisible in code review — check it by sampling
frames.

Spread geometry is a **single rigid plane**, and that is the correct shape for a
rigid sheet. Do not rebuild it from nested slices: a turn made of 12 nested
`preserve-3d` strips rendered a mirrored, smeared sheet near edge-on (the
browser painted faces we had already hidden), while the same turn as one plane
renders correctly at every angle. Slices only belong in a turn that genuinely
curves, and a smooth curve needs about 60 of them.
The leaf does briefly pass edge-on. That is accepted: a rigid plane has no
width there, and it lasts two or three frames because the easing is fastest at
the midpoint. Do not compensate by slow-motion easing or a stand-in sheet.
Do not rasterise the leaf either: an SVG `foreignObject` snapshot needs the page
CSS inlined, would not capture the `mix-blend-mode` grain, and cannot be reused
by the Svelte product.
Face selection must be explicit. Inside this 3D context `backface-visibility`
could not be trusted, so each frame picks the face from the sheet's own angle
(`|angle| <= 90` shows the front) instead of relying on culling.
Spend the effort instead where it reads as paper: build and paint the
uncovered page before the first frame, swap the landing page only under the
leaf, and cast the shadow toward the side the sheet is travelling.
Exact curl shading, timing and strip count belong to implementation and
browser testing, not to stored editions. The prototype's spine collapsing
from two lines to one mid-turn is a defect, not a desired effect.

## Printing

Printing is a separate output, not a theme. Paper texture, grain, pressed ink
and the warm tint exist for the screen; a printer would spend toner reproducing
them and lose legibility. **Print always renders white stock with black ink and
no texture**, independent of the on-screen paper tone, and a future print
layout may use a different column count. Screen paper choice must never leak
into print, and print must never depend on a saved preference.

## Orientation and chrome

Keep the current compact warm toolbar, leaving paper dominant. Show the three
modes as **icon-only** controls with tooltips, accessible names, clear selected
states and touch-sized targets: Newspaper, Magazine and Single page. Choosing a mode saves it immediately as the future default.
A mid-edition mode switch keeps the page being read **fixed on screen** and
then settles it into the new arrangement; it never re-frames straight to a
fitted view, because that makes the reader lose the paragraph they were in.
Preserve the temporary apparent zoom where the new mode supports it. The two
layers cross-fade briefly while the anchor page holds still. Page 1 is only the
*opening* position of an edition. Other
preferences live behind a compact Settings control: saved default zoom,
reduced motion and reset. Article text size, font and reader background live
in the article overlay's own `Aa` popover, not in the app settings. Keep a compact − / current
reading scale / + cluster for discoverability, without toolbar previous/next
arrows. The − button only reduces magnification to fitted paper and becomes
inactive there; it **never** opens the shelf. At overview, + returns to the
last active sheet; a pointer-anchored zoom gesture chooses the sheet under or
nearest its focal point. Magazine's lower limit remains the fitted spread. Transient zoom
changes within an edition do not overwrite the saved default. A failure to
save must not pretend the server accepted the preference.
Make the Settings control easy to find and hit: a full-size gear button, not a
faint 12 px glyph. Its panel stays short and scannable — a title, one slider,
one checkbox-style row per preference — rather than a wall of small text.

In Newspaper, arrow-key changes show the old and new spread sliding along the
arrow's axis, even when their desk positions sit on different rows; the camera
must not fly diagonally across empty desk. Gallery zoom on a page first fits
its complete two-page reading spread (or its lone final page), not a cropped
corner at the pointer. The rest of that same pinch remains at fit; a fresh zoom
gesture may magnify it. The gallery marks both pages of the spread left behind.

On wide screens, use **one compact bar**, grouped by control family: paper
name, then the page-number strip, then **modes │ scale │ settings** separated
by hairline rules. Left answers *where am I*; right answers *how am I viewing
this*. Do not put view controls inside the page list. **No section or category
dropdown**: page tabs already locate the reader, and the dropdown cost space
and repeated the current section. Do not repeat the active section beside the
logo. On narrow screens only, a short second row carries the page tabs so the
controls remain tappable. Page tabs stay **small and quiet boxed marks** —
short labels such as `A1`, `B1`, not wide category chips; the 2×2 study's tab
boxes are the reference.

The gallery is a **change of scale, not a page and not a reading mode**, so it
belongs at the outermost rung of the zoom ladder: `[▦][−][scale][+]`. It shows a
quiet grid glyph in the same chrome as the other view controls, pressed-state
filled when the gallery is open, and is absent in Magazine. It is a **toggle**:
pressing it again returns to the page the reader left. Do not add a separate
Overview button, do not make the − button open the gallery, and do not put a
multi-square glyph in the seam between the brand and the page list — an icon
there competes with the page numbers and reads as unplaced chrome.
On very narrow screens the numeric scale readout may hide to keep the bar on one
row; − and + remain.
The active page or both pages of an open spread are visibly marked. Navigation
moves the strip to show nearby page numbers, ideally centering the active
page(s) when possible; a person manually browsing the strip is not yanked
back until they choose a page or navigate. The strip ends with the edition:
no cyclic carousel. A tab jumps directly to its page/group. The gallery
remains directly reachable via a *separate* zoom-out gesture from fit or the
gallery rung of the zoom ladder. Do not show a minimap: it covered text in the prototype.
Spotlight can gently dim other sheets only while focused; no focus-style setting is needed.
Do not dim unused sheets and do not vignette the desk. A dark radial backdrop
reads as the app hiding content, and it fights the paper texture. The desk is a
flat, warm neutral.

## Stories and annotations

The composer already writes `continues_on_page` and `continued_from_page` on
placements (`docs/composer-design.md` §8); do not infer jumps from article
text. Print a quiet cue such as **Continued on B1** at the split, with a hover
or focus indication rather than a blue external-link appearance. It is a
semantic internal link/button for keyboard and screen readers. Clicking it
focuses the exact destination placement, not just the sheet's top: navigate
to the correct page, briefly mark the story area and zoom slightly **in** if
needed, never zoom *out* from a reader's chosen magnification. Provide a way
back to the prior camera position. A reverse "Continued from A1" cue can use
the stored source page. The target must be tied to the item/part placement, not
only to a possibly ambiguous page number.

Only clicking the article headline while focused opens its reader overlay.
For a split article, the overlay presents its **full frozen item version**, in
body-block order, regardless of the page that supplied the headline. It offers
readable text-size controls, source/original link, text selection, highlights,
and comments anchored to selected passages. Offer a saved **font choice**
(serif or sans) beside text size, so a reader can settle on a comfortable face;
both belong to the same saved article preferences. Keep the article canvas quiet:
show **Highlight** and **Add note** contextually on selection, not as permanent
top-bar actions. A Notes control opens the highlight list and selected-passage
note editor beside the text on wide screens or as a dismissible sheet on
phones; it must not cover the text on wide screens. Marks remain inline and
keyboard access must not depend on a pointer selection menu. The mockup does
not imply a new persistence workflow. Closing the overlay restores the exact
paper view and zoom. Highlights and notes are per-user, tied to immutable
item-version body blocks, and kept from retention pruning as in ADR-0014.
A note is attached to a highlight; a future richer Readwise-like workflow is
not a prerequisite for the first reader. Do not log item bodies or note text.

## Persistence and accessibility boundaries

The existing `reader_prefs` table and API already store `pace` (`paper` or
`magazine`), `pages` (1/2), `text_size_px`, `turn` (`none`/`slide`) and `motion`.
The new public preference is **mode** (`newspaper`, `magazine`, `single`),
**default zoom**, article text size, **article font**, **reader background** and motion. This is a schema/API migration,
not a new independent settings store. An existing one-page preference maps to
Single, existing two-page Magazine to Magazine, and two-page Paper to
Newspaper; preserve article text size and motion. Remove obsolete `pages` and
`turn` semantics once old rows and clients are migrated. Do not interpret the
old `turn=none` as a request for reduced motion. A saved default zoom should
be expressed relative to initial fit so it works on multiple devices; during
an edition preserve the **actual apparent page scale** between units. DB and
API validation of range, migration details and session/local cache coherence
are addressed in the proposed ADR. Server preferences win over a stale
browser cache; a brand-new narrow-screen reader starts Single, wide starts
Newspaper. Cross-device settings follow the user and stay exportable.

No user-facing one-column mode does **not** mean hiding content from screen
readers or requiring JS. Server rendering, print and a no-JS fallback keep
composed pages in semantic reading order (a vertical fallback stack is not a
selectable reading mode); preserve heading order and continuation destinations.
Do not re-compose or re-paginate historical editions. Keyboard focus and
hit targets must remain usable at high zoom and on touch screens. On a very
small screen the saved mode remains the reader's choice; Single is only the
first-visit default. Keep the browser on SvelteKit; FastAPI stays internal and
all persistence is scoped to the logged-in user.

## Handoff and evidence

This design overrides the earlier reader interaction design, which has been
deleted, and it does **not** override the composer's placement contract.
Reconciliation is already applied: `docs/layout-and-rendering.md` §5, §7 and §8
and `docs/ARCHITECTURE.md` §3 no longer promise column mode; the reader routes
live in `docs/auth-and-api.md` §4; reader state stays owned by
`docs/adr/0014-reader-state.md`. `docs/adr/0015-reader-rebuild.md` records the
changed preference contract, and its acceptance is still required before
migrations or replacing an existing persisted preference. Existing active
reader tasks must be re-scoped rather than silently treated as compatible.

Use `docs/mockups/reader/reader-lab.html` and
`docs/mockups/reader/newspaper-2x2-zoom.html` for paper tone and shelf navigation;
`docs/mockups/reader/study-reader-rebuild.html` is an **earlier** UI exploration and
`docs/mockups/reader/study-reader-gestures.html` a **throwaway** gesture spike.
Neither is the required **final mockup**. The integrated review mockup is
`docs/mockups/reader/reader-rebuild-review.html`, approved by the owner on
2026-10-19 (TASK-DK0032). It demonstrates: warm compact
bar and scrollable page tabs; Newspaper shelf/focus snap and trackpad movement;
Single page stack; Magazine curl and odd final spread; continuation jump focused
on its destination; full-article reader with highlight/comment affordances.
A throwaway study or approval of this document alone does not pass
that visual gate. Verify the implementation on real composed pages,
including a two-page edition, odd-count cross-section spreads, very long
editions, tiny viewports, high magnification, touch, keyboard, trackpad,
reduced motion, print, no-JS, and full-article split-story highlights.

**Builder's calls:** camera thresholds, motion curves, typography, toolbar
spacing and responsive tab density. These may be tuned with user testing as
long as the interaction rules above remain true.
