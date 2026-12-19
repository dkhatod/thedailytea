"""How different one edition is from another, from its pages alone.

The critic proves an edition is right. Nothing proved that it is not the same paper every
day, which is the design's §2 ("a different edition daily", "recurring formats"). This
module pins what the corpus measures **today**: a baseline, never a target. A change that
makes the papers samier moves a number here, and the diff says which part moved.
"""

from __future__ import annotations

from collections import Counter

import pytest

from app.curated.contracts.page_plan import Page, PagePlan
from app.curated.critic.variety import Signature, distance, matrix, parts, signature
from app.curated.dev.review import CORPUS
from app.curated.dev.variety import Composed, corpus, day_pairs
from tests.test_curated_critic_fixture import page, picture, plan_of, text

# --- a small world, so the distance is proved by two plans and not by a composition ---


def _edition(edition_id: str, pages: list[Page]) -> PagePlan:
    """A page plan with a name, so two hand-built plans read as two editions."""
    return plan_of(pages).model_copy(update={"edition_id": edition_id})


def _cover(*, with_picture: bool, list_section: bool = True) -> Page:
    """A cover page: a masthead, a lead's label and title, and a picture or not."""
    primitives = [
        text(0, 0, role="masthead", words="The Daily Tea"),
        text(0, 30, role="label", group_id="cover:lead", words="The lead"),
        text(0, 60, role="title", group_id="cover:lead", words="A lead title"),
    ]
    if with_picture:
        primitives.append(picture(0, 90, 306, 200))
    if list_section:
        primitives.append(text(0, 320, role="heading", group_id="cover:list", words="A list"))
    return page(1, primitives, role="cover", section="cover", stock=True)


def _body(n: int, section: str = "") -> Page:
    """One body page of one block, named by its section or left unnamed."""
    return page(n, [text(0, 0, group_id="body:0")], section=section)


def test_a_plan_is_zero_away_from_itself() -> None:
    """The distance is a distance: an edition is not different from itself."""
    plan = _edition("a", [_cover(with_picture=True), _body(2, "lead")])
    assert distance(signature(plan), signature(plan)) == 0.0


def test_a_cover_picture_moves_the_cover_and_the_picture_share() -> None:
    """A picture on page 1 is one of the cover's three facts, and a page that draws one."""
    drawn = signature(_edition("a", [_cover(with_picture=True), _body(2)]))
    blank = signature(_edition("b", [_cover(with_picture=False), _body(2)]))
    moved = parts(drawn, blank)
    assert moved["cover"] == pytest.approx(1 / 3)
    assert moved["pictures"] == pytest.approx(0.5)
    assert distance(drawn, blank) == pytest.approx(sum(moved.values()) / len(moved))


def test_a_different_page_arc_is_a_different_structure() -> None:
    """Order and section names are the edition's shape, so a renamed page moves the part."""
    plain = signature(_edition("a", [_cover(with_picture=True), _body(2), _body(3)]))
    shaped = signature(
        _edition("b", [_cover(with_picture=True), _body(2, "lead"), _body(3, "rundown")])
    )
    assert parts(plain, shaped)["structure"] > 0.5
    assert distance(plain, shaped) > 0.0


def test_the_distance_stays_between_zero_and_one() -> None:
    """Two very different editions fill the scale; no pair goes past it."""
    small = signature(_edition("a", [_cover(with_picture=False, list_section=False)]))
    longer = [_body(n) for n in range(3, 12)]
    large = signature(_edition("b", [_cover(with_picture=True), _body(2, "lead"), *longer]))
    assert 0.0 < distance(small, large) <= 1.0
    assert all(0.0 <= value <= 1.0 for value in parts(small, large).values())


def test_a_matrix_is_symmetric_and_diagonal() -> None:
    """The printed matrix is the shape a reader expects: zero on it, one number per pair."""
    first = signature(_edition("a", [_cover(with_picture=True), _body(2)]))
    second = signature(_edition("b", [_cover(with_picture=False), _body(2, "lead")]))
    names, cells = matrix((first, second))
    assert names == ("a", "b")
    assert cells[0][0] == cells[1][1] == 0.0
    assert cells[0][1] == cells[1][0] > 0.0


# --- the corpus baseline: what the papers measure today, not what they should measure ---

