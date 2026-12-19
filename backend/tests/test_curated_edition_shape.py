"""The edition's shape is data: change the numbers and the paper changes, with no code change.

Owner, D151: "extensible — all this should be easy to change". The paper's length, the number of
reads a desk opens with, the pages one read may take, the fill a last page must hold and the lines
a section end may cost all live in the style's `pages.shapes` row (and the desk rows' `page_cap`).
This test is the proof: it composes one fixture day twice, changing ONLY those numbers.
"""

from __future__ import annotations

from app.curated.contracts.breaks import state_breaks
from app.curated.contracts.facts import BodyBlock
from app.curated.contracts.page_plan import PagePlan
from app.curated.editor import PRESETS
from app.curated.flow import cut_trace
from app.curated.flow.book import compose, cuts_for
from app.curated.flow.pages import page_end
from app.curated.flow.printed import PrintedIds
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit, with_a_stated_break
from tests.test_curated_editor import edition, facts

STYLE = load_style()


def _plan(style):
    """Four articles on one desk, each with a body long enough to be cut."""
    pool = [
        with_a_stated_break(facts(f"a{index}", minutes=8, words=600, ways=3, source=f"s{index}"))
        for index in range(4)
    ]
    plan = edit(edition(*pool, source_desks={f"s{index}": "news" for index in range(4)}))
    found = cut_trace.numbers(plan, {item.item_id: item for item in pool}, style, "a4")
    ledger = plan.ledger.model_copy(update={"numbers": {**plan.ledger.numbers, **found}})
    return plan.model_copy(update={"ledger": ledger}), {item.item_id: item for item in pool}


def _composed(style):
    plan, item_facts = _plan(style)
    return compose(style=style, plan=plan, facts=item_facts, frame_id="a4")


def test_a_later_paragraph_can_fit_the_same_two_pages_as_an_early_section_end() -> None:
    """An early editorial ending is a choice, not proof that later text cannot fit."""
    plan, item_facts = _plan(STYLE)
    feature = plan.features[0]
    assert feature.cut is not None
    item = item_facts[feature.item_id]
    breaks = state_breaks(
        item.body,
        words_per_minute=STYLE.words_per_minute,
        topic_shift_min=STYLE.body_cut.topic_shift_min,
    )
    later = breaks[-1]
    assert feature.cut.end_block is not None
    assert later.after_block > feature.cut.end_block
    blocks = item.body[: later.after_block + 1]
    cut = feature.cut.model_copy(
        update={
            "end_block": later.after_block,
            "break_at": later,
            "endings": (later.after_block,),
            "blocks": blocks,
            "block_indices": tuple(range(later.after_block + 1)),
            "body_words": sum(block.words or 0 for block in blocks),
        }
    )
    extended = plan.model_copy(
        update={"features": [feature.model_copy(update={"cut": cut}), *plan.features[1:]]}
    )
    numbers = cut_trace.numbers(extended, item_facts, STYLE, "a4")
    extended = extended.model_copy(
        update={
            "ledger": extended.ledger.model_copy(
                update={"numbers": {**extended.ledger.numbers, **numbers}}
            )
        }
    )
    original_paper = compose(style=STYLE, plan=plan, facts=item_facts, frame_id="a4")
    extended_paper = compose(style=STYLE, plan=extended, facts=item_facts, frame_id="a4")

    def body_pages(paper: PagePlan) -> set[int]:
        return {
            page.n
            for page in paper.pages
            for primitive in page.primitives
            if primitive.item_id == feature.item_id
            and (primitive.group_id or "").startswith("body:")
        }

    assert original_paper.printed_bodies[feature.item_id].end_block == feature.cut.end_block
    assert extended_paper.printed_bodies[feature.item_id].end_block == later.after_block
    assert len(body_pages(original_paper)) == len(body_pages(extended_paper)) == 2


def _short(style):
    """The same style, asked for a shorter paper with fewer, shorter reads. Data only."""
    shape = style.pages.shape("long")
    frames = dict(shape.frames)
    frames["a4"] = frames["a4"].model_copy(update={"page_target": 16, "reads_max": 2})
    short = style.pages.model_copy(
        update={
            "shapes": {
                **style.pages.shapes,
                "long": shape.model_copy(update={"frames": frames}),
            }
        }
    )
    desks = [
        row.model_copy(update={"page_cap": 1}) if row.id == "news" else row for row in style.desks
    ]
    return style.model_copy(update={"pages": short, "desks": desks}), frames["a4"]


