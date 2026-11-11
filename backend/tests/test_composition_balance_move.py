"""DK0280: a page a balance move rebuilds is rebuilt whole.

`paginate()`'s last rule moves the previous page's last block onto a thin last page. It used to
rebuild both pages from `blocks`, `used_px`, `reason` and `shrunk` alone, so a page carrying a
device or a plate kept the charge (`used_px`) and lost the record: the repeat and the picture row
vanished from the page that still paid for them, and never arrived at the page that now prints the
block they belong to. The rule these tests hold is the split's rule — **a page that is rebuilt is
rebuilt whole**: every row follows the block it names, and the charge is what the rows cost.
"""

from __future__ import annotations

from app.composition.intent.geometry import A4
from app.composition.intent.pagination import Item, paginate

# The page the move rebuilds carries a paragraph, a picture and a pull quote; the thin last page
# carries one line. The picture's declared box (300) is deliberately not its measured row height
# (120): the charge must follow the box the paginator declared, not the estimate it arrived with.
TEXT_PX = 450.0
PICTURE_ROW_PX = 120.0
PICTURE_BOX_PX = 300.0
ASPECT = 1.5
REPEAT_PX = 40.0
THIN_PX = 30.0
#: A device no page has room for beside its block: the neighbour the retry must not place.
TALL_REPEAT_PX = 500.0


def items() -> list[Item]:
    """Four blocks and one device: the second page is full, the third holds one line.

    The device carries the id of the block it repeats, as `_with_devices` appends it (`Item(block,
    "device", height, device=name)`), so a page states the source of its repeat.
    """
    return [
        Item(0, "paragraph", A4.capacity(1) - 18.0, lines=20),
        Item(1, "paragraph", TEXT_PX, lines=16),
        Item(2, "image", PICTURE_ROW_PX, picture_px=PICTURE_BOX_PX, aspect=ASPECT),
        Item(2, "device", REPEAT_PX, device="pull_quote"),
        Item(3, "paragraph", THIN_PX, lines=1),
    ]


def charge(page, by_block: dict[int, Item]) -> float:
    """What a page's own records cost, read from the page and not from `used_px`.

    One rule, asked of the finished artifact: a block costs the box its picture row declares, or
    its own height when it has none, and a repeat costs the height it carries.
    """
    boxes = {block: height for block, height, _width in page.pictures}
    return sum(boxes.get(block, by_block[block].height) for block in page.blocks) + sum(
        px for _name, px in page.repeats
    )


def test_a_balance_move_moves_the_picture_and_the_quote_with_their_block():
    """The defect: page 2 kept the repeat's and the plate's charge and lost their records."""
    fit = paginate(items(), A4, max_pages=10)
    assert [page.blocks for page in fit.pages] == [(0,), (1,), (2, 3)], fit.pages
    assert fit.pages[1].reason.code == "break.balanced", "the move under test did not fire"
    assert fit.pages[2].reason.code == "break.balanced", "the move under test did not fire"

    kept, receiving = fit.pages[1], fit.pages[2]
    # The page that lost the block keeps no row and no charge for it.
    assert kept.pictures == (), f"page 2 still claims a picture: {kept.pictures}"
    assert kept.repeats == (), f"page 2 still claims a repeat: {kept.repeats}"
    assert kept.repeats_from == (), f"page 2 still states a repeat's source: {kept.repeats_from}"
    assert kept.used_px == TEXT_PX, f"page 2 is charged {kept.used_px} for {kept.blocks}"
    # The page that gained the block gains its picture row and the repeat that repeats it.
    assert receiving.pictures == ((2, PICTURE_BOX_PX, PICTURE_BOX_PX * ASPECT),), (
        f"page 3 does not state the picture it prints: {receiving.pictures}"
    )
    assert receiving.repeats == (("pull_quote", REPEAT_PX),)
    assert receiving.repeats_from == (2,), "the repeat must state the block it repeats"
    assert receiving.used_px == PICTURE_BOX_PX + THIN_PX + REPEAT_PX, (
        f"page 3 is charged {receiving.used_px} for {receiving.blocks}"
    )


def test_each_rebuilt_page_is_charged_for_exactly_what_it_states():
    """The invariant behind the case: a page's charge and its records are the same number."""
    fit = paginate(items(), A4, max_pages=10)
    by_block = {item.block: item for item in items()}
    kept, receiving = fit.pages[1], fit.pages[2]

    assert kept.used_px == charge(kept, by_block)
    assert receiving.used_px == charge(receiving, by_block), (
        f"page 3 states {receiving.blocks} with {receiving.pictures} and {receiving.repeats} "
        f"but is charged {receiving.used_px}, not {charge(receiving, by_block)}"
    )
    printed = [name for page in (kept, receiving) for name, _px in page.repeats]
    assert printed == ["pull_quote"], f"the repeat prints {len(printed)} times: {printed}"
    sources = [row for page in (kept, receiving) for row in page.repeats_from]
    assert sources == [2], "the repeat states one source, on the page that holds it"


def test_a_repeat_that_does_not_fit_beside_its_block_is_withheld_and_says_by_how_much():
    """The neighbour: the retry places a repeat, it does not promise one.

    A device too tall for the room beside its block is still withheld after the move, with the
    room it needed and the room it was offered — and here the offered room is a real shortfall
    (150.7px for a 500px device), not the seven tenths of a pixel the reproduction was refused
    for, which is what makes the two cases different findings (TASK-DK0337).
    """
    tall = [
        Item(0, "paragraph", A4.capacity(1) - 18.0, lines=20),
        Item(1, "paragraph", 300.0, lines=16),
        Item(2, "image", PICTURE_ROW_PX, picture_px=PICTURE_BOX_PX, aspect=ASPECT),
        Item(2, "device", TALL_REPEAT_PX, device="pull_quote"),
        Item(3, "paragraph", 200.0, lines=1),
    ]
    fit = paginate(tall, A4, max_pages=10)
    assert [page.blocks for page in fit.pages] == [(0,), (1,), (2, 3)], fit.pages
    printed = [name for page in fit.pages for name, _px in page.repeats]
    assert printed == [], f"a 500px repeat cannot fit 250px of room: {printed}"
    refusals = [row.params for row in fit.findings if row.code == "device.withheld-for-space"]
    assert len(refusals) == 1, refusals
    assert refusals[0]["block"] == 2 and refusals[0]["page"] == 2, refusals
    assert refusals[0]["needed_px"] == TALL_REPEAT_PX
    assert refusals[0]["room_px"] == 150.7, (
        f"the refusal states the room it lacked, not a rounding: {refusals[0]['room_px']}"
    )