#: Merge5 re-pin on More6 + Cover3 (24 Nov), measured on THIS tree with a probe that
#: prints ids, counts and distances only (no item text). Two causes move these numbers from
#: either branch's pins: Cover3 adds `cover:why`, a cover rank block and new lead kinds;
#: More6 adds one colophon page to EVERY paper and restates the desk detail line. Direction5's
#: one-frame plate and Chrome5's folio remain. All tuples, shares and means below are
#: re-measured together, not copied from a branch.

#: The fixture editions, as this tree composes them: page count, the cover's lead kind,
#: whether page 1 draws a picture, its block ids, and every page's `role:section` label.
#: r11 FairLand: the end panel now keeps its stated foot air; a panel too tall for the last
#: body page takes its own back cover. days-quiet (2 -> 3) and material-weekend (8 -> 9) gain
#: that closing page; no cover or body label moves. Probe: evidence/fair/probe-variety.log.
#: DK0457 (Cover): the opening index and the rank cell change every cover's `blocks`, and a
#: commerce item is no longer a feature, so heavy 16 -> 7 and live 50 -> 46 pages. The
#: type-led fullstory day now opens its lead and draws an Inside plate (50 -> 51 pages).
#: Probe: evidence/cover/variety-after.txt. Page labels and section order are unchanged.
# R23 re-pin collision: re-measured on the MERGED tree (PYTHONHASHSEED=0,
# evidence/merge/probe_variety_union.py). THREE causes on the same fixtures: Keep2's
# decision-59 host rows, Truth6b's amendment-12 printed figures, and Craft1c's token
# sheet. The fixture corpus is 58 pages with 6 unnamed body pages on the merged tree.
#: Amendment 13 §2 and §3: a long article's one cut can continue across pages, and
#: `desk_for` routes a 15-minute medium to news while a cut long read keeps its pacing.
#: Re-measured on this merged tree; these are baselines, never targets (module docstring).
#: Gate 21 (1 Dec), measured on lane/integration-health with
#: `evidence/integration-health/gen_variety_pins.py` (ids, counts and distances only).
#: Two causes, both older than this set except where named: the cover now prints a `cast`
#: row in place of the old `why`/`rank`/`list` trio, which moves EVERY cover's `blocks` and
#: its lead kind; and ruling 2's precedence (D36) hands the cover to the lead picture when
#: one passes its floor, so days-heavy and material-morning read `cover-lead`. The
#: consequence is stated where it is measured: the fixture corpus is now four editions
#: over five cover shapes, not two over six (test_the_sameness_baseline_holds_for_the_fixtures).
#: Amendment 20's shorter cuts move no fixture label; two fixtures gain the contents page
#: the paid sitting buys (days-nopix 7 -> 8, material-weekend 10 -> 11 pages).
#: Gate 22 (1 Dec), measured on 80a9dbbf with `gen_variety_pins.py`: the page-shapes fit law
#: landed (d9da2049), so a shape whose ink leaves its box now refuses itself and the desk
#: prints its next rung. Three fixtures end on a `back-cover:end` page they did not have, the
#: heavy day prints a second notices page and a rundown body page, and the reading day reflows
#: one page longer: the fixture corpus is 63 -> 69 pages and 7 -> 8 unnamed body pages, with
#: the cover shapes unchanged. More paper, not samer paper: the mean pair grows 0.4365 ->
#: 0.4437 and the consecutive mean 0.4800 -> 0.4881.
#: Re-pinned 19 December 2026 (curated-oracles-repin-1, audit cluster 7): pre-d8a and HEAD
#: signatures are identical; these pins predate the Anime/cover changes, so lead kinds, block
#: ids, page arcs and counts are re-measured on the current tree.
FIXTURES: dict[str, tuple[int, str, bool, tuple[str, ...], tuple[str, ...]]] = {
    "days-heavy": (
        15,
        "heading",
        True,
        ("cover-lead", "cover:cast"),
        (
            "cover:cover",
            "contents:contents",
            "contents:contents",
            "body:lead",
            "body:article",
            "body",
            "body:notices",
            "body:notices",
            "body:album",
            "body:article",
            "body:rundown",
            "body",
            "body",
            "back-cover:end",
            "colophon:colophon",
        ),
    ),
    "days-nopix": (
        9,
        "none",
        False,
        ("cover-lead-type", "cover:opening", "cover:cast"),
        (
            "cover:cover",
            "contents:contents",
            "body:lead",
            "body:article",
            "body:mixed",
            "body:notices",
            "body:album",
            "back-cover:end",
            "colophon:colophon",
        ),
    ),
    "days-quiet": (
        4,
        "heading",
        True,
        ("cover-lead-type-compact", "cover:cast"),
        (
            "cover:cover",
            "body:lead",
            "body:album",
            "colophon:colophon",
        ),
    ),
    "days-quiet-rundown": (
        3,
        "title",
        False,
        ("cover:rundown",),
        (
            "cover:cover",
            "body:rundown",
            "colophon:colophon",
        ),
    ),
    "days-reading": (
        13,
        "heading",
        True,
        ("cover-lead", "cover:cast"),
        (
            "cover:cover",
            "contents:contents",
            "body:lead",
            "body",
            "body:article",
            "body",
            "body:article",
            "body",
            "body:mixed",
            "body",
            "body:rundown",
            "body",
            "colophon:colophon",
        ),
    ),
    "days-watching": (
        9,
        "heading",
        True,
        ("cover-lead-video", "cover:cast"),
        (
            "cover:cover",
            "contents:contents",
            "contents:contents",
            "body:lead",
            "body:notices",
            "body:notices",
            "body:article",
            "body:rundown",
            "colophon:colophon",
        ),
    ),
    "material-morning": (
        6,
        "heading",
        True,
        ("cover-lead", "cover:cast"),
        (
            "cover:cover",
            "body:lead",
            "body",
            "body:notices",
            "body",
            "colophon:colophon",
        ),
    ),
    "material-weekend": (
        10,
        "heading",
        True,
        ("cover-lead", "cover:cast"),
        (
            "cover:cover",
            "contents:contents",
            "body:lead",
            "body",
            "body:notices",
            "body:notices",
            "body:album",
            "body:notices",
            "body:rundown",
            "colophon:colophon",
        ),
    ),
}

