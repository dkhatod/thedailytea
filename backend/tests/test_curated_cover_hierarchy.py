"""A type-led front's hierarchy is a design, not what is left when the picture gives way.

The cover drops a lead picture it cannot serve (ADR-0121 am.01) and takes its text front. The
front it takes read as a hole-filler: on `2026-12-01` page 1 the lead title set at **40 px** while
the pictured front set the same words at **64 px**, the page spread its spare over **eleven** bands
of 51-73 px, and the lead's own `TL;DR:` paragraph — the standfirst a reader expects under a
headline — never printed, because the type front's opening was composed for one family name only.

Three facts, each measured on the real night, are what "a front page" means here:

1. **the largest step the frame allows** is the type role's own fit ladder (`TypeSpec.sizes` with
   its line cap), never a size written in code and never a step that depends on whether a picture
   printed;
2. **one air band** between the masthead and the lead block, the block glued at the style's own
   spacing, the closing furniture on the foot;
3. **a standfirst** — the lead's stated deck, else its own first whole paragraphs — under the
   headline, when the lead states no deck.

Every one of those is style data: the tests below assert a number the style decided, and the
falsifier for a hard-coded size is `test_every_type_led_front_sets_its_headline_from_a_ladder`.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from itertools import pairwise
from typing import Any, Literal

import pytest

from app.curated.contracts.absence import stem
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PagePlan
from app.curated.flow.block_parts import Part
from app.curated.flow.book import cuts_for
from app.curated.probes.day_source import MEASURED
from app.curated.probes.review import compose, one_day_edition, rhythm_score
from app.curated.styles import load_style

DAY = "day-2026-12-01"
STYLE = load_style()
CUTS = cuts_for(STYLE)
LEAD = "fc076b69-715f-4713-8f3d-6735f4a55baa"


def _needs_corpus() -> None:
    if not (MEASURED / f"{DAY}.json").is_file():
        pytest.skip(f"the measured corpus is absent ({MEASURED}); harness-local/ is untracked")


@pytest.fixture(scope="module")
def day() -> tuple[Any, dict[str, ItemFacts]]:
    """The real night's editorial plan and its pool, loaded once: the compose is the cost."""
    _needs_corpus()
    loaded = one_day_edition(DAY, directory=MEASURED, desks=True)
    return loaded.plan, {item.item_id: item for item in loaded.pool}


def _composed(plan: Any, pool: Mapping[str, ItemFacts], **kwargs: Any) -> PagePlan:
    return compose(
        style=STYLE, plan=plan, facts=pool, cuts=CUTS, frame_id="a4", judge=rhythm_score, **kwargs
    )


@pytest.fixture(scope="module")
def pictured(day: tuple[Any, dict[str, ItemFacts]]) -> PagePlan:
    """The night as it prints when the shooter can serve the lead's photograph."""
    return _composed(*day)


@pytest.fixture(scope="module")
def unpictured(day: tuple[Any, dict[str, ItemFacts]]) -> PagePlan:
    """The same night with the picture the rehearsal cannot serve withheld: the text front."""
    plan, pool = day
    lead = pool[LEAD]
    assert lead.picture is not None and lead.picture.url
    return _composed(plan, pool, cannot_serve={stem(lead.picture.url)})


def _title(paper: PagePlan) -> Any:
    """The cover's lead title: the one title primitive on page one."""
    titles = [
        part for part in paper.pages[0].primitives if part.type == "text" and part.role == "title"
    ]
    assert titles, "the cover printed no lead title"
    return max(titles, key=lambda part: int(getattr(part, "size_px", 0) or 0))


# --------------------------------------------------------- 1. the largest admissible step


def test_a_text_front_sets_the_lead_at_the_pictured_fronts_step(
    pictured: PagePlan, unpictured: PagePlan
) -> None:
    """The same words, one front with a picture and one without, set in the same step.

    Today the text front sets them at 40 px and the pictured front at 64 px: the paper's
    hierarchy is a function of whether a photograph arrived, which is not a design decision a
    reader can be told. A refused still is not a smaller still (`cover_page`'s own docstring).
    """
    before, after = _title(pictured), _title(unpictured)
    assert (after.cut, after.size_px) == (before.cut, before.size_px), (
        f"the text front sets the lead at {after.size_px} px, the pictured front at "
        f"{before.size_px} px, for the same words at the same measure"
    )


