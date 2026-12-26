"""The source-picture seam: bound owner, stated credit, frozen digest, honest fallback."""

from __future__ import annotations

from datetime import date

import pytest
from pydantic import ValidationError

from app.curated.contracts.blocks import Picture
from app.curated.contracts.common import Reason
from app.curated.contracts.page_plan import Page, PagePlan, Primitive
from app.curated.contracts.picture_facts import PictureRendition
from app.curated.contracts.picture_provenance import (
    picture_class,
    source_picture_of,
    source_picture_problem,
)
from app.curated.contracts.style import Primitive as StylePrimitive
from app.curated.contracts.style import Style
from app.curated.flow.block_parts import BlockContext
from app.curated.flow.composition_effects import compile_effects
from app.curated.flow.picture_binding import PictureBindingRefused, require_proven_pictures
from app.curated.flow.picture_part import picture_part
from app.curated.flow.plan_assemble import Edition, page_plan
from app.curated.styles import load_style
from app.services import reader_plan
from app.services.curated_compose import compose_plans
from tests.curated_editor_fixtures import edit, edition, facts
from tests.curated_picture_fixtures import drawn_picture

URL = "https://example.test/p.jpg"
DIGEST = "a" * 64


def _item(
    item_id: str = "i1",
    *,
    credit: str | None = "Photo Co",
    url: str = URL,
    digest: str = DIGEST,
    label: str | None = "A cover",
):
    picture = drawn_picture(
        url=url,
        kind="photograph",
        credit=credit,
        label=label,
        content_hash=digest,
    )
    return facts(item_id, picture=True, minutes=12, words=800).model_copy(
        update={"picture": picture}
    )


def _compose(item, style: Style | None = None):
    plan = edit(edition(item, day=date(2026, 11, 15)))
    return compose_plans(
        style=style or load_style(), editorial=plan, facts={item.item_id: item}, frames=("a4",)
    )


def _problem_code(problem: Reason | None) -> str:
    assert problem is not None
    return problem.code


def _source_pictures(plan: PagePlan) -> list[Primitive]:
    return [
        one
        for page in plan.pages
        for one in page.primitives
        if one.type == "picture" and picture_class(one) == "source"
    ]


def test_a_composed_picture_carries_its_owner_credit_and_frozen_digest() -> None:
    item = _item()
    plan = _compose(item).page_plans["a4"]
    pictures = _source_pictures(plan)
    assert pictures, "the fixture day prints its item picture"
    picture = pictures[0]
    assert picture.picture_item_id == item.item_id
    assert picture.credit == "Photo Co"
    assert picture.picture_digest == DIGEST
    assert picture.picture_placeholder is False
    assert source_picture_of(picture.src, picture.picture_item_id, {item.item_id: item}) is not None
    assert source_picture_problem(picture, {item.item_id: item}) is None
    wire = reader_plan.reader_primitive(picture.model_dump(mode="json"))
    assert wire["credit"] == "Photo Co"
    assert wire["picture_digest"] == DIGEST
    assert wire["picture_placeholder"] is False


def test_a_source_picture_with_no_credit_prints_none_and_never_invents_one() -> None:
    item = _item(credit=None, label="Unlabelled sleeve")
    picture = _source_pictures(_compose(item).page_plans["a4"])[0]
    assert picture.credit is None
    assert picture.alt == "Unlabelled sleeve"


def test_a_negotiated_rendition_carries_no_digest_for_bytes_not_measured() -> None:
    measured = "https://example.test/maxres.jpg"
    item = _item(url=measured)
    assert item.picture is not None
    facts = item.picture.facts.model_copy(
        update={
            "renditions": (PictureRendition(url="https://example.test/hq.jpg", w_px=480, h_px=360),)
        }
    )
    item = item.model_copy(update={"picture": item.picture.model_copy(update={"facts": facts})})
    printed = _source_pictures(_compose(item).page_plans["a4"])[0]
    assert printed.src == "https://example.test/hq.jpg"
    assert printed.picture_digest is None
    assert source_picture_problem(printed, {"i1": item}) is None