#: The private days on 16 November, as this tree composes them: page count, cover facts,
#: and the share of pages that carry a picture. r11 Clean: fullstory 0.383 -> 0.404 and
#: live 0.419 -> 0.452, because chrome-only removals let page 12 draw a picture on both.
#: DK0463 (CleanTrace, 23 Nov): the person_panel rule removes publisher author boxes from 13
#: Verge items, so their lengths shrink: fullstory 0.404 -> 0.340 (47 p, 16 pictures), live
#: 0.452 -> 0.419 (31 p, 13), watching-fullstory 0.654 -> 0.668, fullstory-live 0.405 -> 0.418.
#: DK0466 (FairFinish, 23 Nov): one cause moves the 16th's two days. Rarity from pool dates
#: and penalties that persist change their feature sets (ids in evidence/fair/fronts-diff.md):
#: fullstory 47 -> 50 pages, 16 -> 26 picture pages, and its lead becomes an item whose large
#: picture is refused as a beacon, so the cover reads type-only with no plate; live 31 -> 49
#: pages, 13 -> 26 picture pages. The other four days do not move.
#: r11 FairLand: the end-foot fix gives live's full close its own back cover, 49 -> 50 pages
#: with the same 26 picture pages (share 0.531 -> 0.52). The other five days do not move.
#: DK0457 on merge-gate: commerce refusal and one minute owner shorten the two long days;
#: the type cover takes its 56 px display token and prints an Inside plate. Probe: mg-variety.txt.
#: DK0471 Shapes (23 Nov): shape-aware frames at the picture's own aspect grow fullstory
#: 50 -> 51 pages; cover kinds and picture share are unchanged. The one-page delta was
#: measured at base 788135a5 and at the shape tree with the same open corpus (ids only in
#: /tmp/shape-{base,mine}.json). The optional dev backfill adds a second page in that
#: untracked mode; these pins are for the default corpus path CI composes.
#: Keep2 (26 Nov): a source whose only name is its host prints again on More rows. The
#: heavy day gains a back cover (8 -> 9 pages, share 0.375 -> 0.44444) and the live day
#: gains a back-cover:end page (share 0.58333 -> 0.5625); the other four days are unchanged.
#: Probe: evidence/merge/probe_variety_union.py, evidence/merge7/variety-keep2.txt.
#: R23 re-pin collision, re-measured on the MERGED tree (PYTHONHASHSEED=0,
#: evidence/merge/probe_variety_union.py). THREE causes on the same cells: Keep2's
#: decision-59 host rows, Truth6b's amendment-12 printed figures, and Craft1c's token
#: sheet (masthead/contents/folio types plus the phone grid). Pin follows the merged code;
#: neither side's numbers are carried forward. Main heavy 9/0.44444, craft 7/0.42857;
#: merged heavy 7/0.42857, live 58/0.43103, fullstory 53/0.4717, watching 5/0.6.
#: Gate part 2 re-pin, measured on b6fd321f with
#: harness-local/agent-workflow/evidence/gate-red-2/probe_variety_exact.py (numbers only).
#: Every existing day that moved first changes at 2f5f8628 and settles at 6967ce22 inside
#: the BodyCut merge dc340399; accepted ADR-0088 amendment 13 explains the moves: §2 lets
#: one cut continue across pages, §3 applies one threshold, and §4 removes the preview
#: family. heavy 7 -> 11 pages (share 0.42857 -> 0.36364); fullstory 53 -> 17
#: (0.4717 -> 0.35294) and its preview cover -> briefing; live 58 -> 19
#: (0.43103 -> 0.36842). quiet, nopictures and watching-15 do not move under that rule.
#: The new 28 November captures (live, live-events and watching) are added with their
#: measured shape; no earlier value is carried forward as a target.
# Re-measured 29 Nov on the merged tree (lane/integration): ADR-0088 amendment 20 ends
# leads at 2-3 minutes and featured stories at 1-2, so three captured days print fewer
# pages. Their picture shares and the distances that read those pages move with them.
# Re-measured 1 December 2026 on lane/integration-health (gate 21) with
# `evidence/integration-health/gen_variety_pins.py`. Four causes, in the order they landed:
# the cover prints a `cast` row instead of `why`/`rank`/`list` (set 18's cover work);
# amendment 20's one-to-three-minute leads; FX1b's truer body, which moved the 16th's two
# days; and ruling 2's precedence, which hands heavy-14's cover to its lead picture. The
# page counts are the paid sitting's: the two 16 November days print 24 and 29 pages where
# the pins recorded 14 and 16, and the 28 November pair prints 23 where they recorded 35
# (a shorter cut per lead, not a dropped paper: 3 contents pages and a colophon are printed).
#: Re-pinned 19 December 2026 (curated-oracles-repin-1, audit cluster 7): pre-d8a and HEAD
#: signatures are identical; the pins predate the Anime/cover changes and the room-wire days,
#: so every day shape is re-measured here and room-wire-2026-12-02 (four captures, 2 Dec) is
#: added as its own entry with its measured shape.
REAL: dict[str, tuple[int, str, bool, tuple[str, ...], float]] = {
    "quiet-2026-11-10": (
        3,
        "title",
        False,
        ("cover:quiet", "cover:cast"),
        0.666667,
    ),
    "nopictures-2026-11-13": (
        4,
        "title",
        False,
        ("cover:rundown",),
        0.25,
    ),
    "heavy-2026-11-14": (
        14,
        "heading",
        True,
        ("cover-lead", "cover:cast"),
        0.571429,
    ),
    "watching-2026-11-15": (
        6,
        "heading",
        True,
        ("cover-lead-video", "pairing", "cover:cast"),
        0.833333,
    ),
    "fullstory-2026-11-16": (
        38,
        "none",
        True,
        ("cover-lead-type", "cover:opening", "cover:cast"),
        0.368421,
    ),
    "live-2026-11-16": (
        42,
        "none",
        True,
        ("cover-lead-type", "cover:opening", "cover:cast"),
        0.452381,
    ),
    "live-2026-11-28": (
        29,
        "none",
        True,
        ("cover-lead-type", "cover:opening", "cover:cast"),
        0.310345,
    ),
    "live-2026-11-28-events": (
        29,
        "none",
        True,
        ("cover-lead-type", "cover:opening", "cover:cast"),
        0.310345,
    ),
    "watching-2026-11-28": (
        4,
        "title",
        False,
        ("cover:quiet", "cover:cast"),
        0.25,
    ),
    "room-wire-2026-12-02": (
        39,
        "heading",
        True,
        ("cover-lead", "cover:cast"),
        0.435897,
    ),
}