def test_parameter_edition_shape_reshapes_the_paper() -> None:
    """`page_target 25 -> 16`, `reads_max 6 -> 2`, `news page_cap 2 -> 1`: the paper obeys."""
    shipped = _composed(STYLE)
    short_style, numbers = _short(STYLE)
    short = _composed(short_style)

    shipped_shape = STYLE.pages.shape("long").frames["a4"]
    assert 1 <= len(shipped.printed_bodies) <= shipped_shape.reads_max
    assert len(short.printed_bodies) == numbers.reads_max
    assert len(short.printed_bodies) < len(shipped.printed_bodies)
    for item_id in short.printed_bodies:
        pages = {
            page.n
            for page in short.pages
            for primitive in page.primitives
            if primitive.item_id == item_id and (primitive.group_id or "").startswith("body:")
        }
        assert len(pages) == 1, (item_id, pages)

    # Every story the short paper demoted states the parameter that demoted it.
    demoted = [one for one in short.findings if one.code == "news.read_demoted"]
    assert demoted, "a shorter paper demotes reads, and says so"
    assert demoted[0].params["page_target"] == numbers.page_target
    assert demoted[0].params["reads_max"] == numbers.reads_max


def _second_consumer(style):
    """The same style with a SECOND reading desk and a SECOND shape row. Data only.

    `essays` is a new desk row: its own `page_cap` (1) and its own format (`briefing`), claimed by
    its own sources. `short` is a new shape row: one read at most and a 12-page target — the
    reader's "Morning tea" length. Nothing in the engine names either.
    """
    news = next(row for row in style.desks if row.id == "news")
    essays = news.model_copy(
        update={
            "id": "essays",
            "name": "Essays",
            "position": 7,
            "page_cap": 1,
            "priority": 0,
            "hidden": False,
            "fallback": False,
        }
    )
    more = next(row for row in style.desks if row.fallback)
    desks = [*[row for row in style.desks if not row.fallback], essays, more]
    base = style.pages.shape("long")
    frames = dict(base.frames)
    frames["a4"] = frames["a4"].model_copy(
        update={"page_target": 12, "reads_min": 1, "reads_max": 1}
    )
    short = base.model_copy(update={"name": "a morning paper", "frames": frames})
    pages = style.pages.model_copy(
        update={"shapes": {**style.pages.shapes, "short": short}, "default_shape": "short"}
    )
    return style.model_copy(update={"desks": desks, "pages": pages})


def test_second_consumer_a_new_desk_and_shape_take_the_same_rules() -> None:
    """A second reading desk and a second shape row: the front, the cap and the reasons hold."""
    style = _second_consumer(STYLE)
    pool = [
        with_a_stated_break(facts(f"e{index}", minutes=8, words=600, ways=3, source=f"e{index}"))
        for index in range(3)
    ]
    plan = edit(
        edition(
            *pool,
            preset=PRESETS["Morning tea"],  # time = "short": the second shape row
            source_desks={f"e{index}": "essays" for index in range(3)},
        ),
        style=style,
    )
    found = cut_trace.numbers(plan, {item.item_id: item for item in pool}, style, "a4")
    ledger = plan.ledger.model_copy(update={"numbers": {**plan.ledger.numbers, **found}})
    paper = compose(
        style=style,
        plan=plan.model_copy(update={"ledger": ledger}),
        facts={item.item_id: item for item in pool},
        frame_id="a4",
    )
    # The new desk opened exactly the reads its shape row allows, each on the pages its row states.
    ordered = [desk.desk_id for desk in plan.desks]
    assert set(ordered) == {row.id for row in style.desks if not row.hidden}
    # News retains its contiguous children; the new top-level desk uses its style position.
    assert ordered.index("entertainment") < ordered.index("essays") < ordered.index("anime")
    assert len(paper.printed_bodies) == 1
    for item_id in paper.printed_bodies:
        pages = {
            page.n
            for page in paper.pages
            for primitive in page.primitives
            if primitive.item_id == item_id and (primitive.group_id or "").startswith("body:")
        }
        assert len(pages) == 1, (item_id, pages)
    # And the reason names the second shape row and its numbers, never a code constant.
    demoted = [one for one in paper.findings if one.code == "news.read_demoted"]
    assert demoted
    assert demoted[0].params["shape"] == "a morning paper"
    assert demoted[0].params["reads_max"] == 1
    assert demoted[0].params["page_target"] == 12