def test_every_type_led_front_sets_its_headline_from_a_ladder() -> None:
    """A type-led family's title role states its own ladder: the step is data, never a number.

    The falsifier for a size written into the composer: a style that states `sizes` hands the
    choice to the typesetter (`block_text` keeps the largest rung whose words fit the role's
    line cap), and a composer that writes a size instead would leave this row unread.
    """
    ladders: dict[str, str] = {}
    for family in STYLE.cover_families:
        block = STYLE.blocks.get(family.lead_block)
        if family.picture or block is None:
            continue
        role = _title_role(block.primitives)
        if role is not None and STYLE.types[role].sizes:
            ladders[family.family_id] = role
    assert {"sections", "briefing", "type-only"} <= set(ladders), (
        f"a type-led family prints its lead in a role with no fit ladder: {sorted(ladders)}"
    )
    for name, role in ladders.items():
        spec = STYLE.types[role]
        assert spec.lines, f"{name}'s lead title role {role!r} states no line cap"
        assert min(spec.sizes or ()), f"{name}'s lead title role {role!r} states no ladder"
        assert min(spec.sizes or ()) >= 40, "the ladder's floor is body weight, not display type"


def _title_role(primitives: list[Any]) -> str | None:
    """The block's display line: the text style it prints at its own largest step."""
    sizes: dict[str, float] = {}
    for one in _text_parts(primitives):
        style = str(getattr(one, "style", "") or "")
        spec = STYLE.types.get(style)
        if spec is not None:
            sizes[style] = float(spec.size_px)
    if not sizes:
        return None
    return max(sizes, key=lambda name: sizes[name])


def _text_parts(primitives: list[Any]) -> list[Any]:
    """Every text primitive in a block tree."""
    out: list[Any] = []
    for one in primitives:
        if getattr(one, "type", "") == "text":
            out.append(one)
        out.extend(_text_parts(list(getattr(one, "children", ()) or ())))
    return out


# ------------------------------------------------------------------- 2. one air band


def test_the_air_policy_leaves_one_band_and_glues_the_rest() -> None:
    """`one_band` puts every spare pixel in one place: the gap under the masthead.

    The unit of the claim, with no type bearings in it: five blocks stacked with no gap at all
    (which is what `stack` prints) become a page where exactly one gap is deeper than the stated
    step, and every other gap is exactly that step. The band takes everything the front could not
    spend on the story.
    """
    from app.curated.flow.furniture.cover_air import one_band
    from app.curated.flow.furniture.page_build import stack

    def block(lines: int) -> list[Part]:
        return [part(text=17, lines=lines)]

    rule = part(text=None, lines=0, type_="rule")
    head = [*block(2), rule]
    parts = stack([head, block(4), block(6), block(2), block(1)])
    glued, band = one_band(parts, head, room=600, glue_px=24)
    gaps = _gaps(glued)
    assert gaps[0] == max(gaps), f"the band is not under the masthead: {gaps}"
    assert gaps[1:] == [24, 24, 24], f"a second gap breathes: {gaps}"
    assert band == gaps[0] > 24, "the band the page states is not the band it left"
    assert max(one.y_px + one.height_px for one in glued) == 600, "the page did not come out full"


def part(*, text: float | None, lines: int, type_: Literal["text", "rule"] = "text") -> Part:
    return Part(
        type=type_,
        role="body" if text else "rule",
        tone="ink",
        cut="c",
        size_px=text or 0.0,
        line_px=25 if text else 0,
        w_px=646,
        height_px=(25 * lines) if text else 1,
        lines=(),
    )


def _gaps(parts: list[Part]) -> list[int]:
    """The air between a flat stack's bands, in order, in px."""
    tops: dict[int, int] = {}
    for one in parts:
        tops[one.y_px] = max(tops.get(one.y_px, 0), one.y_px + one.height_px)
    ys = sorted(tops)
    return [nxt - tops[y] for y, nxt in pairwise(ys)]


def test_a_text_front_breathes_above_the_lead_not_under_it(unpictured: PagePlan) -> None:
    """The deepest gap on page one stands above the headline, where a front page breathes.

    Before this lane the deepest gaps were under it (73 px between the headline and the credit,
    65 under the credit): the page breathed between the parts of the lead, not before it.
    """
    assert _breathes_above_the_lead(unpictured), "the front does not breathe above the lead"