#: The mean distance of every fixture pair: one number for "how alike are our fixtures".
#: Re-pinned 19 November (r9, owner's quiet-cover ruling 84a12aa7): the quiet covers lost
#: their picks list, and the fixture pairs' mean moves 0.554 -> 0.5564 with their new shape.
#: r11 FairLand: two fixture back covers move the mean 0.5564 -> 0.5473.
# Direction5 (25 Nov merge): material-weekend's moved notices page takes the fixture mean
# 0.5373 -> 0.5319 on the merged tree.
# Gate 22: the fit law's fallback pages take it 0.4365 -> 0.4437 -- the fixtures differ more.
# Re-pinned 19 December 2026 (curated-oracles-repin-1, audit cluster 7): pre-d8a and HEAD
# signatures are identical; the fixture cover/blocks/page-arc changes move the mean 0.4437 ->
# 0.4515.
FIXTURE_MEAN_PAIR = 0.45149853854712824

#: Source-chrome refusal removes proven furniture; the exhibit register adds keyed rows.
#: Each private day against the next one captured, in day order, and the mean of them.
#: Re-pinned 19 November (Luna's r9 pass): the heavy day's cover pays the folio's new
#: Re-pinned 21 November (r10's grammar): the Spine/exhibit/fold changed the day shapes --
#: material-weekend's fifth page relabels body:mixed, heavy's picture share 0.812 -> 0.75
#: (the spine's rows carry more text per picture), and the r9 gap fix's pair settles
#: heavy-watching 0.687, nopix-heavy 0.818, fullstory-live 0.397, morning-weekend 0.68.
# r11 Clean: chrome removal freed a fullstory picture on page 12; its share and both
# distances that use it move with that one field.
#: DK0466 (FairFinish): Fair's new feature set moves watching-fullstory 0.668 -> 0.691;
#: the mean follows 0.6972 -> 0.703. Cause and item ids: evidence/fair/fronts-diff.md.
#: DK0468 Minutes (23 Nov): rundown rows under a quarter-minute print no length (rundown:read live 98 -> 74), which moves three pairs 1-3 thousandths on top of Fair's change.
#: r11 FairLand: the live close's own back cover moves its two distances; the mean follows.
#: DK0450 Dividers: 3352b94f's 13 repeated pictures leave fullstory and live (shares 0.449,
#: 0.4375); watching-fullstory 0.691 -> 0.705, fullstory-live 0.194 -> 0.201.
#: DK0463 Chrome4: site-frame text leaves bodies; 3352b94f becomes a short entry, so fullstory
#: 49 -> 48 and live 48 -> 46 pages (fewer text-only pages: shares 0.5417, 0.5);
#: watching-fullstory 0.705 -> 0.688, mean 0.7015.
#: DK0450 More2+More5 (25 Nov, merged tree): each day gains the colophon page, so one page
#: in every pair's signature is new and the four distances move together; no cover or body
#: label changes. Probe: evidence/more6/probe_law_rows + the variety signature itself.
#: Owner decision 59 (26 Nov): `group_source_name` reads the one owner in
#: `contracts.facts.printed_source_name`, so a source whose only name is its host prints on
#: More rows again. Re-measured on THIS merged tree (d3336397 + Keep2) with
#: evidence/merge/probe_variety_union.py: quiet-nopictures 0.392 -> 0.389, nopictures-heavy
#: 0.491 -> 0.524 (the heavy day gains a back cover, REAL 8 -> 9 pages), heavy-watching
#: 0.489 -> 0.466, watching-fullstory 0.609 unchanged; mean 0.49525 -> 0.497. Keep2 measured
#: 0.458/0.767/0.687/0.694 on its own base; Cover3's union changed those pages, so this is a
#: re-measure on the merged tree, not a pin carried from either branch. See keep2.txt.
#: Merged tree: 0.389 / 0.503 / 0.414 / 0.606, mean 0.478 (all three causes above).
#: Gate part 2 re-pin: BodyCut dc340399 (first 2f5f8628, settled 6967ce22), accepted
#: amendment 13 §2/§3/§4, moves the three old pairs below; quiet-nopictures holds 0.389.
#: The new 28 November capture adds the fullstory-16 -> live-28 pair. Exact values and the
#: mean are in gate-red-2/logs-variety-exact-b6fd321f.txt.
# Amendment 20's shorter cuts move four of the five consecutive-day distances.
#: Gate 21 re-pin (1 Dec): every pair moves with the cover's cast row and with the pages the
#: 16 November days gained; the mean follows 0.4501 -> 0.4800, so the papers are LESS alike
#: than the pins recorded, which is §2's direction.
#: Gate 22: the fit law's fallback pages move three pairs again and the mean 0.4800 -> 0.4881.
#: Re-pinned 19 December 2026 (curated-oracles-repin-1, audit cluster 7): pre-d8a and HEAD
#: signatures are identical; the pairs move with the current pages and the room-wire-2026-12-02
#: capture adds the live-2026-11-28 -> room-wire pair; the mean moves 0.4881 -> 0.4505.
CONSECUTIVE = {
    ("quiet-2026-11-10", "nopictures-2026-11-13"): 0.398,
    ("nopictures-2026-11-13", "heavy-2026-11-14"): 0.682,
    ("heavy-2026-11-14", "watching-2026-11-15"): 0.437,
    ("watching-2026-11-15", "fullstory-2026-11-16"): 0.69,
    ("fullstory-2026-11-16", "live-2026-11-28"): 0.188,
    ("live-2026-11-28", "room-wire-2026-12-02"): 0.308,
}
CONSECUTIVE_MEAN = 0.4504855578978821

