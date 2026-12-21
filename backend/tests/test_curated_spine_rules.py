"""The page kit's truth rules, measured on the primitives the plan prints (DK0467 steps 3-5).

The r11 reader saw three defects that the model fields cannot prove, so each is read off the
plan's own primitives here, as `_committed` geometry:

1. **A cover row's children share a baseline.** `cover_air.spread` spread the spare by part
   index, so a row's right child sat `extra` px below its left (live a4 p01, the masthead row
   at y=159/166). A band - every part that shares a y - moves as one.
2. **One rule separates rows, one foot rule closes the band.** A brief or rundown row prints
   its own trailing rule and the spine added a foot rule at the datum on top of it: the review
   saw 10/17/37 px double rules and 2 px bars (live a4 p06).
3. **No rule-to-text contact at 0 px.** The `_fill` last resort placed a row that only fitted
   in `spare` flush on the cell's own rule (live a4 p06: rule bottom 652, row at 652).
"""

from __future__ import annotations

from collections.abc import Iterator
from itertools import pairwise

import pytest

from app.curated.contracts.page_plan import Page, Primitive
from app.curated.flow import compose
from app.curated.flow.block_parts import Part
from app.curated.flow.book import cuts_for
from app.curated.flow.furniture import cover_air
from app.curated.styles import load_style

STYLE = load_style()
CUTS = cuts_for(STYLE)
A4 = next(one for one in STYLE.frames if one.frame_id == "a4")
PHONE = next(one for one in STYLE.frames if one.frame_id == "phone")


def _part(y_px: int, height_px: int = 17) -> Part:
    """One measured text part on a cover, at `y_px`."""
    return Part(
        type="text",
        role="label",
        tone="ink",
        cut="text",
        size_px=14,
        line_px=17,
        w_px=323,
        height_px=height_px,
        y_px=y_px,
    )


def test_cover_air_spreads_a_row_as_one_band() -> None:
    """A row's two children are one band: the spare moves them together, never apart.

    Red on the r11 tree: `spread` added `extra * index` for every part, so the right child of
    the second row dropped `extra` below its left (7 px on the live a4 cover).
    """
    parts = [_part(0), _part(0), _part(100), _part(100), _part(200)]
    cover_air.spread(parts, 300)

    bands = sorted({part.y_px for part in parts})
    assert len(bands) == 3, f"spread made {len(bands)} bands of three: {bands}"
    assert parts[0].y_px == parts[1].y_px, "the first row's children parted"
    assert parts[2].y_px == parts[3].y_px, "the second row's children parted"
    assert bands == sorted(bands), "the stack kept its order"


def test_cover_air_spends_all_the_spare() -> None:
    """The spare is shared between the bands' gaps, so the last band lands on the foot.

    Red on the 28 Nov cover: `spread` divided the spare by the parts, not by the gaps (a cast
    row has three children), so it moved the last band 14 px up and left ~200 px of dead air
    under the list (`cover-11-28.png`, the judge's foot finding).
    """
    parts = [_part(0), _part(100), _part(200)]
    cover_air.spread(parts, 400)

    bands = sorted({part.y_px for part in parts})
    foot = max(part.y_px + part.height_px for part in parts)
    assert foot == 400, f"the stack stops {400 - foot} px above its foot"
    gaps = [b - a for a, b in pairwise(bands)]
    assert max(gaps) - min(gaps) <= 1, f"the air is uneven: {gaps}"


def test_a_night_cover_leaves_no_hole_at_its_foot() -> None:
    """The judge's foot finding, on the night the judge read beside the paper.

    `cover-11-28.png` (review/progress-2026-12-01-eve §2): the type cover's list stopped at
    869 while the contents page beside it reached 966, so ~200 px of air sat under the last
    row. `spread` divided the spare by the parts instead of the gaps, so it moved the last
    band 14 px and left the rest as a hole. The paper's own furniture page is the measure: a
    cover's last band stands no higher than the contents' by more than `FOOT_HOLE_PX`.
    """
    from app.curated.flow import compose
    from app.curated.flow.book import cuts_for
    from app.curated.probes.review import CORPUS, real_day_plans

    if not CORPUS.is_dir():
        pytest.skip("the private corpus is absent")

    def deepest(page: Page) -> int:
        """The lowest band a page prints: a rule and the folio are furniture, not ink."""
        return max(
            one.y_px + one.h_px
            for one in page.primitives
            if one.type != "rule" and one.role != "folio"
        )

    style = load_style()
    cuts = cuts_for(style)
    name, plan, pool = next(one for one in real_day_plans() if one[0] == "live-2026-11-28")
    facts = {item.item_id: item for item in pool}
    for frame in style.frames:
        composed = compose(style=style, plan=plan, facts=facts, cuts=cuts, frame_id=frame.frame_id)
        cover, furniture = composed.pages[0], composed.pages[1]
        assert cover.role == "cover", (name, frame.frame_id, cover.role)
        assert furniture.role == "contents", (name, frame.frame_id, furniture.role)
        hole = deepest(furniture) - deepest(cover)
        assert hole <= cover_air.FOOT_HOLE_PX, (
            f"{name}/{frame.frame_id}: the cover stops {hole} px above the contents' foot"
        )


def _spread_calls(monkeypatch: pytest.MonkeyPatch, run) -> list[list[tuple[int, int]]]:
    """Every `spread` call as (y before, y after) per part, in the order the part stood."""
    calls: list[list[tuple[int, int]]] = []
    original = cover_air.spread

    def spied(parts: list[Part], available_px: int) -> None:
        before = [part.y_px for part in parts]
        original(parts, available_px)
        calls.append(list(zip(before, [part.y_px for part in parts], strict=True)))

    monkeypatch.setattr(cover_air, "spread", spied)
    run()
    return calls