def _gaps_of(paper: PagePlan) -> list[int]:
    """The gaps between page one's bands, in the order they print."""
    tops: dict[int, int] = {}
    for prim in paper.pages[0].primitives:
        y = int(getattr(prim, "y_px", 0) or 0)
        tops[y] = max(tops.get(y, 0), y + int(getattr(prim, "h_px", 0) or 0))
    ys = sorted(tops)
    return [nxt - tops[y] for y, nxt in pairwise(ys)]


def _breathes_above_the_lead(paper: PagePlan) -> bool:
    """Whether page one's deepest gap stands before the lead title, and is a real band."""
    tops: dict[int, list[Any]] = {}
    for prim in paper.pages[0].primitives:
        tops.setdefault(int(getattr(prim, "y_px", 0) or 0), []).append(prim)
    ys = sorted(tops)
    feet = {y: max(int(getattr(p, "h_px", 0) or 0) + y for p in tops[y]) for y in ys}
    gaps = [nxt - feet[y] for y, nxt in pairwise(ys)]
    deepest = max(gaps)
    title = next(y for y in ys if any(getattr(p, "role", "") == "title" for p in tops[y]))
    return gaps.index(deepest) < ys.index(title) and deepest >= STYLE.tokens.spacing_px[-2]


#: The pictured cover of this night, pinned part for part: `(type, role, size_px, y_px, h_px)`
#: for page one, in order, recorded on `e066f1ba` (`main` before this lane) and unchanged by it.
#: A text front's air and step are not the pictured front's, and this digest is how that is proved
#: here; `page_png.py --day 2026-12-01 --pages 1` reproduces it at the reader.
PICTURED_PAGE_ONE = (
    ("text", "masthead", 88, 56, 83),
    ("text", "label", 15, 150, 17),
    ("text", "label", 15, 150, 17),
    ("rule", "rule", 0, 190, 1),
    ("text", "label", 15, 202, 17),
    ("text", "title", 64, 239, 180),
    ("text", "credit", 13, 439, 20),
    ("picture", "picture", 0, 484, 363),
    ("text", "label", 12, 859, 14),
    ("text", "label", 15, 883, 18),
    ("text", "heading", 24, 883, 56),
    ("text", "label", 12, 883, 18),
    ("text", "label", 15, 949, 18),
    ("text", "heading", 24, 949, 56),
    ("text", "label", 12, 949, 18),
    ("text", "label", 15, 1015, 18),
    ("text", "heading", 24, 1015, 28),
    ("text", "label", 12, 1015, 18),
    ("rule", "rule", 0, 1065, 1),
    ("text", "folio", 11, 1078, 11),
    ("text", "folio", 11, 1078, 11),
)


def test_the_pictured_cover_is_the_cover_it_was(pictured: PagePlan) -> None:
    """The pictured front's page one, part for part, is the page one it printed before.

    This lane changes the *text* front. A change that also moved the pictured cover's step, its
    picture or a single y would be a different paper on every day whose photograph arrived.
    """
    got = tuple(
        (
            part.type,
            str(part.role),
            int(getattr(part, "size_px", 0) or 0),
            int(getattr(part, "y_px", 0) or 0),
            int(getattr(part, "h_px", 0) or 0),
        )
        for part in pictured.pages[0].primitives
    )
    assert got == PICTURED_PAGE_ONE


# ----------------------------------------------------------------- 3. a standfirst, or the body


def test_a_lead_with_no_deck_prints_its_own_words_under_the_headline(
    day: tuple[Any, dict[str, ItemFacts]], unpictured: PagePlan
) -> None:
    """No stated deck, so the lead's own opening is the standfirst: never a bare headline.

    Printed rule 10 asks a standfirst to say something the headline and the first paragraph do
    not; this lead states no deck at all (`deck=None`), and its summary is its own title, so the
    only honest standfirst is the words its body already opens with. Before this lane the page
    printed neither, because the opening was composed for one family name only.
    """
    _plan, pool = day
    lead = pool[LEAD]
    assert not lead.deck, "this test is about a lead that states no deck"
    under = [
        part
        for part in unpictured.pages[0].primitives
        if part.type == "text" and part.role in {"deck", "body"}
    ]
    assert under, "the text front printed a headline and nothing under it"
    printed = " ".join(line.text for part in under for line in part.lines)
    assert len(printed.split()) >= 12, f"the standfirst is {len(printed.split())} words: a label"
    assert printed.strip().casefold() != str(lead.title).strip().casefold(), (
        "the standfirst is the headline again"
    )


# --------------------------------------------------------------- 4. the reason the colophon prints