#: Source-chrome refusal changes fullstory's distances from watching and live.
#: Named pairs from the matrix, so a shift in one part of the corpus is named.
#: Re-pinned 19 November (r9, owner's quiet-cover ruling 84a12aa7): the quiet cover no
#: longer prints a picks list (fit.cover_picks_absent), so 'cover:list' leaves both quiet
#: pins and the quiet-watching pair distance moves 0.468 -> 0.49 with the cover's new shape.
#: Re-pinned again the same day (Luna's r9 pass): the cover's closing lines now stand one
#: stated gap above the folio, and the tight fixture covers pay the step with one list row
#: (fit.cover_list_cut), so the two fixture pairs each move a thousandth: 0.429 -> 0.428
#: and 0.682 -> 0.681.
# ADR-0088 a10 §1: item lengths and desk tails print the ledger's settled cost, so one
# measured pair moves from 0.401 to 0.405; the other pairs and their order are unchanged.
#: DK0466 (FairFinish): the same two feature sets make fullstory and live read more alike
#: (0.418 -> 0.198) and push watching-fullstory apart (0.668 -> 0.691); no other pair moves.
#: DK0468 Minutes: quiet-watching 0.49 -> 0.483 (watching's rundown:read 30 -> 23); fullstory-live 0.198 -> 0.196.
#: r11 FairLand: the two back-cover pairs move with their new closing pages.
#: Chrome3 (23 Nov): the same removal of The Verge's page frame shortens fullstory and
#: live alike, so that pair moves 0.194 -> 0.213; no other pair moves.
#: DK0450 More2+More5 (25 Nov, merged tree): the colophon page every edition now ends with
#: moves all four named pairs; the fixture pairs' mean is unchanged (0.493).
#: Owner decision 59 (26 Nov): the two long papers regain host source lines on their More
#: rows. Re-measured on THIS merged tree with evidence/merge/probe_variety_union.py:
#: quiet-watching 0.351 -> 0.354 and fullstory-live 0.213 -> 0.225; the two fixture pairs
#: (0.34, 0.498) and their mean (0.47873) are unchanged. Keep2's own base measured 0.419 and
#: 0.215; Cover3's union moved the pages those pins describe.
# R23 re-pin collision, re-measured on the merged tree (PYTHONHASHSEED=0): Keep2's
# decision 59 host rows move the two corpus pairs to 0.354 / 0.225; Truth6b's amendment 12
# printed figure moves the material fixture pair to 0.499. The days fixture pair holds 0.34.
#: Merged tree: 0.368 / 0.535 / 0.439 / 0.226 (all three causes above).
#: Amendment 13 re-pin, measured on this merged tree: the cut changes the body
#: sequence of the two fixture days and of fullstory, so those three distances move.
#: Gate 21 (1 Dec), measured on lane/integration-health: the cover's cast row and the pages
#: the 16 November days gained move all four named pairs. heavy-reading 0.36 -> 0.209 (both
#: fixture papers now open on a picture lead, so their first pages read alike), morning-weekend
#: 0.468 -> 0.31, quiet-watching 0.439 -> 0.496, fullstory-live 0.072 -> 0.278.
#: Gate 22: the fit law's fallback pages move them again -- heavy-reading 0.209 -> 0.229,
#: morning-weekend 0.31 -> 0.316, quiet-watching 0.496 -> 0.497, fullstory-live 0.278 -> 0.243.
#: Re-pinned 19 December 2026 (curated-oracles-repin-1, audit cluster 7): pre-d8a and HEAD
#: signatures are identical; the cover/fixture changes move all four pairs again --
#: heavy-reading 0.229 -> 0.21, morning-weekend 0.316 -> 0.255, quiet-watching 0.497 -> 0.516,
#: fullstory-live 0.243 -> 0.122.
PAIRS = {
    ("days-heavy", "days-reading"): 0.21,
    ("material-morning", "material-weekend"): 0.255,
    ("quiet-2026-11-10", "watching-2026-11-15"): 0.516,
    ("fullstory-2026-11-16", "live-2026-11-16"): 0.122,
}


