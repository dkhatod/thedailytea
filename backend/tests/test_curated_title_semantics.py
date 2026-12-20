"""A story title carries its meaning through the generic block renderer."""

from app.curated.contracts.style import Block, Primitive
from app.curated.flow.block_parts import BlockContext
from app.curated.flow.book import cuts_for
from app.curated.flow.measure.block_layout import render
from app.curated.styles import load_style
from tests.test_curated_editor import facts


def test_title_slot_is_a_title_not_body_even_when_its_type_style_is_custom():
    style = load_style()
    item = facts("story")
    parts = render(
        style,
        "more-row",
        BlockContext(
            item=item,
            values={"item.title": item.title, "more.row_number": "01", "item.length": "3 min"},
        ),
        500,
        cuts_for(style),
    )
    headline = next(
        part
        for part in parts
        if part.lines and " ".join(line.text for line in part.lines) == item.title
    )
    assert headline.role == "title"
    assert all(
        part.role != "title"
        for part in parts
        if part.lines and " ".join(line.text for line in part.lines) == "3 min"
    )


def test_a_grouped_label_is_not_mistaken_for_a_story_title():
    style = load_style()
    item = facts("grouped")
    parts = render(
        style,
        "more-row",
        BlockContext(
            item=item,
            values={
                "item.title": "A source · 12 titles",
                "more.row_number": "01",
                "item.length": "3 min",
            },
        ),
        500,
        cuts_for(style),
    )
    assert all(part.role != "title" for part in parts)


def test_another_data_only_block_gets_the_same_title_semantics():
    style = load_style()
    item = facts("second")
    block = Block(
        needs=[], primitives=[Primitive(type="text", style="row-title", text="{item.title}")]
    )
    style = style.model_copy(update={"blocks": {**style.blocks, "other-title": block}})
    parts = render(
        style,
        "other-title",
        BlockContext(item=item, values={"item.title": item.title}),
        500,
        cuts_for(style),
    )
    assert parts[0].role == "title"
