"""The four contracts accept a minimal valid example and refuse a broken one.

Each contract gets one positive case and one negative control that names the
failure the contract exists to stop: a reason with no code, a block that needs a
fact the item lacks, a style that names a cut with no metrics table, and a
primitive whose geometry is not whole pixels.

The cross-contract rules live in `test_curated_contracts_rules.py`.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest
from pydantic import ValidationError

from app.curated.contracts import page_plan
from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.common import SCHEMA_VERSION, FitCode, Reason
from app.curated.contracts.editorial import (
    Counts,
    EditorialPlan,
    Extent,
    Feature,
    Inputs,
    Preset,
    RundownGroup,
)
from app.curated.contracts.facts import BodyBlock, Creator, ItemFacts, Length, When
from app.curated.contracts.page_plan import Page, PagePlan, Palette, Primitive, Provenance
from app.curated.contracts.release_batches import ReleaseRules
from app.curated.contracts.style import (
    Block,
    ColumnItem,
    Contents,
    EndPanel,
    Fit,
    FitMove,
    Font,
    Frame,
    Notices,
    Pages,
    PictureStretch,
    SectionDef,
    SectionRule,
    Style,
    Tokens,
    TypeSpec,
)
from app.curated.contracts.style import (
    Primitive as StylePrimitive,
)

#: The colours every plan needs. Six roles, resolved (page kit §6).
PALETTE = Palette(
    stock="#31423a",
    accent="#9c7538",
    paper="#f2eee4",
    ink="#1b221f",
    chalk="#efe9db",
    soft="#d8b276",
)


def item_facts(**overrides: object) -> ItemFacts:
    """One article, with the fields a feature block needs."""
    data: dict[str, object] = {
        "schema_version": "1",
        "item_id": "a1",
        "version_id": "a1@1",
        "source_id": "s1",
        "kind": "article",
        "title": "The last hand-set newspaper in the valley",
        "creator": Creator(creator_id="c1", name="Mara Okonkwo"),
        "deck": "A weekly paper still sets every line in metal.",
        "when": When(at=datetime(2026, 11, 13, 7, 0, tzinfo=UTC), kind="published"),
        "language": "en",
        "text_extent": "full",
        "length": Length(value=14, unit="read", source="counted"),
        "body": [BodyBlock(kind="paragraph", text="On Thursday nights the lights stay on.")],
    }
    data.update(overrides)
    return ItemFacts.model_validate(data)


def editorial_plan() -> EditorialPlan:
    """One feature, no rundown: the smallest plan that prints one item once."""
    return EditorialPlan(
        schema_version="1",
        edition_id="e1",
        date=date(2026, 11, 20),
        label="Morning tea",
        inputs=Inputs(
            preset=Preset(time="short", lean="catch up", articles="preview", medium="screen"),
            reader_name="Dhruv",
            facts_version="f1",
        ),
        lead="a1",
        features=[
            Feature(
                item_id="a1",
                mode="preview",
                weight=10,
                reasons=[Reason(kind="signal", code="favourite", params={"who": "Mara Okonkwo"})],
            )
        ],
        order=["a1"],
        rundown=[RundownGroup(group_id="read", item_ids=[])],
        extent=Extent(read=5, watch=0, listen=0),
        counts=Counts(features=1, rundown=0),
    )


def rundown_plan() -> EditorialPlan:
    """A day with nothing to feature: a cover, and every item as a rundown row."""
    return EditorialPlan(
        schema_version="1",
        edition_id="e2",
        date=date(2026, 11, 13),
        label="Quiet day",
        inputs=Inputs(
            preset=Preset(time="short", lean="catch up", articles="auto", medium="screen"),
            reader_name="Dhruv",
            facts_version="f1",
        ),
        kind="rundown",
        rundown=[RundownGroup(group_id="read", item_ids=["a1", "a2"])],
        extent=Extent(read=6, watch=0, listen=0),
        counts=Counts(features=0, rundown=2),
    )


def test_a_rundown_edition_has_no_lead_and_no_features() -> None:
    """§8.0, the owner's decision: a day with nothing to feature is a rundown edition.

    It states that it is one; being one is what lets it have no lead and no features, so a
    plan cannot lose its lead by accident and still pass as an edition.
    """
    plan = rundown_plan()
    assert plan.kind == "rundown"
    assert plan.lead is None and plan.features == [] and plan.order == []


def test_an_edition_that_states_nothing_is_an_edition() -> None:
    """The field is defaulted: every plan that exists today still validates as one."""
    assert editorial_plan().kind == "edition"


def test_a_rundown_edition_that_names_a_lead_is_refused() -> None:
    """The tie: a rundown edition prints no lead, and an edition prints one."""
    with pytest.raises(ValidationError, match="rundown"):
        rundown_plan().model_copy(update={"lead": "a1"}).model_validate(
            {**rundown_plan().model_dump(), "lead": "a1"}
        )
    with pytest.raises(ValidationError):
        rundown_plan().model_copy(
            update={
                "features": [
                    Feature(
                        item_id="a1",
                        mode="full",
                        weight=1,
                        reasons=[Reason(kind="signal", code="favourite")],
                    )
                ]
            }
        ).model_validate(
            {
                **rundown_plan().model_dump(),
                "features": [
                    {
                        "item_id": "a1",
                        "mode": "full",
                        "weight": 1,
                        "reasons": [{"kind": "signal", "code": "favourite"}],
                    }
                ],
            }
        )


def test_an_edition_with_no_lead_or_no_features_is_refused() -> None:
    """An edition with nothing to feature must say it is a rundown edition instead."""
    with pytest.raises(ValidationError):
        EditorialPlan.model_validate({**editorial_plan().model_dump(), "lead": None})
    with pytest.raises(ValidationError):
        EditorialPlan.model_validate({**editorial_plan().model_dump(), "features": [], "order": []})


def test_a_rundown_edition_that_prints_nothing_is_refused() -> None:
    """A rundown edition lists at least one row: an empty day is not an edition."""
    with pytest.raises(ValidationError, match="rundown"):
        EditorialPlan.model_validate(
            {
                **rundown_plan().model_dump(),
                "rundown": [{"group_id": "read", "item_ids": []}],
                "counts": {"features": 0, "rundown": 0},
            }
        )


def magazine_style() -> Style:
    """The smallest true style: one A4 frame, one cut, one section, one block."""
    return Style(
        schema_version="1",
        name="magazine",
        version="1",
        frames=[
            Frame(
                frame_id="a4",
                width_px=794,
                height_px=1123,
                margin_left_px=74,
                margin_right_px=74,
                margin_top_px=136,
                margin_bottom_px=75,
                columns_px=[306, 306],
                gutter_px=34,
                line_px=24,
            )
        ],
        fonts={"Newsreader": Font(file="newsreader-regular.woff2", metrics_id="newsreader-400")},
        types={"body": TypeSpec(cut="Newsreader", size_px=15, line_px=24)},
        tokens=Tokens(colours={"ink": "#1b221f"}, spacing_px=[6, 12, 24, 48]),
        body_cut=HOUSE_RULE,
        blocks={
            "article-head": Block(
                needs=["title", "creator", "body"],
                primitives=[
                    StylePrimitive(type="text", style="body", text="{title}"),
                ],
            )
        },
        body_blocks={
            "paragraph": "article-head",
            "heading": "article-head",
            "quote": "article-head",
            "list": "article-head",
            "image": "article-head",
            "code": "article-head",
            "divider": "article-head",
        },
        sections={
            "article": SectionDef(section_id="article", head_block="article-head", stream=True)
        },
        section_rules=[SectionRule(item_kind="article", mode="preview", section_id="article")],
        column_items=[
            ColumnItem(item="text_line", may_end_column=True),
            ColumnItem(item="heading", may_end_column=False, keep_with=2),
        ],
        notices=Notices(
            run_by="picture_shape",
            odd_run_opens_with_feature=True,
            max_per_row=2,
            lone_notice_becomes_feature=True,
            album_stands_alone=True,
        ),
        picture_stretch=[
            PictureStretch(picture_kind="photograph", shrink=0.85, grow=1.15),
            PictureStretch(picture_kind="sleeve", shrink=0.6, grow=1.6, column_fixed=False),
        ],
        release_batches=ReleaseRules(min_count=6, max_hours=48),
        fit=Fit(
            moves=[FitMove(step=1, code="fit.gaps")],
            slack_max_px=152,
        ),
        pages=Pages(
            order=["cover", "body"],
            contents=Contents(min_features=4),
            end=EndPanel(forms=["band", "stack", "back"]),
        ),
    )


def page_plan_document() -> PagePlan:
    """One page holding one resolved text primitive."""
    text = Primitive(
        type="text",
        x_px=74,
        y_px=136,
        w_px=306,
        h_px=24,
        role="body",
        cut="Newsreader",
        size_px=15,
        line_px=24,
        lines=[page_plan.TextLine(text="On Thursday nights the lights stay on.", width_px=288)],
        item_id="a1",
        block_index=0,
        line_index=0,
    )
    return PagePlan(
        schema_version="1",
        edition_id="e1",
        frame_id="a4",
        provenance=Provenance(
            engine="curated",
            engine_version="0.1.0",
            style_name="magazine",
            style_version="1",
            contract_versions={
                "facts": "1",
                "editorial": "1",
                "style": "1",
                "page_plan": "1",
            },
        ),
        palette=PALETTE,
        pages=[
            Page(n=1, role="cover", stock=True, slack_px=0, primitives=[text], feats=["a1"]),
            Page(n=2, role="body", slack_px=40),
        ],
    )


def test_facts_accepts_one_article() -> None:
    """A minimal item validates, and it knows which slots it fills."""
    from app.curated.contracts.rules import fact_slots

    facts_model = item_facts()
    assert facts_model.title.startswith("The last")
    assert {"title", "deck", "body", "length"} <= fact_slots(facts_model)


def test_editorial_plan_accepts_one_feature() -> None:
    """A plan with one feature, one reason and no rundown validates."""
    plan = editorial_plan()
    assert plan.features[0].reasons[0].code == "favourite"


def test_style_accepts_one_section() -> None:
    """A style that maps every body kind and measures its cut validates."""
    style_model = magazine_style()
    assert style_model.section_for("article", "preview").head_block == "article-head"


def test_page_plan_accepts_one_page() -> None:
    """A plan whose lines are already broken validates and reserves print colour."""
    plan = page_plan_document()
    assert plan.pages[0].primitives[0].lines[0].width_px == 288
    assert plan.print_palette.stock == "#ffffff"


def test_every_top_level_schema_is_generated() -> None:
    """Each contract exports a JSON Schema: the reader is its consumer at step 1."""
    for model in (ItemFacts, EditorialPlan, Style, PagePlan):
        schema = model.model_json_schema()
        assert schema["title"]
    # Amendment 17 adds picture scale, amendment 18 the franchise and plane facts,
    # picture facts take 11 at batch 2, and ADR-0088 am. 24 adds the block language.
    assert SCHEMA_VERSION == "12"  # the version is a contract, not a comment


def test_a_reason_without_a_code_is_refused() -> None:
    """The AGENTS.md invariant: a reason is `{kind, code, params}`, never prose."""
    with pytest.raises(ValidationError):
        Reason(kind="signal", code="")
    with pytest.raises(ValidationError):
        Reason(kind="signal")  # type: ignore[call-arg]


def test_a_primitive_with_a_fractional_pixel_is_refused() -> None:
    """Units are whole pixels at 96 dpi (§2.10); a float is a measuring bug."""
    with pytest.raises(ValidationError):
        Primitive(
            type="rule",
            x_px=74.5,  # type: ignore[arg-type]
            y_px=136,
            w_px=306,
            h_px=1,
            role="rule",
        )


def test_a_marks_primitive_states_the_marks_it_fills_and_draws() -> None:
    """Page kit §5, "previously": the reader draws the filled marks and the open ones.

    One number without the other is a row of marks that says nothing, and a rule that is
    not a marks part cannot carry them: the counts are the series' position, not a style.
    """
    marks = Primitive(
        type="marks",
        x_px=74,
        y_px=136,
        w_px=306,
        h_px=12,
        role="marks",
        marks_filled=7,
        marks_of=12,
    )
    assert (marks.marks_filled, marks.marks_of) == (7, 12)
    with pytest.raises(ValidationError):
        Primitive(
            type="marks",
            x_px=74,
            y_px=136,
            w_px=306,
            h_px=12,
            role="marks",
            marks_filled=7,
        )
    with pytest.raises(ValidationError):
        Primitive(
            type="marks",
            x_px=74,
            y_px=136,
            w_px=306,
            h_px=12,
            role="marks",
            marks_of=12,
        )
    with pytest.raises(ValidationError):
        Primitive(
            type="rule",
            x_px=74,
            y_px=136,
            w_px=306,
            h_px=1,
            role="rule",
            marks_filled=7,
            marks_of=12,
        )
    with pytest.raises(ValidationError):
        Primitive(
            type="marks",
            x_px=74,
            y_px=136,
            w_px=306,
            h_px=12,
            role="marks",
            marks_filled=13,
            marks_of=12,
        )


def test_a_style_that_names_an_unmeasured_cut_is_refused() -> None:
    """A cut with no metrics table would break the line count (§2.6)."""
    from app.curated.contracts.rules import ContractError, check_style_fonts

    broken = magazine_style().model_copy(
        update={"types": {"body": TypeSpec(cut="Fraunces", size_px=15, line_px=24)}}
    )
    with pytest.raises(ContractError, match="Fraunces"):
        check_style_fonts(broken)


def test_a_block_that_needs_a_missing_fact_is_refused() -> None:
    """A block states what it needs; an item without it never prints the block."""
    from app.curated.contracts.rules import ContractError, check_block_needs

    style_model = magazine_style().model_copy(
        update={
            "blocks": {
                "article-head": Block(
                    needs=["title", "creator", "body", "deck"],
                    primitives=[StylePrimitive(type="text", style="body", text="{title}")],
                )
            }
        }
    )
    deckless = item_facts(deck=None)
    with pytest.raises(ContractError, match="deck"):
        check_block_needs(style_model, editorial_plan(), {"a1": deckless})


def test_a_pairing_or_feature_absent_from_the_facts_is_refused() -> None:
    """The editorial plan may name only items the facts hold."""
    from app.curated.contracts.rules import ContractError, check_editorial_references

    with pytest.raises(ContractError, match="a1"):
        check_editorial_references(editorial_plan(), {})


def test_fit_records_use_the_page_kits_steps() -> None:
    """Step numbers are page kit §7.5's five, and a step of six cannot exist."""
    with pytest.raises(ValidationError):
        FitCode.model_validate({"step": 6, "code": "fit.rundown_rows"})