@pytest.fixture(scope="module")
def measured() -> tuple[Composed, ...]:
    """Every edition this tree composes once, so the module composes the corpus once.

    A machine without the owner's corpus skips: the fixture editions are composed from the
    private captures too, and `harness-local/` is not carried by a worktree (GAP-09).
    """
    if not CORPUS.is_dir():
        pytest.skip(f"the private corpus is absent ({CORPUS}); harness-local/ is untracked")
    return corpus().editions


def _signatures(measured: tuple[Composed, ...], kind: str | None = None) -> dict[str, Signature]:
    """The signatures by edition id, of one corpus kind or of all of them."""
    return {
        entry.edition_id: signature(entry.page_plan)
        for entry in measured
        if kind is None or entry.kind == kind
    }


def _measured(baseline: dict[str, tuple], readings: dict[str, Signature]) -> dict[str, tuple]:
    """What the pins compare: the same tuple shape for every edition."""
    return {
        edition_id: (
            reading.page_count,
            reading.cover.lead_kind,
            reading.cover.picture,
            reading.cover.blocks,
        )
        for edition_id, reading in readings.items()
        if edition_id in baseline
    }


def test_the_fixture_editions_are_the_shape_they_are_today(measured: tuple[Composed, ...]) -> None:
    """Page counts, covers and every page label of the eight fixture editions."""
    readings = _signatures(measured, "fixture")
    assert set(readings) == set(FIXTURES)
    assert _measured(FIXTURES, readings) == {
        edition_id: pinned[:4] for edition_id, pinned in FIXTURES.items()
    }
    for edition_id, pinned in FIXTURES.items():
        assert readings[edition_id].page_labels == pinned[4], edition_id