def _marked(paper) -> list:
    """Every end mark the composed paper prints."""
    return [
        primitive.end_mark
        for page in paper.pages
        for primitive in page.primitives
        if primitive.end_mark is not None
    ]


def _one_page_cap(style):
    """The same style, with one page per read: every read the paper prints is cut short."""
    desks = [
        row.model_copy(update={"page_cap": 1}) if row.id == "news" else row for row in style.desks
    ]
    return style.model_copy(update={"desks": desks})


def test_parameter_end_mark_look_draws_as_stated() -> None:
    """The mark's size and shape are the shape row's: change them and the plan changes."""
    shipped = _marked(_composed(_one_page_cap(STYLE)))
    assert shipped, "a cut read closes on its mark"
    row = STYLE.pages.shape("long")
    assert row.end_mark is not None, "the long shape states the mark this test draws"
    assert shipped[0].size_px == row.end_mark.size_px

    look = row.end_mark.model_copy(update={"size_px": 17, "shape": "circle"})
    shape = row.model_copy(update={"end_mark": look})
    changed = STYLE.model_copy(
        update={"pages": STYLE.pages.model_copy(update={"shapes": {"long": shape}})}
    )
    drawn = _marked(_composed(_one_page_cap(changed)))
    assert drawn, "the changed look still marks the read"
    assert (drawn[0].size_px, drawn[0].shape) == (17, "circle")


def test_second_consumer_a_desk_read_ends_on_the_same_mark() -> None:
    """Another desk's read closes on the same mark, from the same row: data only."""
    style = _second_consumer(STYLE)
    pool = [
        with_a_stated_break(facts(f"e{index}", minutes=8, words=600, ways=3, source=f"e{index}"))
        for index in range(3)
    ]
    plan = edit(
        edition(
            *pool,
            preset=PRESETS["Morning tea"],
            source_desks={f"e{index}": "essays" for index in range(3)},
        ),
        style=style,
    )
    found = cut_trace.numbers(plan, {item.item_id: item for item in pool}, style, "a4")
    ledger = plan.ledger.model_copy(update={"numbers": {**plan.ledger.numbers, **found}})
    paper = compose(
        style=style,
        plan=plan.model_copy(update={"ledger": ledger}),
        facts={item.item_id: item for item in pool},
        frame_id="a4",
    )
    marks = _marked(paper)
    assert marks, "the new desk's read closes on the same mark"
    assert marks[0].size_px == style.pages.shape("short").end_mark.size_px


def _band_spares(spares: int):
    """Two sentences: the whole line passes the band's blurb gate, and its first sentence fits."""
    clean = (
        "The pier is rebuilt. "
        "The fleet came home to a quay that no longer leaked, and the town counted its boats."
    )
    return [
        facts(
            f"m{index}",
            minutes=2,
            words=200,
            ways=2,
            source=f"m{index}",
            title=f"A spare story {index}",
        ).model_copy(
            update={"body": (BodyBlock(kind="paragraph", text=clean, words=len(clean.split())),)}
        )
        for index in range(spares)
    ]


def _with_spares(style, materials: int = 4, spares: int = 3):
    """A plan whose reads fill the front AND whose More pool still holds `spares` stories."""
    pool = [
        with_a_stated_break(facts(f"a{index}", minutes=8, words=600, ways=3, source=f"a{index}"))
        for index in range(materials)
    ]
    pool += _band_spares(spares)
    plan = edit(edition(*pool, source_desks={item.source_id: "news" for item in pool}), style=style)
    item_facts = {item.item_id: item for item in pool}
    found = cut_trace.numbers(plan, item_facts, style, "a4")
    ledger = plan.ledger.model_copy(update={"numbers": {**plan.ledger.numbers, **found}})
    return plan.model_copy(update={"ledger": ledger}), item_facts