def test_placeholder_and_generated_bindings_refuse_mismatched_metadata() -> None:
    item = _item()
    good = Primitive(
        type="picture",
        x_px=0,
        y_px=0,
        w_px=100,
        h_px=100,
        role="picture",
        alt="Sleeve unavailable",
        credit="Photo Co",
        picture_item_id="i1",
        picture_placeholder=True,
    )
    assert source_picture_problem(good, {"i1": item}) is None
    wrong_credit = good.model_copy(update={"credit": "Other"})
    assert _problem_code(source_picture_problem(wrong_credit, {"i1": item})) == (
        "picture.source.credit_mismatch"
    )
    wrong_owner = good.model_copy(update={"picture_item_id": "i2"})
    assert _problem_code(source_picture_problem(wrong_owner, {"i1": item})) == (
        "picture.placeholder.owner_missing"
    )
    with pytest.raises(ValidationError):
        Primitive(
            type="picture",
            x_px=0,
            y_px=0,
            w_px=100,
            h_px=100,
            role="picture",
            src="https://example.test/p.jpg",
            alt="Pretends to draw",
            picture_placeholder=True,
        )
    with pytest.raises(ValidationError):
        Primitive(
            type="picture",
            x_px=0,
            y_px=0,
            w_px=100,
            h_px=100,
            role="picture",
            alt="Bad digest",
            picture_digest="not-a-digest",
        )
    generated = "data:image/svg+xml;charset=utf-8,%3Csvg%2F%3E"
    with pytest.raises(ValidationError):
        Primitive(
            type="picture",
            x_px=0,
            y_px=0,
            w_px=100,
            h_px=20,
            role="ground",
            src=generated,
            alt="Generated ground",
            credit="Invented",
        )
    with pytest.raises(ValidationError):
        Primitive(
            type="picture",
            x_px=0,
            y_px=0,
            w_px=100,
            h_px=20,
            role="ground",
            src=generated,
            alt="Generated ground",
            picture_digest=DIGEST,
        )


def test_a_source_picture_with_no_label_or_credit_omits_both() -> None:
    picture = _source_pictures(_compose(_item(credit=None, label=None)).page_plans["a4"])[0]
    assert picture.credit is None
    assert picture.alt is None


def test_a_wrong_owner_or_unproven_address_or_changed_credit_or_digest_is_refused() -> None:
    item = _item()
    other = _item("i2", url="https://example.test/other.jpg", credit="Other Co", digest="b" * 64)
    pool = {"i1": item, "i2": other}
    picture = _source_pictures(_compose(item).page_plans["a4"])[0]
    assert source_picture_problem(picture, pool) is None
    wrong_owner = picture.model_copy(update={"picture_item_id": "i2"})
    assert _problem_code(source_picture_problem(wrong_owner, pool)) == "picture.source.unproven"
    assert _problem_code(source_picture_problem(picture, {})) == "picture.source.unproven"
    no_owner = picture.model_copy(update={"picture_item_id": None})
    assert _problem_code(source_picture_problem(no_owner, pool)) == "picture.source.owner_missing"
    wrong_credit = picture.model_copy(update={"credit": "Invented Co"})
    assert (
        _problem_code(source_picture_problem(wrong_credit, pool))
        == "picture.source.credit_mismatch"
    )
    wrong_digest = picture.model_copy(update={"picture_digest": "c" * 64})
    assert (
        _problem_code(source_picture_problem(wrong_digest, pool))
        == "picture.source.digest_mismatch"
    )


def test_a_series_band_or_item_proves_its_members_inherited_cover() -> None:
    from app.curated.contracts.facts import Entry

    cover = drawn_picture(
        url="https://example.test/series.jpg",
        kind="photograph",
        credit="AniList",
        label="Series cover",
        content_hash=DIGEST,
    )
    episode = Entry(
        entry_id="anilist:1:2",
        series_id="anilist:1",
        series="A Show",
        episode=2,
        picture=cover,
    )
    pool = {"i1": facts("i1", kind="video").model_copy(update={"entries": (episode,)})}
    picture = Primitive(
        type="picture",
        x_px=0,
        y_px=0,
        w_px=100,
        h_px=100,
        role="picture",
        src=cover.url,
        alt="Series cover",
        credit="AniList",
        picture_digest=DIGEST,
        picture_item_id="anilist:1",
    )
    assert source_picture_problem(picture, pool) is None
    as_item = picture.model_copy(update={"picture_item_id": "i1"})
    assert source_picture_problem(as_item, pool) is None
    wrong = picture.model_copy(update={"picture_item_id": "anilist:2"})
    assert _problem_code(source_picture_problem(wrong, pool)) == "picture.source.unproven"


def test_plan_assembly_refuses_a_wrong_owner_picture() -> None:
    item = _item()
    other = _item("i2", url="https://example.test/other.jpg", credit="Other Co", digest="b" * 64)
    plan = _compose(item).page_plans["a4"]
    picture = _source_pictures(plan)[0]
    wrong = picture.model_copy(update={"picture_item_id": "i2"})
    style = load_style()
    forged = Page(n=1, role="body", slack_px=0, primitives=[wrong])
    with pytest.raises(PictureBindingRefused) as caught:
        page_plan(
            style,
            style.frames[0],
            [forged],
            Edition(edition_id="ed-1", section="", item_id="i1"),
            facts={"i1": item, "i2": other},
        )
    assert caught.value.reason.code == "picture.source.unproven"
    with pytest.raises(PictureBindingRefused):
        require_proven_pictures(
            PagePlan(
                schema_version="14",
                edition_id="e",
                frame_id="a4",
                provenance=plan.provenance,
                palette=plan.palette,
                pages=[forged],
            ),
            {"i1": item, "i2": other},
        )


