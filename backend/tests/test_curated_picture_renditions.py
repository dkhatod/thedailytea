"""A picture states its renditions, and the flow prints the smallest one that holds the box.

ADR-0116 amendment 01 (D148, YT1). The known answer first: one picture offered at four sizes,
and a box that only one of them can hold. The four are YouTube's documented still forms, because
that is the source that made the gap visible: a paper gave a plate 600 px and the plate printed
the 320 px form, so the still was either soft or small and no fact said which.

The three questions this file is the falsifier for:

1. **the chooser**: 600 px -> `sddefault` (640), 1000 px -> `maxresdefault` (1280), 400 px ->
   `hqdefault` (480); a frame too small for every form takes the largest.
2. **the letterbox**: a chosen 4:3 form prints its content box, never its bars — the picture's
   `frame` is the content, the drawn aspect is the content's, and the scale stays under 1.0.
3. **the source**: YouTube's still states all four forms (a payload's own list wins), and a
   picture with no ladder states no rendition on the plan.
"""

from __future__ import annotations

from app.curated.contracts.blocks import Picture
from app.curated.contracts.common import Box
from app.curated.contracts.page_plan import PictureRendition as PrintedRendition
from app.curated.contracts.picture_facts import PictureCapacity, PictureRendition, facts_for
from app.curated.contracts.type_ground import frame_share, visible_share
from app.curated.facts.pictures import video_still
from app.curated.flow.picture_width import (
    offered,
    rendition_of,
    smallest_that_holds,
    stated_at,
)

#: The four forms YouTube documents, smallest first, with the boxes the 4:3 ones carry.
FORMS: tuple[PictureRendition, ...] = (
    PictureRendition(url="https://i.ytimg.com/vi/abc/mqdefault.jpg", w_px=320, h_px=180),
    PictureRendition(
        url="https://i.ytimg.com/vi/abc/hqdefault.jpg",
        w_px=480,
        h_px=360,
        content_box=(0.0, 0.125, 1.0, 0.875),
    ),
    PictureRendition(
        url="https://i.ytimg.com/vi/abc/sddefault.jpg",
        w_px=640,
        h_px=480,
        content_box=(0.0, 0.125, 1.0, 0.875),
    ),
    PictureRendition(url="https://i.ytimg.com/vi/abc/maxresdefault.jpg", w_px=1280, h_px=720),
)


def a_still(renditions: tuple[PictureRendition, ...] = FORMS) -> Picture:
    """One video still, holding the smallest form it is offered at (what the facts state)."""
    return Picture(
        kind="video still",
        url=renditions[0].url if renditions else "https://i.ytimg.com/vi/abc/mqdefault.jpg",
        facts=facts_for(
            url=renditions[0].url if renditions else None,
            capacity=PictureCapacity(px_w=320, px_h=180, aspect_label="16:9"),
            renditions=renditions,
        ),
    )


def test_a_600_px_box_takes_the_640_px_form() -> None:
    """600 holds nowhere in 480, and 640 holds it: the smallest form that does (known answer)."""
    picked = smallest_that_holds(a_still(), (600, 338))
    assert picked.url.endswith("/sddefault.jpg")
    assert (picked.facts.capacity.px_w, picked.facts.capacity.px_h) == (640, 480)


def test_a_1000_px_box_takes_the_1280_px_form() -> None:
    picked = smallest_that_holds(a_still(), (1000, 563))
    assert picked.url.endswith("/maxresdefault.jpg")
    assert (picked.facts.capacity.px_w, picked.facts.capacity.px_h) == (1280, 720)


def test_a_400_px_box_takes_the_480_px_form_and_prints_its_content_box() -> None:
    """hqdefault is 480x360 with the 16:9 picture between two bands: the page prints 480x270."""
    picked = smallest_that_holds(a_still(), (400, 225))
    assert picked.url.endswith("/hqdefault.jpg")
    capacity = picked.facts.capacity
    assert (capacity.px_w, capacity.px_h) == (480, 360), "the file's own pixels are stated"
    assert frame_share(picked) == (0.0, 0.125, 1.0, 0.875), "the content's own box is the frame"
    assert capacity.bars == "letter"
    assert capacity.aspect_label == "16:9", "the drawn box is the content's shape, not 4:3"
    assert capacity.shape is not None and round(capacity.shape.aspect or 0, 4) == round(16 / 9, 4)
    # The reader's cover crop of the stated frame shows the content and no bar.
    window = visible_share(picked, Box(0, 0, 400, 225))
    assert window == (0.0, 0.125, 1.0, 0.875)
    assert capacity.px_w / 400 <= 2.0, "the file holds the box, so the page spends no upscale"