def test_the_sameness_baseline_holds_for_the_fixtures(measured: tuple[Composed, ...]) -> None:
    """The sameness the fixtures show today: the commonest cover shape, and unnamed pages.

    The six covers (owner, 16 November) chose by the day's shape. Round 3 of the compositor
    stopped drawing a picture with no file as a plate (DK0402's request), so two covers that
    differed only by an empty frame read alike and the covers lane owed the variety back.

    It is back (DK0397): the cover's shape is the day's material, not its picture. The commonest
    cover is now three fixtures over five shapes — briefing (twice), quiet, rundown, video lead,
    and the type-only/picture lead. When these numbers were pinned the corpus was 40 pages and
    4 unnamed body pages; the re-pin below moved both.

    Re-pinned 17 November (DK0408): the fixture corpus's pictures now state a file, so the
    picture-led covers draw one and the three picture-led days say `picture=True`. That is the
    fix showing up, not a compositor move: the commonest cover is now two fixtures over six
    shapes, 44 pages and 5 unnamed body pages, and every distance in the corpus grew (mean pair
    0.432 -> 0.544). More variety is §2's direction, so the pins follow the paper.

    Re-pinned 18 November (DK0409-0411): the end mark gives the nopix day a back-cover
    page, and the section-line fix names the heavy day's eighth page as the mixed page
    it always printed, so the corpus is 45 pages and 4 unnamed body pages. The live day
    loses the chrome its items carried and stands further from the full-story day. The
    pins follow the paper again; the consecutive mean moves 0.692 -> 0.698.

    Re-pinned 1 December (gate 21): the cover prints a cast row in place of the old
    why/rank/list trio, and ruling 2 hands the cover to a lead picture that passes its
    floor, so four fixtures now print the picture lead over five distinct shapes where the
    pin read two over six. That is the cost of the ruling and it is stated, not blessed: a
    picture day's *content* differs, but its cover SHAPE no longer does. More distinct cover
    shapes on picture days is a new family in `covers.json`, not a different rank here.
    The two fixtures that gained the paid sitting's second contents page make 63 pages.

    Re-pinned 1 December (gate 22): the page-shapes fit law (d9da2049) refuses a shape whose
    ink leaves its box, and the desk prints its next rung instead, so the fixtures carry six
    more pages and one more unnamed body page. The cover sameness did NOT move (still four
    over five shapes), which is why this pin reads 8 and 69 and nothing else.
    """
    readings = _signatures(measured, "fixture")
    covers = Counter(reading.cover for reading in readings.values())
    assert covers.most_common(1)[0][1] == 4, covers
    assert len(covers) == 5, covers
    pages = [label for reading in readings.values() for label in reading.page_labels]
    # More6 (25 Nov merge): every paper gains a More page and a colophon page, so the fixture
    # corpus is 54 pages (47 + 7 colophon pages) and the unnamed body pages are unchanged at 5
    # (Direction5's material-weekend reflow).
    # Amendment 13 §2/§3: cut continuations add three fixture body pages. Decision 33's
    # one colophon page per fixture still holds, so the corpus is 61 pages.
    # Gate 21 (1 Dec): the paid sitting's second contents page on days-nopix and
    # material-weekend makes 63.
    # Gate 22 (1 Dec): the fit law's fallback rungs print six more fixture pages -- three
    # back covers, the heavy day's second notices page and its rundown body page, and one
    # more reading page -- so the corpus is 69 pages and 8 unnamed body pages.
    # Re-pinned 19 December 2026 (curated-oracles-repin-1, audit cluster 7): pre-d8a and HEAD
    # agree; the current cover/fixture pages carry 11 unnamed body pages, the corpus still 69.
    assert pages.count("body") == 11, pages
    assert len(pages) == 69


