"""Story placement ranges remain indices into the original source body."""

from uuid import uuid4

from app.composition.layout import Block, BlockItem, PageGeometry, Section, place
from app.composition.typography import TypeSpec


def test_plate_removed_for_masthead_preserves_source_block_indices() -> None:
    image = "https://example.invalid/cover.jpg"
    body = (
        {"kind": "paragraph", "text": "First. " * 120},
        {"kind": "image", "url": image},
        {"kind": "paragraph", "text": "Last. " * 200},
        {"kind": "heading", "text": "Final heading"},
    )
    item = BlockItem(
        item_version_id=uuid4(),
        text="story",
        title="A long headline " * 3,
        summary="A deck " * 30,
        blocks=body,
        image_url=image,
    )
    plan = place(
        sections=[
            Section(
                key="front",
                pages=None,
                blocks=(Block(key="main", items=(item,), style="story"),),
            )
        ],
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
        spans=[[12]],
        masthead=True,
    )

    assert not plan.cuts
    assert plan.placements
    assert plan.placements[0].display["plate"] is False
    covered = [
        index
        for placement in plan.placements
        for index in range(placement.block_start, placement.block_end + 1)
    ]
    assert covered == list(range(len(body)))