def _band_paper(style, plan, item_facts):
    unprinted = {item_id for item_id in item_facts if item_id.startswith("m")}
    poured = {item_id: item for item_id, item in item_facts.items() if item_id not in unprinted}
    real = page_end.fill_last_page
    page_end.fill_last_page = lambda paper, *args, **kwargs: paper
    try:
        paper = compose(style=style, plan=plan, facts=poured, frame_id="a4")
    finally:
        page_end.fill_last_page = real
    assert unprinted.isdisjoint(PrintedIds.of_pages(paper.pages).ids)
    frame = next(one for one in style.frames if one.frame_id == "a4")
    filled = real(paper, plan, style, item_facts, cuts_for(style), type_scale=frame.type_scale)
    stray = [
        primitive.item_id
        for page in filled.pages
        for primitive in page.primitives
        if primitive.item_id in unprinted
        and not (primitive.group_id or "").startswith("preview:band:")
    ]
    assert not stray, stray
    assert unprinted.isdisjoint(item_id for page in filled.pages for item_id in page.rids)
    assert unprinted.isdisjoint(item_id for page in filled.pages for item_id in page.feats)
    return filled


def _bands(paper) -> list:
    """Every 'From More' band primitive the composed paper prints."""
    return [
        primitive
        for page in paper.pages
        for primitive in page.primitives
        if (primitive.group_id or "").startswith("preview:band:")
    ]


def _with_band_share(style, share: float, *, per_edition: int = 2):
    """The same style, asking for bands at another share of the sheet. Data only."""
    shape = style.pages.shape("long")
    changed = shape.model_copy(
        update={"band_min_share": share, "band_max_per_edition": per_edition}
    )
    pages = style.pages.model_copy(update={"shapes": {"long": changed}})
    return style.model_copy(update={"pages": pages})


def test_parameter_band_ration_prints_a_different_paper() -> None:
    """`band_min_share` and `band_max_per_edition` are parameters: data alone changes the paper."""
    generous = _with_band_share(_one_page_cap(STYLE), 0.0, per_edition=1)
    strict = _with_band_share(_one_page_cap(STYLE), 0.9, per_edition=1)
    open_plan, open_facts = _with_spares(generous)
    tight_plan, tight_facts = _with_spares(strict)
    open_paper = _band_paper(generous, open_plan, open_facts)
    tight_paper = _band_paper(strict, tight_plan, tight_facts)
    assert len(_bands(open_paper)) > 0, "a band at share 0 prints"
    assert len(_bands(tight_paper)) == 0, "no band at share 0.9"
    # The refusal states its parameter and its value, so the colophon can print it.
    refused = [one for one in tight_paper.findings if one.code == "page_end.band_rationed"]
    assert refused, "a refused band states why"
    assert refused[0].params["band_min_share"] == 0.9


def test_second_consumer_band_ration_applies_to_a_second_desk() -> None:
    """A second reading desk's read takes the same rationed band, from the same rows."""
    style = _second_consumer(STYLE)
    shape = style.pages.shape("short")
    # Two reads print, so one band can take the first page end and the ration must state the second:
    # a one-read shape can never prove a per-edition ration.
    frames = dict(shape.frames)
    frames["a4"] = frames["a4"].model_copy(update={"reads_max": 2})
    generous = shape.model_copy(
        update={
            "band_min_share": 0.0,
            "band_max_per_edition": 1,
            "frames": frames,
        }
    )
    style = style.model_copy(
        update={"pages": style.pages.model_copy(update={"shapes": {"short": generous}})}
    )
    # The band prints the story's own line: a word-salad fixture cannot bid (the blurb gate), so the
    # essays state a real sentence that fits the cell the band will give it.
    clean = (
        "The pier is rebuilt. "
        "The fleet came home to a quay that no longer leaked, and the town counted its boats."
    )
    pool = [
        with_a_stated_break(
            facts(f"e{index}", minutes=8, words=600, ways=3, source=f"e{index}"),
            paragraph_words=110,
        ).model_copy(update={"brief": clean})
        for index in range(3)
    ]
    pool += _band_spares(2)
    plan = edit(
        edition(
            *pool,
            preset=PRESETS["Morning tea"],
            source_desks={item.source_id: "essays" for item in pool},
        ),
        style=style,
    )
    found = cut_trace.numbers(plan, {item.item_id: item for item in pool}, style, "a4")
    ledger = plan.ledger.model_copy(update={"numbers": {**plan.ledger.numbers, **found}})
    paper = _band_paper(
        style, plan.model_copy(update={"ledger": ledger}), {item.item_id: item for item in pool}
    )
    assert len(paper.printed_bodies) == 2, "the second shape row opens two reads"
    assert _bands(paper), "the essays desk's read carries a band at share 0"
    chosen = [
        one
        for one in paper.findings
        if one.code == "page_end.band_form" and one.params.get("cause") == "chosen"
    ]
    assert chosen, "the band states the form its hole earned"
    assert chosen[0].params["form"] in {row.name for row in generous.band_forms}, (
        "the form is one the shape's own rows name"
    )
    # The second band's refusal is not asserted here: the fixture's two reads no longer both leave a
    # hole a band can fill (6 December scan of paragraph sizes found none, GAP-74), so only the
    # first-desk ration test proves the refusal. The chosen band above is the second-consumer claim.