def test_the_type_front_states_its_hierarchy_for_the_colophon(unpictured: PagePlan) -> None:
    """One reason, `layout.cover.type_led`, carrying the step, the band count and the standfirst."""
    reasons = [one for one in unpictured.findings if one.code == "layout.cover.type_led"]
    assert len(reasons) == 1, f"the hierarchy is stated {len(reasons)} times, not once"
    reason = reasons[0]
    assert reason.kind == "layout"
    assert reason.params["step"] == int(_title(unpictured).size_px or 0), (
        "the stated step is not the step the page printed"
    )
    assert reason.params["bands"] == 1, "a type front breathes in one band"
    assert int(reason.params["band_px"] or 0) > 0, "the stated band is not a measurement"
    assert reason.params["deck"] in {"none", "summary"}


def test_the_type_front_reason_has_a_sentence_the_colophon_prints() -> None:
    """The reason's label exists and names every param, so the colophon prints a sentence.

    A code with no row in `words.json` is a reason the reader never sees; a label with the wrong
    placeholder is a colophon line reading `{step}` at a reader (page kit §4).
    """
    label = STYLE.reason_text.get("layout.cover.type_led")
    assert label is not None, "`layout.cover.type_led` prints no sentence in the colophon"
    assert set(re.findall(r"\{(\w+)\}", label.says)) == {"step", "bands", "band_px", "deck"}
    assert label.control.strip(), "a reason with no control is a complaint, not a decision"


# --------------------------------------------------------------- 5. the phone, data alone


def test_the_phone_front_takes_its_own_step_from_the_same_row(
    day: tuple[Any, dict[str, ItemFacts]], unpictured: PagePlan
) -> None:
    """One block row, two frames, two steps: the token's phone column decides, not a branch."""
    plan, pool = day
    lead = pool[LEAD]
    phone = compose(
        style=STYLE,
        plan=plan,
        facts=pool,
        cuts=CUTS,
        frame_id="phone",
        judge=rhythm_score,
        cannot_serve={stem(lead.picture.url)} if lead.picture and lead.picture.url else (),
    )
    a4_step = int(_title(unpictured).size_px or 0)
    phone_step = int(_title(phone).size_px or 0)
    assert phone_step < a4_step, (
        f"the phone set the lead at {phone_step} px and the a4 at {a4_step} px: "
        "the narrow frame must take the token's own phone step"
    )
    # A phone front is 664 px of room, so it spends its air before its story: the standfirst prints
    # and the band shrinks. What must not happen is the inverse - a deep hole and no words.
    words = [
        line.text
        for part in phone.pages[0].primitives
        if part.role in {"deck", "body"}
        for line in part.lines or ()
    ]
    assert len(" ".join(words).split()) >= 12, (
        "the phone front printed a headline and nothing under it"
    )
    assert max(_gaps_of(phone)) <= max(STYLE.tokens.spacing_px) + 3 * STYLE.types["deck"].line_px, (
        f"the phone front leaves a hole: {max(_gaps_of(phone))} px"
    )


# ------------------------------------------------- 6. the middle register (14 December review)


def _text_styles(primitives: list[Any]) -> list[str]:
    """Every text style a run of primitives prints, in reading order."""
    out: list[str] = []
    for one in primitives:
        if getattr(one, "type", "") == "text":
            out.append(str(getattr(one, "style", "")))
        out.extend(_text_styles(list(getattr(one, "children", ()) or ())))
    return out


def _one_style(primitives: list[Any]) -> str:
    styles = _text_styles(primitives)
    assert len(styles) == 1, f"the band prints {len(styles)} text rows, not one: {styles}"
    assert styles[0] in STYLE.types, f"the band prints `{styles[0]}`, a style the sheet has not"
    return styles[0]


def test_the_front_has_a_second_register_between_the_headline_and_the_body() -> None:
    """Three registers, read from the style: the standfirst is the rung under display type.

    The review of the 64 px front measured byline 13.5 px, standfirst 17 px and rows 24 px — a
    step or two apart — so between the headline and the body there was no second step at all and
    the eye fell from 64 px straight into body copy. The rung is the style's own standfirst row,
    never a size written into the composer: a composer that set 20 px itself would leave this
    row unread, and reverting the row to `deck` puts the step back on the body's and fails here.
    """
    body = STYLE.types["body"]
    display = STYLE.types["cover-lead-title"]
    standfirst = STYLE.types[_one_style(STYLE.blocks["cover-opening-text"].primitives)]
    assert body.size_px < standfirst.size_px < display.size_px, (
        f"the standfirst sets at {standfirst.size_px} px: not a step between the body's "
        f"{body.size_px} and the headline's {display.size_px}"
    )
    assert standfirst.size_px >= 20, (
        f"the middle register is {standfirst.size_px} px: a rung of body copy, not a standfirst"
    )
    assert standfirst.cut == body.cut, (
        f"the standfirst is set in {standfirst.cut}, the body in {body.cut}: a standfirst is text"
    )
    assert standfirst.line_px > body.line_px, "the standfirst sets tighter than the body it leads"