def test_the_fixture_pairs_are_as_different_as_they_are_today(
    measured: tuple[Composed, ...],
) -> None:
    """One mean over every fixture pair: the corpus's own variety, pinned as a baseline."""
    readings = list(_signatures(measured, "fixture").values())
    pairs = [
        distance(first, second)
        for index, first in enumerate(readings)
        for second in readings[index + 1 :]
    ]
    assert sum(pairs) / len(pairs) == pytest.approx(FIXTURE_MEAN_PAIR, abs=0.0005)


@pytest.mark.skipif(not CORPUS.is_dir(), reason="the private corpus is not here")
def test_the_private_days_are_the_shape_they_are_today(measured: tuple[Composed, ...]) -> None:
    """Page counts, covers and picture shares of the six captured days."""
    readings = _signatures(measured, "real")
    assert set(readings) == set(REAL)
    assert _measured(REAL, readings) == {
        edition_id: pinned[:4] for edition_id, pinned in REAL.items()
    }
    for edition_id, pinned in REAL.items():
        assert readings[edition_id].picture_share == pytest.approx(pinned[4], abs=0.0005)


@pytest.mark.skipif(not CORPUS.is_dir(), reason="the private corpus is not here")
def test_consecutive_days_are_as_far_apart_as_they_are_today(
    measured: tuple[Composed, ...],
) -> None:
    """Yesterday against today: one edition a day, a day's other editions left out.

    A day the station composes twice (the plain day and another reading of it) is the same
    day re-shot, not the next day, so it is not a consecutive pair: the measure is the
    paper's pacing from one day to the next.
    """
    order = [entry for entry in measured if entry.kind == "real"]
    got = {
        (first.edition_id, second.edition_id): distance(
            signature(first.page_plan), signature(second.page_plan)
        )
        for first, second in day_pairs(order)
    }
    assert set(got) == set(CONSECUTIVE)
    assert {pair: round(value, 3) for pair, value in got.items()} == CONSECUTIVE
    assert sum(got.values()) / len(got) == pytest.approx(CONSECUTIVE_MEAN, abs=0.0005)


@pytest.mark.skipif(not CORPUS.is_dir(), reason="the private corpus is not here")
def test_named_pairs_keep_their_distance(measured: tuple[Composed, ...]) -> None:
    """A handful of pairs across the corpus, so a shift names the editions it moved."""
    readings = _signatures(measured)
    got = {(first, second): distance(readings[first], readings[second]) for first, second in PAIRS}
    assert {pair: round(value, 3) for pair, value in got.items()} == PAIRS