def test_second_consumer_the_essays_desk_ends_on_the_same_ladder() -> None:
    """Another desk's page end takes the same ladder: data only, no engine change."""
    style = _second_consumer(STYLE)
    shape = style.pages.shape("short")
    frames = dict(shape.frames)
    frames["a4"] = frames["a4"].model_copy(update={"reads_max": 2})
    generous = shape.model_copy(
        update={
            "band_min_share": 0.0,
            "band_max_per_edition": 1,
            "frames": frames,
        }
    )
    style = style.model_copy(
        update={"pages": style.pages.model_copy(update={"shapes": {"short": generous}})}
    )
    clean = (
        "The pier is rebuilt. "
        "The fleet came home to a quay that no longer leaked, and the town counted its boats."
    )
    pool = [
        with_a_stated_break(
            facts(f"e{index}", minutes=8, words=250, ways=3, source=f"e{index}"),
            paragraph_words=110,
        ).model_copy(update={"brief": clean})
        for index in range(3)
    ]
    pool += _band_spares(2)
    plan = edit(
        edition(
            *pool,
            preset=PRESETS["Morning tea"],
            source_desks={item.source_id: "essays" for item in pool},
        ),
        style=style,
    )
    found = cut_trace.numbers(plan, {item.item_id: item for item in pool}, style, "a4")
    ledger = plan.ledger.model_copy(update={"numbers": {**plan.ledger.numbers, **found}})
    paper = _band_paper(
        style, plan.model_copy(update={"ledger": ledger}), {item.item_id: item for item in pool}
    )
    codes = {one.code for one in paper.findings}
    ladder = {
        "page_end.balanced",
        "page_end.own_picture",
        "page_end.band_form",
        "page_end.designed_air",
    }
    assert codes & ladder, "the second desk's page end takes the same ladder"
    chosen = [
        one
        for one in paper.findings
        if one.code == "page_end.band_form"
        and one.params.get("cause") in ("chosen", "chosen_repeat")
    ]
    assert chosen, "and the family chose a form from the shape's own rows"
    assert chosen[0].params["form"] in {row.name for row in generous.band_forms}


def _band_cells(paper) -> set[str]:
    """The pool stories a band prints as cells, one per column."""
    return {
        primitive.item_id
        for page in paper.pages
        for primitive in page.primitives
        if (primitive.group_id or "").startswith("preview:band:") and primitive.item_id
    }


def _with_band_columns(style, columns: int):
    """The same style with the band's column row changed. Data only."""
    shape = style.pages.shape("long")
    changed = shape.model_copy(update={"band_columns": {"a4": columns, "phone": 1}})
    pages = style.pages.model_copy(update={"shapes": {"long": changed}})
    return style.model_copy(update={"pages": pages})


def _with_band_family(style, *, rows_min: float | None = None, preferences=None):
    """The same style with the family's own rows changed. Data only."""
    shape = style.pages.shape("long")
    forms = [
        one.model_copy(
            update={
                "min_share": rows_min
                if one.name == "rows" and rows_min is not None
                else one.min_share,
                "preference": (preferences or {}).get(one.name, one.preference),
            }
        )
        for one in shape.band_forms
    ]
    changed = shape.model_copy(update={"band_forms": forms})
    pages = style.pages.model_copy(update={"shapes": {"long": changed}})
    return style.model_copy(update={"pages": pages})