def test_generated_paper_art_stays_separate_from_source_pictures() -> None:
    art = next(
        one
        for page in _compose(_item()).page_plans["a4"].pages
        for one in page.primitives
        if one.type == "picture" and picture_class(one) == "generated"
    )
    assert art.role == "ground"
    assert art.picture_item_id is None
    assert art.credit is None
    assert art.picture_digest is None
    assert source_picture_problem(art, {"i1": _item()}) is None


def test_style_data_changes_a_source_picture_treatment_without_code() -> None:
    style = load_style()
    frame = style.frames[0]
    item = _item()
    part = picture_part(
        style,
        StylePrimitive(type="picture", min_px=100, ideal_px=306, max_px=306),
        BlockContext(item=item),
        306,
        0,
    )
    assert part is not None
    for row, kind in (
        ({"kind": "duotone", "dark": "ink", "light": "paper"}, "duotone"),
        ({"kind": "one_colour", "ink": "accent"}, "one_colour"),
    ):
        primitive = StylePrimitive.model_validate({"type": "picture", "filter": row})
        drawn = compile_effects(primitive, part, style=style, frame=frame, desk_id="world")
        assert drawn.filter is not None and drawn.filter.kind == kind
        if kind == "duotone":
            assert drawn.filter.dark_hex is not None and drawn.filter.light_hex is not None
        else:
            assert drawn.filter.ink_hex is not None


def test_a_missing_bound_picture_uses_the_slots_placeholder_policy() -> None:
    style = load_style()
    missing = Picture.model_validate(
        {
            "url": "https://example.test/gone.jpg",
            "label": "Sleeve unavailable",
            "credit": "Photo Co",
            "missing": True,
        }
    )
    item = facts("i1", picture=True).model_copy(update={"picture": missing})
    omit = StylePrimitive(type="picture", min_px=100, ideal_px=306, max_px=306)
    assert picture_part(style, omit, BlockContext(item=item), 306, 0) is None
    plate = StylePrimitive(
        type="picture",
        min_px=100,
        ideal_px=306,
        max_px=306,
        picture_placeholder="plate",
    )
    part = picture_part(style, plate, BlockContext(item=item), 306, 0)
    assert part is not None
    assert part.src is None
    assert part.picture_placeholder is True
    assert part.picture_item_id == "i1"
    assert part.alt == "Sleeve unavailable"
    assert part.credit == "Photo Co"
    drawn = compile_effects(plate, part, style=style, frame=style.frames[0], desk_id="")
    assert drawn.type == "picture"
    assert drawn.picture_placeholder is True
    assert drawn.src is None
    assert drawn.alt == "Sleeve unavailable"
    assert drawn.credit == "Photo Co"
    assert source_picture_problem(drawn, {"i1": item}) is None
    wire = reader_plan.reader_primitive(drawn.model_dump(mode="json"))
    assert wire["picture_placeholder"] is True


def test_a_second_item_supplies_different_art_through_the_same_role() -> None:
    first = _item("i1", url="https://example.test/sleeve-a.jpg", credit="Label A", digest="a" * 64)
    second = _item("i2", url="https://example.test/sleeve-b.jpg", credit="Label B", digest="b" * 64)
    one = _source_pictures(_compose(first).page_plans["a4"])[0]
    two = _source_pictures(_compose(second).page_plans["a4"])[0]
    assert (one.src, one.credit, one.picture_digest) != (two.src, two.credit, two.picture_digest)
    assert (two.src, two.credit, two.picture_digest) == (
        "https://example.test/sleeve-b.jpg",
        "Label B",
        "b" * 64,
    )


def test_frozen_plan_and_wire_bytes_stay_old_while_a_new_issue_binds_changed_bytes() -> None:
    item = _item()
    plan = _compose(item).page_plans["a4"]
    stored = plan.model_dump(mode="json")
    before = {
        key: (value.gzip, value.etag) for key, value in reader_plan.wire_artifacts(stored).items()
    }
    assert item.picture is not None
    changed = item.model_copy(
        update={
            "picture": item.picture.model_copy(
                update={"facts": item.picture.facts.model_copy(update={"content_hash": "c" * 64})}
            )
        }
    )
    new_plan = _compose(changed).page_plans["a4"]
    assert _source_pictures(new_plan)[0].src == URL
    assert _source_pictures(new_plan)[0].picture_digest == "c" * 64
    assert _source_pictures(plan)[0].picture_digest == DIGEST
    assert plan.model_dump(mode="json") == stored
    unchanged = {
        key: (value.gzip, value.etag)
        for key, value in reader_plan.wire_artifacts(plan.model_dump(mode="json")).items()
    }
    assert unchanged == before