def test_a_primitive_stands_against_the_edge_the_plan_names() -> None:
    """§7.1: a text part is left-aligned unless the plan says `right` (the mockup's column).

    The mockup right-aligns a rundown row's length in its 142 px column and a group's count at
    the block's right edge (`magazine.html` §242 to 251). The reader draws the line against the
    edge the plan names and measures nothing, so the field is the plan's; it is additive, so a
    plan written before it existed draws exactly as it did.
    """
    made = page_plan_document()
    text = made.pages[0].primitives[0]
    assert text.align == "left", "a primitive that names no edge stands at the left"
    assert text.model_copy(update={"align": "right"}).align == "right"
    with pytest.raises(ValidationError):
        Primitive.model_validate(text.model_dump() | {"align": "centre"})


def test_a_page_shape_is_one_regions_block_with_named_rows() -> None:
    """L2: a page shape is a Block whose root is `regions`, and its rows are `region`s.

    The vocabulary is the contract (ADR amendment 28): a region states its height rule
    and its name, so the compiler can solve the page and state a reason about a row.
    A `repeat` states what it walks; a `regions` states nothing else in the block.
    """
    shape = Block(
        needs=["title"],
        primitives=[
            StylePrimitive.model_validate(
                {
                    "type": "regions",
                    "box": "art",
                    "gap_px": 12,
                    "children": [
                        {
                            "type": "region",
                            "id": "sky",
                            "height": {"share": 0.62},
                            "columns": [0, 1],
                            "children": [StylePrimitive(type="text", style="title")],
                        },
                        {
                            "type": "region",
                            "id": "strip",
                            "height": {"fill": 1, "min_px": 190},
                            "children": [
                                StylePrimitive.model_validate(
                                    {
                                        "type": "repeat",
                                        "of": "entries",
                                        "cells": 3,
                                        "max_rows": 1,
                                        "cell_height": {"native": True},
                                        "children": [StylePrimitive(type="text", style="label")],
                                    }
                                )
                            ],
                        },
                    ],
                }
            )
        ],
    )
    regions = shape.primitives[0]
    assert regions.children[0].id == "sky"
    assert regions.children[1].height is not None
    assert regions.children[1].height.fill == 1
    assert regions.children[1].children[0].of == "entries"