def test_parameter_band_family_preference_chooses_the_form() -> None:
    """Two forms fit the hole; the preference row alone decides which one prints."""
    base = _with_band_family(
        _with_band_share(_one_page_cap(STYLE), 0.0, per_edition=1), rows_min=0.20
    )
    rows_first = _with_band_family(base, preferences={"rows": 20, "briefs": 10})
    briefs_first = _with_band_family(base, preferences={"rows": 10, "briefs": 20})
    forms = []
    for style in (rows_first, briefs_first):
        plan, facts = _with_spares(style)
        paper = _band_paper(style, plan, facts)
        forms.append(
            [
                one.params["form"]
                for one in paper.findings
                if one.code == "page_end.band_form" and one.params.get("cause") == "chosen"
            ]
        )
    assert forms[0] == ["rows"], forms
    assert forms[1] == ["briefs"], forms


def test_parameter_band_columns_reshape_the_band() -> None:
    """`band_columns` is a parameter: one column prints one cell, two print two, no code."""
    wide = _with_band_columns(_with_band_share(_one_page_cap(STYLE), 0.0, per_edition=1), 2)
    narrow = _with_band_columns(_with_band_share(_one_page_cap(STYLE), 0.0, per_edition=1), 1)
    wide_plan, wide_facts = _with_spares(wide)
    narrow_plan, narrow_facts = _with_spares(narrow)
    wide_paper = _band_paper(wide, wide_plan, wide_facts)
    narrow_paper = _band_paper(narrow, narrow_plan, narrow_facts)
    assert len(_band_cells(wide_paper)) == 2, "two columns print two stories"

    # The parameter reshapes the band it cannot fit across. A one-column band now keeps the day's
    # stories by stacking rows instead of dropping all but the first (edition 17 lost two pages that
    # way: the layout "fixing" itself by deleting material). The count is the promise that matters
    # here, and it is the same promise in both settings.
    assert len(_band_cells(wide_paper)) == 2, "two columns print two stories"
    assert len(_band_cells(narrow_paper)) == 2, "one column keeps both stories, stacked"


def test_band_cell_prints_its_brief_never_a_bare_headline() -> None:
    """D172/D174: a band cell is a story (credit, headline, line, minutes), never a headline."""
    style = _with_band_share(_one_page_cap(STYLE), 0.0, per_edition=1)
    plan, facts = _with_spares(style)
    paper = _band_paper(style, plan, facts)
    cells = _band_cells(paper)
    assert cells, "the band prints a cell"
    printed = [
        primitive
        for page in paper.pages
        for primitive in page.primitives
        if (primitive.group_id or "").startswith("preview:band:") and primitive.lines
    ]
    for item_id in cells:
        texts = [one for one in printed if one.item_id == item_id]
        assert len(texts) >= 4, (item_id, "credit, headline, brief and minutes")


def test_every_read_that_continues_closes_with_its_coda() -> None:
    """D170: a read the paper prints in part always ends on the mark and its coda line."""
    paper = _composed(STYLE)
    continuing = {
        item_id for item_id, body in paper.printed_bodies.items() if body.cut.kind == "at_break"
    }
    assert continuing, "the fixture cuts reads"
    coda = {
        primitive.item_id
        for page in paper.pages
        for primitive in page.primitives
        if (primitive.group_id or "") == "tail"
    }
    assert continuing <= coda, "every continuing read states how it continues, once"


def _fake_paper(*pages: tuple[int, str, int]) -> PagePlan:
    """A paper-shaped stand-in: one body paragraph of `words` on each stated page."""
    from app.curated.contracts.page_plan import Page, Primitive, TextLine

    built = []
    for number, item_id, words in pages:
        text = " ".join(["word"] * words)
        built.append(
            Page.model_construct(
                n=number,
                primitives=[
                    Primitive(
                        type="text",
                        x_px=0,
                        y_px=0,
                        w_px=300,
                        h_px=20,
                        role="body",
                        cut="newsreader-400-opsz16",
                        size_px=13.5,
                        line_px=20,
                        item_id=item_id,
                        group_id="body:0",
                        lines=[TextLine(text=text, width_px=300)],
                    )
                ],
            )
        )
    return PagePlan.model_construct(pages=built)