def test_a_box_no_form_holds_takes_the_largest_and_states_the_spend() -> None:
    picked = smallest_that_holds(a_still(), (2000, 1125))
    assert picked.url.endswith("/maxresdefault.jpg")


def test_a_crop_needs_the_pixels_the_crop_prints_at() -> None:
    """D160: a 400 px box cut from a third of the still needs a 1 280 px file.

    The window is the shot the page prints (`visible_share`), in frame shares. 400 / 0.3125 is
    1 280, so the 480 px form that holds this box as a whole frame cannot hold this crop.
    """
    window = (0.34375, 0.0, 0.65625, 1.0)  # 0.3125 of the width, full height
    cropped = smallest_that_holds(a_still(), (400, 225), window)
    whole = smallest_that_holds(a_still(), (400, 225))
    assert cropped.url.endswith("/maxresdefault.jpg"), "the crop needs the 1 280 px form"
    assert whole.url.endswith("/hqdefault.jpg"), "the whole frame needs only 480 px"


def test_a_tall_box_chooses_by_the_crop_it_shows() -> None:
    """A 400 x 280 box on a 16:9 still shows 0.80 of the width: 400 / 0.80 > 480, so not hq."""
    still = a_still()
    window = visible_share(still, Box(0, 0, 400, 280))
    picked = smallest_that_holds(still, (400, 280), window)
    assert picked.url.endswith("/sddefault.jpg")


def test_the_box_is_solved_against_the_largest_form_offered() -> None:
    """A plate's box must not be capped by the form the payload happened to name (YT1)."""
    largest = offered(a_still())
    assert largest.url.endswith("/maxresdefault.jpg")
    assert largest.facts.capacity.px_w == 1280
    assert largest.facts.capacity.aspect_label == "16:9"


def test_a_picture_with_one_file_is_its_own_answer() -> None:
    """No ladder: the chooser changes nothing, and the plan states no rendition."""
    only = a_still(renditions=())
    assert offered(only).url == only.url
    assert smallest_that_holds(only, (900, 500)).url == only.url
    assert rendition_of(only, (900, 500)) is None


def test_the_plan_states_the_form_and_the_box_it_holds() -> None:
    picked = smallest_that_holds(a_still(), (600, 338))
    assert rendition_of(picked, (600, 338)) == PrintedRendition(
        w_px=640,
        h_px=480,
        box_px=(600, 338),
        content_box=(0.0, 0.125, 1.0, 0.875),
    )


def test_restating_one_form_keeps_the_facts_and_changes_the_file() -> None:
    still = a_still()
    restated = stated_at(still, FORMS[3])
    assert restated.url.endswith("/maxresdefault.jpg")
    assert restated.facts.capacity.px_w == 1280
    assert restated.facts.renditions == still.facts.renditions, "the ladder survives the choice"


def test_a_youtube_still_states_the_four_documented_forms() -> None:
    """The feed path: one stated size, four forms at the video id it names."""
    payload = {
        "image": {
            "url": "https://i2.ytimg.com/vi/abc/hqdefault.jpg",
            "width": 480,
            "height": 360,
        }
    }
    picture = video_still(payload, {"id": "abc"})
    assert picture is not None
    forms = [(one.w_px, one.h_px) for one in picture.facts.renditions]
    assert forms == [(320, 180), (480, 360), (640, 480), (1280, 720)]
    assert [one.url.rsplit("/", 1)[-1] for one in picture.facts.renditions] == [
        "mqdefault.jpg",
        "hqdefault.jpg",
        "sddefault.jpg",
        "maxresdefault.jpg",
    ]
    assert picture.facts.renditions[1].content_box == (0.0, 0.125, 1.0, 0.875)
    assert picture.url.endswith("/mqdefault.jpg"), "the picture's own file is the smallest form"


def test_a_stated_list_of_sizes_wins_over_the_documented_forms() -> None:
    """The API path: the source's own list, with the pixels it states for each."""
    payload = {
        "image": {
            "url": "https://i.ytimg.com/vi/abc/maxresdefault.jpg",
            "width": 1280,
            "height": 720,
            "renditions": [
                {
                    "url": "https://i.ytimg.com/vi/abc/hqdefault.jpg",
                    "w_px": 480,
                    "h_px": 360,
                    "content_box": [0.0, 0.125, 1.0, 0.875],
                },
                {"url": "https://i.ytimg.com/vi/abc/maxresdefault.jpg", "w_px": 1280, "h_px": 720},
            ],
        }
    }
    picture = video_still(payload, {"id": "abc"})
    assert picture is not None
    assert picture.url.endswith("/maxresdefault.jpg"), "a stated 16:9 still is kept as stated"
    assert [(one.w_px, one.h_px) for one in picture.facts.renditions] == [(480, 360), (1280, 720)]