def test_a_composed_cover_never_parts_a_row(monkeypatch: pytest.MonkeyPatch) -> None:
    """The mechanism on real covers: parts that shared a y before the spread share one after.

    The fixture bundle composes every mockup edition in both frames, so this walks the covers
    the style actually makes rather than a hand-built page.
    """
    from app.curated.probes.review import build_fixture_bundles

    calls = _spread_calls(monkeypatch, build_fixture_bundles)
    assert calls, "no cover spread its air: the fixture states no cover"
    rows = 0
    parted: list[tuple[int, list[int]]] = []
    for call in calls:
        bands: dict[int, list[int]] = {}
        for before, after in call:
            bands.setdefault(before, []).append(after)
        rows += sum(1 for ys in bands.values() if len(ys) > 1)
        parted += [(before, ys) for before, ys in bands.items() if len(set(ys)) > 1]
    assert rows, "no cover spread a row of two parts: the test exercises nothing"
    assert not parted, f"{len(parted)} cover rows parted: {parted[:6]}"


# --- the printed rules ----------------------------------------------------------------


def _is_rule(part: Primitive) -> bool:
    return part.type == "rule" and part.h_px <= 2


def _overlap(one: Primitive, two: Primitive) -> int:
    return max(
        0,
        min(one.x_px + one.w_px, two.x_px + two.w_px) - max(one.x_px, two.x_px),
    )


def _doubled_rules(page: Page) -> list[tuple[Primitive, Primitive]]:
    """Two rules a reader sees as one double bar: within 40 px, nothing printed between them.

    The foot rule and the cell's own trailing rule name the same item, so the pair is the
    band's close, not the section rule a block's own rule already stands under (`pour._begin`,
    a separate seam).
    """
    rules = [part for part in page.primitives if _is_rule(part)]
    others = [part for part in page.primitives if not _is_rule(part)]
    out: list[tuple[Primitive, Primitive]] = []
    for index, one in enumerate(rules):
        for two in rules[index + 1 :]:
            gap = two.y_px - (one.y_px + one.h_px)
            if gap < 0 or gap > 39 or _overlap(one, two) <= 0:
                continue
            low = one.y_px + one.h_px
            if any(low <= part.y_px < two.y_px and _overlap(one, part) > 0 for part in others):
                continue
            if one.item_id is None or one.item_id != two.item_id:
                continue
            out.append((one, two))
    return out


def _flush_contacts(page: Page) -> list[tuple[Primitive, Primitive]]:
    """A text whose top is flush on a rule's bottom, both naming an item the page prints.

    A furniture rule (a section rule, the folio's) names no item, so the pair is the fill's
    own row standing with no lead (`spine._fill`), not a head's rule meeting its words.
    """
    rules = [part for part in page.primitives if _is_rule(part)]
    out: list[tuple[Primitive, Primitive]] = []
    for text in page.primitives:
        if text.type != "text" or text.item_id is None:
            continue
        for rule in rules:
            if rule.item_id is None or _overlap(text, rule) <= 0:
                continue
            if text.y_px == rule.y_px + rule.h_px:
                out.append((rule, text))
    return out


def _desk_pages() -> Iterator[tuple[str, str, Page]]:
    """Every page of every captured desk day, in both frames, composed now."""
    from app.curated.critic.rhythm import score
    from app.curated.probes.review import CORPUS, real_day_plans

    if not CORPUS.is_dir():
        pytest.skip("the private corpus is absent")
    for name, plan, pool in real_day_plans():
        if not name.endswith("-desks"):
            continue
        facts_by_id = {item.item_id: item for item in pool}
        for frame in (A4, PHONE):
            book = compose(
                style=STYLE,
                plan=plan,
                facts=facts_by_id,
                cuts=CUTS,
                frame_id=frame.frame_id,
                judge=score,
            )
            for page in book.pages:
                yield name, frame.frame_id, page


@pytest.fixture(scope="module")
def desk_pages() -> list[tuple[str, str, Page]]:
    """The eight desk days in both frames, composed once for both laws below."""
    return list(_desk_pages())


@pytest.mark.slow
def test_no_band_closes_on_two_rules(desk_pages: list[tuple[str, str, Page]]) -> None:
    """Zero double rules where a cell's own rule and the spine's foot rule close one band."""
    doubled = [
        (name, frame_id, page.n, one.y_px, two.y_px)
        for name, frame_id, page in desk_pages
        for one, two in _doubled_rules(page)
    ]
    assert not doubled, f"{len(doubled)} bands close on two rules: {doubled[:6]}"


@pytest.mark.slow
def test_no_row_stands_flush_on_the_rule_above_it(
    desk_pages: list[tuple[str, str, Page]],
) -> None:
    """Zero 0 px rule-to-text contacts on a body page, both parts naming an item.

    A cover's listing rows are a separate seam (`furniture/cover`): its rule is the row's
    close and the next row starts at its bottom, which the cover's own lane owns.
    """
    flush = [
        (name, frame_id, page.n, rule.y_px, text.y_px)
        for name, frame_id, page in desk_pages
        if page.role == "body"
        for rule, text in _flush_contacts(page)
    ]
    assert not flush, f"{len(flush)} rows stand on the rule above them: {flush[:6]}"