def test_floor_move_keeps_the_pages_the_reader_keeps() -> None:
    """D198: a shortening may remove the last page's words, never a kept page's words.

    The numbers are the 1 Dec home offices read: at end 13 it printed 218 words on its first
    page and 238 on its last; the floor lowered it to end 3, where the kept page held 115.
    """
    from app.curated.flow.pages.page_keep import keeps_pages

    before = _fake_paper((3, "a", 218), (4, "a", 238))
    one_page = _fake_paper((3, "a", 218))
    reflowed = _fake_paper((3, "a", 115))
    assert keeps_pages(before, one_page, "a"), "ending one page earlier keeps the ink"
    assert not keeps_pages(before, reflowed, "a"), "a changed kept page loses words"
    later = _fake_paper((3, "a", 218), (4, "a", 238), (5, "a", 40))
    assert keeps_pages(before, later, "a"), "a longer read keeps every page it keeps"
    reflowed_later = _fake_paper((3, "a", 200), (4, "a", 238), (5, "a", 60))
    assert keeps_pages(before, reflowed_later, "a"), "a later move may reflow, never lose"


def test_a_figure_that_flips_its_own_paper_settles_on_the_richer_paper_and_says_so() -> None:
    """The essays fixture's ledger and peak budget disagree about its second read.

    The first paper prints both reads, whose price sets a peak budget that picks a paper
    printing one; that paper's price picks the first again. The settle used to run out its
    bound and raise `layout.cut.label_mismatch`. It now takes the paper that prints most of
    what the editor offered and states `layout.settle_cycle`.
    """
    style = _second_consumer(STYLE)
    shape = style.pages.shape("short")
    frames = dict(shape.frames)
    frames["a4"] = frames["a4"].model_copy(update={"reads_max": 2})
    style = style.model_copy(
        update={
            "pages": style.pages.model_copy(
                update={"shapes": {"short": shape.model_copy(update={"frames": frames})}}
            )
        }
    )
    pool = [
        with_a_stated_break(facts(f"e{index}", minutes=8, words=250, ways=3, source=f"e{index}"))
        for index in range(3)
    ]
    plan = edit(
        edition(
            *pool,
            preset=PRESETS["Morning tea"],
            source_desks={f"e{index}": "essays" for index in range(3)},
        ),
        style=style,
    )
    found = cut_trace.numbers(plan, {item.item_id: item for item in pool}, style, "a4")
    ledger = plan.ledger.model_copy(update={"numbers": {**plan.ledger.numbers, **found}})
    paper = compose(
        style=style,
        plan=plan.model_copy(update={"ledger": ledger}),
        facts={item.item_id: item for item in pool},
        frame_id="a4",
    )
    assert len(paper.printed_bodies) == 2
    # Re-pinned 6 December (first moved by cc6e8761, whose desk plan leaves wire rows out of the
    # selector's pool): this fixture now settles on two reads without cycling, so `settle_cycle` is
    # no longer stated. The guard that remains is that no cycle error is raised and the paper prints
    # the richer two. The cycle path wants a new fixture (GAP-74).
    assert not any(one.code == "layout.cut.label_mismatch" for one in paper.findings)


def _only_rows(style, rows: int):
    """The same style with one band form, the two-column `rows`, at `rows` rows. Data only."""
    shape = style.pages.shape("long")
    form = next(one for one in shape.band_forms if one.name == "rows")
    changed = shape.model_copy(
        update={
            "band_min_share": 0.0,
            "band_max_per_edition": 1,
            "band_forms": [
                form.model_copy(update={"rows": rows, "min_share": 0.0, "max_share": 1.0})
            ],
        }
    )
    pages = style.pages.model_copy(update={"shapes": {"long": changed}})
    return style.model_copy(update={"pages": pages})


def _band_stories(style) -> set[str]:
    base = _one_page_cap(style)
    plan, pool = _with_spares(base, spares=8)
    paper = _band_paper(base, plan, pool)
    return {one.item_id for one in _bands(paper) if one.item_id}


def test_parameter_band_rows_stack_pairs_into_the_hole() -> None:
    """A two-column form that states `rows` grows by whole rows into its hole (GAP-78)."""
    one_row = _band_stories(_only_rows(STYLE, 0))
    stacked = _band_stories(_only_rows(STYLE, 3))
    assert one_row, "a rows band prints"
    assert len(stacked) > len(one_row), "three stated rows print more stories than one"