@pytest.mark.parametrize(
    ("document", "message"),
    [
        (
            {"type": "regions", "children": [{"type": "text", "style": "title"}]},
            "a regions holds regions",
        ),
        (
            {
                "type": "regions",
                "children": [
                    {
                        "type": "region",
                        "id": "sky",
                        "children": [{"type": "text", "style": "title"}],
                    }
                ],
            },
            "a region states its height",
        ),
        (
            {
                "type": "regions",
                "children": [
                    {
                        "type": "region",
                        "height": {"fill": 1},
                        "children": [{"type": "text", "style": "title"}],
                    }
                ],
            },
            "a region states its name",
        ),
        (
            {
                "type": "regions",
                "children": [
                    {
                        "type": "region",
                        "id": "sky",
                        "height": {"fill": 1},
                        "children": [{"type": "text", "style": "title"}],
                    },
                    {
                        "type": "region",
                        "id": "sky",
                        "height": {"fill": 1},
                        "children": [{"type": "text", "style": "title"}],
                    },
                ],
            },
            "one region, one name",
        ),
        (
            {
                "type": "regions",
                "children": [
                    {
                        "type": "region",
                        "id": "sky",
                        "height": {"share": 0.5, "fill": 1},
                        "children": [{"type": "text", "style": "title"}],
                    }
                ],
            },
            "a region states one height rule",
        ),
    ],
)
def test_a_page_shape_refuses_the_row_it_cannot_solve(
    document: dict[str, object], message: str
) -> None:
    """One falsifier per rule in `Regions`, so the vocabulary cannot drift silently."""
    with pytest.raises(ValidationError, match=message):
        StylePrimitive.model_validate(document)


