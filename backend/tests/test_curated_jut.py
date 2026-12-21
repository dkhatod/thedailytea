"""The jut: a picture keeps its column and leaves it by the margin beside it (north star).

Each test states one link of the chain a jut travels, so a break names itself:

- the page edge a column stands against (`outer_edges`), and the writer's box for it;
- the stream operation that stamps the claim on the image the author placed;
- the form's proportions (`min_aspect`, `max_aspect`) and room cost (`ink`) are row data, so a
  designer who changes only `beat.json` changes which pictures jut (the parameter test), and a
  tall still and a wide still each find their own form (the second consumer);
- a flow slot asks only about stills the stream holds (`landable`).
"""

from __future__ import annotations

from dataclasses import replace

from app.curated.contracts.beat import BeatFormRow
from app.curated.flow.beat import BeatPool, negotiate_beat
from app.curated.flow.beat.jut import apply_jut
from app.curated.flow.block_parts import Part
from app.curated.flow.columns import Item
from app.curated.flow.page_primitives import column_primitives, outer_edges
from app.curated.flow.section_types import Section
from tests.test_immersive_beat import beat_style, frame, measured, still

TRIM = (794, 1123)


def _picture_item(story: str = "s1", block: int = 3) -> Item:
    part = Part("picture", "picture", "ink", "", 0, 0, 300, 200, src="a.jpg")
    return Item(
        kind="box",
        height_px=200,
        role="picture",
        parts=(part,),
        item_id=story,
        block_index=block,
        block_kind="image",
    )


def test_a_column_stands_against_the_edges_of_the_page_it_touches() -> None:
    assert outer_edges(1, 2) == ("left",)
    assert outer_edges(2, 2) == ("right",)
    assert outer_edges(1, 1) == ("left", "right"), "a lone column (the phone) touches both"
    assert outer_edges(2, 3) == (), "a middle column has no margin of its own"


def test_the_writer_runs_an_outer_claim_to_the_edge_of_its_column_and_no_further() -> None:
    item = _picture_item()
    item = replace(item, parts=(replace(item.parts[0], bleed=("outer",)),))
    left, _ = column_primitives([item], 74, 100, 300, trim=TRIM, outer=outer_edges(1, 2))
    right, _ = column_primitives([item], 420, 100, 300, trim=TRIM, outer=outer_edges(2, 2))
    middle, _ = column_primitives([item], 250, 100, 300, trim=TRIM, outer=outer_edges(2, 3))
    assert (left[0].x_px, left[0].w_px) == (0, 374), "left edge, right side stays"
    assert (right[0].x_px, right[0].w_px) == (420, 374), "right edge, left side stays"
    assert (middle[0].x_px, middle[0].w_px) == (250, 300), "no margin of its own: unchanged"


def test_the_stream_operation_stamps_the_claim_on_the_authors_image() -> None:
    section = Section(name="news", section_id="news", items=(_picture_item(), _picture_item("s2")))
    (out,) = apply_jut([section], "s1", 3) or ()
    assert out.items[0].parts[0].bleed == ("outer",)
    assert out.items[1].parts[0].bleed == (), "another story's picture is not touched"
    assert apply_jut([section], "s1", 9) is None, "a block the stream lacks is left as authored"


def _chosen(beat, **capacity: object) -> str | None:
    pool = BeatPool([still("https://a.test/x.jpg", facts=measured(**capacity))])
    decision = negotiate_beat(
        item_id="s1",
        pool=pool,
        beat=beat,
        frame=frame(),
        salience=1.0,
        ends_page=True,
        slot="flow",
    )
    return decision.form_id if decision else None


def test_a_squarish_still_juts_and_a_wide_one_takes_the_leaf() -> None:
    beat = beat_style()
    assert _chosen(beat, px_w=1000, px_h=1000, aspect_label="1:1") == "jut"
    assert _chosen(beat, px_w=1600, px_h=900, aspect_label="16:9") == "leaf_room"


def test_the_row_is_the_parameter_proportions_and_cost_are_data() -> None:
    """Change only the jut's row: the squarish still takes the leaf, or a wide one juts."""
    beat = beat_style()

    def with_jut(**update: object):
        rows = tuple(
            row.model_copy(update=update) if row.form_id == "jut" else row for row in beat.forms
        )
        return beat.model_copy(update={"forms": rows})

    assert _chosen(with_jut(enabled=False), px_w=1000, px_h=1000) == "leaf_room"
    assert _chosen(with_jut(max_aspect=2.0), px_w=1600, px_h=900) == "jut"
    assert _chosen(with_jut(ink=0.9), px_w=1000, px_h=1000) == "leaf_room", "a dearer form loses"


def test_a_flow_slot_asks_only_about_stills_the_stream_holds() -> None:
    beat = beat_style()
    pool = BeatPool(
        [
            still("https://a.test/one.jpg", block=1, facts=measured(px_w=1000, px_h=1000)),
            still("https://a.test/two.jpg", block=2, facts=measured(px_w=1000, px_h=1000)),
        ],
        dedupe=False,
    )
    decision = negotiate_beat(
        item_id="s1",
        pool=pool,
        beat=beat,
        frame=frame(),
        salience=1.0,
        ends_page=True,
        slot="flow",
        landable=frozenset({("s1", 2)}),
    )
    assert decision is not None and decision.still.block_index == 2


def test_a_row_may_state_its_proportions_only_once_it_is_data() -> None:
    row = BeatFormRow(form_id="jut", min_aspect=0.85, max_aspect=1.4, ink=0.2)
    assert (row.min_aspect, row.max_aspect, row.ink) == (0.85, 1.4, 0.2)