def _primitives(paper: PagePlan) -> list[Any]:
    return list(paper.pages[0].primitives)


def _foot(part: Any) -> int:
    return int(part.y_px or 0) + int(part.h_px or 0)


def _standfirst(paper: PagePlan) -> Any:
    """The words under the headline: the deepest body-size run above the page's label band."""
    under = [
        part
        for part in _primitives(paper)
        if part.type == "text" and part.role in {"deck", "body"} and part.lines
    ]
    assert under, "the text front printed a headline and nothing under it"
    return max(under, key=lambda part: int(part.size_px or 0))


def _labelled(paper: PagePlan, text: str) -> Any:
    """The page's own label for a group, by the words it prints (case-insensitive)."""
    for part in _primitives(paper):
        printed = " ".join(line.text for line in part.lines or ()).strip()
        if printed.casefold() == text.casefold():
            return part
    raise AssertionError(f"page one prints no {text!r} label")


def _rules_between(paper: PagePlan, top: int, foot: int) -> list[int]:
    return sorted(
        int(part.y_px or 0)
        for part in _primitives(paper)
        if part.type == "rule" and top < int(part.y_px or 0) < foot
    )


def test_also_today_opens_a_department_under_the_standfirst(unpictured: PagePlan) -> None:
    """A label band: its own rule and a band of air above it, never the standfirst's last line.

    Before this lane the label stood 24 px under the standfirst's foot — less than the standfirst's
    own 25 px leading — so it read as that paragraph's last sentence. A department opens with a
    rule of its own and a band of air (`spacing_px`'s deepest step), then the group's rows.
    """
    standfirst = _standfirst(unpictured)
    label = _labelled(unpictured, "also today")
    band = int(label.y_px or 0) - _foot(standfirst)
    assert band >= max(STYLE.tokens.spacing_px), (
        f"the label stands {band} px under the standfirst: a paragraph's own leading, not a band"
    )
    assert len(_rules_between(unpictured, _foot(standfirst), int(label.y_px or 0))) == 1, (
        "the label band prints no single rule of its own above it"
    )


def test_no_two_rules_on_the_front_stand_a_line_apart(unpictured: PagePlan) -> None:
    """One rule per seam. Two hairlines a line-height apart read as an accident, not a pair.

    Measured before this lane: page one printed rules at y=567 and y=604 — 37 px apart, the
    lead block's closing rule under the opening band's own. A deliberate pair states its gap; a
    gap under the style's deepest step states nothing.
    """
    rules = sorted(int(part.y_px or 0) for part in _primitives(unpictured) if part.type == "rule")
    close = [(a, b) for a, b in pairwise(rules) if b - a < max(STYLE.tokens.spacing_px)]
    assert not close, f"page one stands rules at {close[0]} — under one band of air apart"


def test_the_credit_hangs_off_the_headline_it_credits(unpictured: PagePlan) -> None:
    """A credit belongs to its headline: one stated step under it, and one rule to the story.

    Before this lane the credit stood 48 px under the headline's foot and 42 px above the next
    rule, so it belonged to neither: a byline floating between two bands. The gap the page may
    spend under a credit is the front's own step (`cover_air.glue_px`), and the rule that
    separates the standfirst prints once, between the credit and the story's first words.
    """
    from app.curated.flow.furniture.cover_air import glue_px

    title = _title(unpictured)
    credit = next(
        part for part in _primitives(unpictured) if part.type == "text" and part.role == "credit"
    )
    step = glue_px(STYLE)
    assert int(credit.y_px or 0) - _foot(title) <= step, (
        f"the credit stands {int(credit.y_px or 0) - _foot(title)} px under the headline: "
        f"more than the front's own {step} px step"
    )
    assert len(_rules_between(unpictured, _foot(credit), _foot(_standfirst(unpictured)))) == 1, (
        "the rule between the credit and the standfirst prints zero or two times"
    )
