"""A band chooses its cells from the stories that fit them, not from the editor's top three.

The 2 December night, a4 p7: a cut read left 41 % of its last page empty, the 'rows' band was the
one form whose window held the hole, and it was refused `no_line_fits` while 54 stories were
eligible. `more_pool` cut the ranked pool to `band_max` (the stories a band may *name*) before
the band asked which of them fit its cell, so three long-sentenced stories ranked first starved
the band. The layout asks and the material offers (ADR-0121): the band is offered `band_pool`
ranked stories, measures which fit, and names `band_max` of those. Each test states one rule:

- stories ranked first that cannot fit the cell no longer starve the band (the falsifier);
- `band_pool` is a style row, so with a pool as shallow as `band_max` the old paper returns
  (the parameter test);
- a second reading desk's page end takes the same deeper pool on data alone.
"""

from __future__ import annotations

from app.curated.flow import pages
from app.curated.flow.book import compose
from tests.test_curated_edition_shape import (
    STYLE,
    _bands,
    _one_page_cap,
    _with_band_share,
    _with_spares,
)

#: One 1,200-character sentence: it passes the blurb gate (80+ characters) and fits no cell.
LONG = " ".join(["ab"] * 400) + "."


def _starved(style, *, unfit: int = 3):
    """The `unfit` spares ranked first cannot fit a band cell; the spares behind them can."""
    plan, item_facts = _with_spares(style, spares=unfit + 3)
    for index in range(unfit):
        spare = item_facts[f"m{index}"]
        item_facts[spare.item_id] = spare.model_copy(update={"brief": LONG})
    return plan, item_facts


def _with_pool(style, pool: int):
    shape = style.pages.shape("long").model_copy(update={"band_pool": pool})
    return style.model_copy(
        update={"pages": style.pages.model_copy(update={"shapes": {"long": shape}})}
    )


def _paper(style, monkeypatch):
    """Compose the starved plan; return the paper and every pool the band was offered."""
    seen: list[list[str]] = []
    real = pages.page_end.more_pool

    def recording(*args, **kwargs):
        pool = real(*args, **kwargs)
        seen.append(pool)
        return pool

    monkeypatch.setattr(pages.page_end, "more_pool", recording)
    plan, item_facts = _starved(style)
    return compose(style=style, plan=plan, facts=item_facts, frame_id="a4"), seen


def test_stories_ranked_first_that_cannot_fit_no_longer_starve_the_band(monkeypatch) -> None:
    generous = _with_band_share(_one_page_cap(STYLE), 0.0, per_edition=1)
    paper, seen = _paper(generous, monkeypatch)
    # The fixture is honest: the three stories ranked first are the ones that cannot fit.
    assert seen and all(pool[:3] == ["m0", "m1", "m2"] for pool in seen), seen
    assert _bands(paper), "a deeper pool finds the stories that fit the cell"


def test_a_pool_as_shallow_as_the_band_is_the_old_paper(monkeypatch) -> None:
    """The parameter test: only `band_pool` changes, and the starved band is back."""
    shallow = _with_pool(_with_band_share(_one_page_cap(STYLE), 0.0, per_edition=1), 3)
    paper, _ = _paper(shallow, monkeypatch)
    assert not _bands(paper)
    refused = [one for one in paper.findings if one.code == "page_end.band_form"]
    assert any(one.params.get("cause") == "no_line_fits" for one in refused)


def test_a_longer_frame_takes_the_ration_at_the_print_frames_density() -> None:
    """The phone prints 45 pages for the A4's 25: the ration scales with the page target."""
    shape = STYLE.pages.shape("long")
    print_frame = STYLE.frames[0].frame_id
    assert shape.band_ration(print_frame, print_frame) == shape.band_max_per_edition
    assert shape.band_ration("phone", print_frame) > shape.band_max_per_edition
    # Data only: the same style row with a bigger ration scales with it.
    more = shape.model_copy(update={"band_max_per_edition": shape.band_max_per_edition + 4})
    assert more.band_ration("phone", print_frame) > shape.band_ration("phone", print_frame)


def test_two_bands_never_print_the_same_story(monkeypatch) -> None:
    """A story prints once: the 2 Dec A4 printed one More pair on p7 and again on p13."""
    plan, item_facts = _with_spares(
        _with_band_share(_one_page_cap(STYLE), 0.0, per_edition=3), spares=6
    )
    style = _with_band_share(_one_page_cap(STYLE), 0.0, per_edition=3)
    paper = compose(style=style, plan=plan, facts=item_facts, frame_id="a4")
    per_page = [
        {
            one.item_id
            for one in page.primitives
            if (one.group_id or "").startswith("preview:band:") and one.item_id
        }
        for page in paper.pages
    ]
    per_page = [ids for ids in per_page if ids]
    assert len(per_page) >= 2, "the fixture must print two bands to prove anything"
    assert sum(len(ids) for ids in per_page) == len(set().union(*per_page)), per_page


def test_a_spotlight_band_claims_every_story_its_rows_print() -> None:
    """The phone spotlight's two-row grid claims both rows, not only its first.

    Only the claims the choice returns enter the taken pool; a second row left out of them
    could be offered to the next band and print twice (live-2026-11-16/phone).
    """
    from app.curated.flow import page_end_band
    from app.curated.flow.book import cuts_for
    from tests.curated_band_fixtures import band_spares
    from tests.test_picture_crop import picture

    style = STYLE
    frame = next(one for one in style.frames if one.frame_id == "phone")
    shape = style.pages.shape("long")
    form = next(one for one in shape.band_forms if one.name == "spotlight")
    items = band_spares(3)
    facts = {one.item_id: one for one in items}
    first = items[0].item_id
    facts[first] = items[0].model_copy(
        update={
            "picture": picture(width=1280, height=720, subject=(0.1, 0.1, 0.9, 0.9), coverage=0.2)
        }
    )
    choice = page_end_band._spotlight(
        style,
        shape,
        "phone",
        cuts_for(style),
        facts,
        [one.item_id for one in items],
        form=form,
        story="owner",
        width=frame.content_px,
        type_scale=frame.type_scale,
    )
    assert not isinstance(choice, str)
    printed = {part.item_id for part in choice.parts if part.item_id}
    assert set(choice.stories) == printed
    assert len(printed) == 3