def test_a_region_stands_only_inside_a_regions() -> None:
    """A region is a row of a page, not a child of a stack: the nesting is refused."""
    with pytest.raises(ValidationError, match="a region stands in a regions"):
        Block(
            primitives=[
                StylePrimitive.model_validate(
                    {
                        "type": "stack",
                        "children": [
                            {
                                "type": "region",
                                "id": "sky",
                                "height": {"fill": 1},
                                "children": [{"type": "text", "style": "title"}],
                            }
                        ],
                    }
                )
            ]
        )


def test_a_regions_is_the_blocks_root_primitive() -> None:
    """A block that states `regions` states nothing else: the page shape is the block."""
    with pytest.raises(ValidationError, match="a page shape is one regions"):
        Block(
            primitives=[
                StylePrimitive.model_validate(
                    {
                        "type": "regions",
                        "children": [
                            {
                                "type": "region",
                                "id": "sky",
                                "height": {"fill": 1},
                                "children": [{"type": "text", "style": "title"}],
                            }
                        ],
                    }
                ),
                StylePrimitive(type="text", style="title", text="{title}"),
            ]
        )


def test_a_repeat_states_what_it_walks_and_holds_one_cell_block() -> None:
    """A repeat is one child block placed once per item: no `of`, no repeat."""
    with pytest.raises(ValidationError, match="a repeat states what it walks"):
        StylePrimitive.model_validate(
            {"type": "repeat", "children": [StylePrimitive(type="text", style="label")]}
        )
    with pytest.raises(ValidationError, match="a repeat places one block"):
        StylePrimitive.model_validate(
            {
                "type": "repeat",
                "of": "rows",
                "children": [
                    StylePrimitive(type="text", style="label"),
                    StylePrimitive(type="text", style="label"),
                ],
            }
        )


@pytest.mark.parametrize("pads", ["12", [1, 2], [1, 2, 3], [1, 2, 3, "4"], {"a4": [1, 2]}])
def test_a_row_states_four_integer_pads_or_none(pads: object) -> None:
    """A page row's padding is four whole pixels: a string or a short tuple never loads.

    The compiler reads pads as numbers, so the contract proves they are numbers once, at
    load, with a clear error instead of an arithmetic failure three stages later.
    """
    with pytest.raises(ValidationError):
        StylePrimitive.model_validate(
            {"type": "stack", "pad_px": pads, "children": [{"type": "text", "style": "title"}]}
        )
