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

import json

from app.curated.contracts import renditions as table
from app.curated.contracts.blocks import Picture
from app.curated.contracts.common import Box
from app.curated.contracts.page_plan import PictureRendition as PrintedRendition
from app.curated.contracts.picture_facts import PictureCapacity, PictureRendition, facts_for
from app.curated.contracts.type_ground import frame_share, visible_share
from app.curated.facts.pictures import lead_picture, video_still
from app.curated.flow.pick_and_crop import score
from app.curated.flow.picture_width import (
    negotiated,
    offered,
    rendition_of,
    rendition_reasons,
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


def url_of(picture: Picture) -> str:
    """The address a picked form states: every form this file picks states one."""
    assert picture.url is not None
    return picture.url


def test_a_600_px_box_takes_the_640_px_form() -> None:
    """600 holds nowhere in 480, and 640 holds it: the smallest form that does (known answer)."""
    picked = smallest_that_holds(a_still(), (600, 338))
    assert url_of(picked).endswith("/sddefault.jpg")
    assert (picked.facts.capacity.px_w, picked.facts.capacity.px_h) == (640, 480)


def test_a_1000_px_box_takes_the_1280_px_form() -> None:
    picked = smallest_that_holds(a_still(), (1000, 563))
    assert url_of(picked).endswith("/maxresdefault.jpg")
    assert (picked.facts.capacity.px_w, picked.facts.capacity.px_h) == (1280, 720)


def test_a_400_px_box_takes_the_480_px_form_and_prints_its_content_box() -> None:
    """hqdefault is 480x360 with the 16:9 picture between two bands: the page prints 480x270."""
    picked = smallest_that_holds(a_still(), (400, 225))
    assert url_of(picked).endswith("/hqdefault.jpg")
    capacity = picked.facts.capacity
    assert (capacity.px_w, capacity.px_h) == (480, 360), "the file's own pixels are stated"
    assert frame_share(picked) == (0.0, 0.125, 1.0, 0.875), "the content's own box is the frame"
    assert capacity.bars == "letter"
    assert capacity.aspect_label == "16:9", "the drawn box is the content's shape, not 4:3"
    assert capacity.shape is not None and round(capacity.shape.aspect or 0, 4) == round(16 / 9, 4)
    # The reader's cover crop of the stated frame shows the content and no bar.
    window = visible_share(picked, Box(0, 0, 400, 225))
    assert window == (0.0, 0.125, 1.0, 0.875)
    px_w = capacity.px_w
    assert px_w is not None, "the file states its pixels"
    assert px_w / 400 <= 2.0, "the file holds the box, so the page spends no upscale"


def test_a_box_no_form_holds_takes_the_largest_and_states_the_spend() -> None:
    picked = smallest_that_holds(a_still(), (2000, 1125))
    assert url_of(picked).endswith("/maxresdefault.jpg")


def test_a_crop_needs_the_pixels_the_crop_prints_at() -> None:
    """D160: a 400 px box cut from a third of the still needs a 1 280 px file.

    The window is the shot the page prints (`visible_share`), in frame shares. 400 / 0.3125 is
    1 280, so the 480 px form that holds this box as a whole frame cannot hold this crop.
    """
    window = (0.34375, 0.0, 0.65625, 1.0)  # 0.3125 of the width, full height
    cropped = smallest_that_holds(a_still(), (400, 225), window)
    whole = smallest_that_holds(a_still(), (400, 225))
    assert url_of(cropped).endswith("/maxresdefault.jpg"), "the crop needs the 1 280 px form"
    assert url_of(whole).endswith("/hqdefault.jpg"), "the whole frame needs only 480 px"


def test_a_tall_box_chooses_by_the_crop_it_shows() -> None:
    """A 400 x 280 box on a 16:9 still shows 0.80 of the width: 400 / 0.80 > 480, so not hq."""
    still = a_still()
    window = visible_share(still, Box(0, 0, 400, 280))
    picked = smallest_that_holds(still, (400, 280), window)
    assert url_of(picked).endswith("/sddefault.jpg")


def test_the_box_is_solved_against_the_largest_form_offered() -> None:
    """A plate's box must not be capped by the form the payload happened to name (YT1)."""
    largest = offered(a_still())
    assert url_of(largest).endswith("/maxresdefault.jpg")
    assert largest.facts.capacity.px_w == 1280
    assert largest.facts.capacity.aspect_label == "16:9"


def test_a_picture_with_one_file_is_its_own_answer() -> None:
    """No ladder: the chooser changes nothing, and the plan states the one file it has.

    The statement is what lets a plate under the density say why it is: its own pixels are the
    `have`, the style's ask is the `need`.
    """
    only = a_still(renditions=())
    assert offered(only).url == only.url
    assert smallest_that_holds(only, (900, 500)).url == only.url
    stated = rendition_of(only, (900, 500))
    assert stated is not None and (stated.w_px, stated.h_px) == (320, 180)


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
    assert url_of(restated).endswith("/maxresdefault.jpg")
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
    assert url_of(picture).endswith("/mqdefault.jpg"), "the picture's own file is the smallest form"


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
    assert url_of(picture).endswith("/maxresdefault.jpg"), "a stated 16:9 still is kept as stated"
    assert [(one.w_px, one.h_px) for one in picture.facts.renditions] == [(480, 360), (1280, 720)]


#: A Substack CDN address: the transform chain states the width it serves (`w_1456`).
SUBSTACK = (
    "https://substackcdn.com/image/fetch/$s_!abc!,w_1456,c_limit,f_auto,q_auto:good,"
    "fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages"
    "%2Fx_2000x1000.png"
)
#: An AniList cover: the size is a token in the path (`/cover/medium/`).
ANILIST = "https://s4.anilist.co/file/anilistcdn/media/anime/cover/medium/bx1-abcdef.jpg"


def test_a_width_host_is_asked_for_exactly_what_the_page_prints() -> None:
    """D164: the host resamples, so the page asks for 364 px and no more (ADR-0121)."""
    sized = table.exact_sized(SUBSTACK, 364)
    assert sized is not None
    address, width = sized
    assert ",w_364," in address and width == 364
    assert address.endswith("x_2000x1000.png"), "the rest of the address is the source's own"


def test_a_width_request_stays_inside_the_rule_s_bounds() -> None:
    """A host's own floor and ceiling are the rule's row, not a number in Python (law 2)."""
    assert table.exact_sized(SUBSTACK, 10) == (SUBSTACK.replace(",w_1456,", ",w_120,"), 120)
    assert table.exact_sized(SUBSTACK, 9000) == (
        SUBSTACK.replace(",w_1456,", ",w_2900,"),
        2900,
    )
    assert table.exact_sized("https://example.test/a.jpg", 400) is None


def a_cover(px_w: int = 230, px_h: int = 326, url: str = ANILIST) -> Picture:
    """One AniList cover as the facts state it: 230x326 medium, with the ladder its host gives."""
    return Picture(
        kind="illustration",
        url=url,
        facts=facts_for(
            url=url,
            capacity=PictureCapacity(px_w=px_w, px_h=px_h, aspect_label="230:326"),
            renditions=table.forms_for(url),
        ),
    )


def test_a_host_s_ladder_is_the_data_s_and_the_facts_state_it() -> None:
    """A cover states both sizes its host publishes, from the table (not from a host's name)."""
    picture = lead_picture({"image": {"url": ANILIST, "width": 230, "height": 326}})
    assert picture is not None
    assert [(one.w_px, one.h_px) for one in picture.facts.renditions] == [
        (230, 326),
        (460, 651),
    ]
    assert picture.facts.renditions[1].url == ANILIST.replace("/cover/medium/", "/cover/large/")


def test_second_consumer_anilist_cover_takes_its_rendition_by_data() -> None:
    """The second consumer (law 3): today's Anime poster grows from 230 px at 1.55x to 460 px."""
    big = score(a_cover(), "entry.picture", (0, 0, 356, 505), 0.3, "left")
    small = score(a_cover(), "entry.picture", (0, 0, 174, 247), 0.3, "left")
    assert big.picture.url == ANILIST.replace("/cover/medium/", "/cover/large/")
    assert big.picture.facts.capacity.px_w == 460, "the poster's own pixels are the bigger file"
    assert small.picture.url == ANILIST, "a small cell keeps the small file"


def test_knob_a_host_rule_row_changes_the_chosen_file(tmp_path, monkeypatch) -> None:
    """Change one row of the table and the chosen file changes: the knob is the data (law 2/3)."""
    real = json.loads(table.TABLE.read_text())
    for rule in real["rules"]:
        if rule["id"] == "anilist-cover":
            rule["forms"] = [
                {"size": "medium", "w_px": 400, "h_px": 568},
                {"size": "large", "w_px": 800, "h_px": 1136},
            ]
    changed = tmp_path / "rendition_rules.json"
    changed.write_text(json.dumps(real))
    before = score(a_cover(), "entry.picture", (0, 0, 356, 505), 0.3, "left")
    monkeypatch.setattr(table, "TABLE", changed)
    after = score(a_cover(), "entry.picture", (0, 0, 356, 505), 0.3, "left")
    assert before.picture.url is not None and before.picture.url.endswith(
        "/cover/large/bx1-abcdef.jpg"
    )
    assert after.picture.url == ANILIST, "the board's medium now holds the cell"
    assert after.picture.facts.capacity.px_w == 400


def test_knob_the_density_row_asks_for_twice_the_box() -> None:
    """D187: the style's `picture_density` row decides the file, and 1x and 2x disagree.

    A 400 x 225 box holds at 480 px (hqdefault) at 1x and needs 800 at 2x, which only
    `maxresdefault` gives — the same box, the same picture, one style row apart.
    """
    one = smallest_that_holds(a_still(), (400, 225), density=1.0)
    two = smallest_that_holds(a_still(), (400, 225), density=2.0)
    assert url_of(one).endswith("/hqdefault.jpg")
    assert url_of(two).endswith("/maxresdefault.jpg")


def test_the_density_is_a_style_row_the_paper_reads() -> None:
    """The row is data: the magazine states 2.0, and a copy at 1.0 chooses a different file."""
    from app.curated.styles import load_style

    style = load_style()
    assert style.picture_density == 2.0, "design §13: twice the CSS pixel"
    lean = style.model_copy(update={"picture_density": 1.0})
    box = Box(0, 0, 400, 225)
    generous = negotiated(a_still(), box, density=style.picture_density)
    thrifty = negotiated(a_still(), box, density=lean.picture_density)
    assert url_of(generous).endswith("/maxresdefault.jpg")
    assert url_of(thrifty).endswith("/hqdefault.jpg")


def test_a_host_below_the_density_states_the_shortfall() -> None:
    """A host with nothing at 2x prints its largest and says so, never an unstated upscale."""
    picked = smallest_that_holds(a_still(), (1000, 563), density=2.0)
    assert url_of(picked).endswith("/maxresdefault.jpg"), "the largest the host offers"
    stated = rendition_of(picked, (1000, 563))
    assert stated is not None
    reason = rendition_reasons(picked, stated, (2000, 1126), 2.0)[0]
    assert reason.code == "art.rendition.below_density"
    assert reason.params["have"] == "1280x720"
    assert reason.params["need"] == "2000x1126"
    assert reason.params["density"] == 2.0
    # A file that does hold the ask states the plain choice, no shortfall.
    tight = rendition_of(smallest_that_holds(a_still(), (300, 169), density=2.0), (300, 169))
    assert tight is not None
    assert rendition_reasons(a_still(), tight, (300, 169), 2.0)[0].code == "art.rendition"


def test_a_recorded_404_falls_back_to_the_next_size_and_states_it() -> None:
    """Step 3 / D187: a form the host answered nothing for is not offered, and the why is stated.

    The probe (`services/picture_sizes._larger_forms`) records the forms whose header read stated
    no size in `image.forms_absent`; the facts drop them, so a 600 px box that would have taken
    `sddefault` takes `maxresdefault` instead and the plan says which form fell out and why.
    """
    payload = {
        "image": {
            "url": "https://i2.ytimg.com/vi/abc/hqdefault.jpg",
            "width": 480,
            "height": 360,
            "forms_absent": ["https://i2.ytimg.com/vi/abc/sddefault.jpg"],
        }
    }
    picture = video_still(payload, {"id": "abc"})
    assert picture is not None
    offered_at = [one.url.rsplit("/", 1)[-1] for one in picture.facts.renditions]
    assert "sddefault.jpg" not in offered_at, "a form that answered nothing is not offered"
    assert picture.facts.absent, "the facts keep what fell out, so the page can say why"
    picked = smallest_that_holds(picture, (600, 338), density=1.0)
    assert url_of(picked).endswith("/maxresdefault.jpg"), "the next size that holds the box"
    stated = rendition_of(picked, (600, 338))
    assert stated is not None
    reasons = rendition_reasons(picked, stated, (600, 338), 1.0)
    fallback = [one for one in reasons if one.code == "art.rendition.fallback"]
    assert fallback, f"a fallback states itself: {[one.code for one in reasons]}"
    assert fallback[0].params["from"] == "sddefault.jpg"
    assert fallback[0].params["to"] == "maxresdefault.jpg"
    assert fallback[0].params["status"] == "404"


def test_second_consumer_an_anilist_poster_reads_the_density_row() -> None:
    """D187's second consumer: the SAME density row, read by a second host, with data only.

    YouTube's still and an AniList cover share one style row and one rule table. At 2x the 174 px
    phone cell takes the 460 px cover (the largest AniList publishes), and at 1x the same cell
    keeps the 230 px one — the host row and the density row, no engine line per host.
    """
    cell = Box(0, 0, 174, 246)
    generous = negotiated(a_cover(), cell, density=2.0)
    thrifty = negotiated(a_cover(), cell, density=1.0)
    assert generous.url == ANILIST.replace("/cover/medium/", "/cover/large/")
    assert thrifty.url == ANILIST, "1x keeps the small file the cell can hold"
    stated = rendition_of(generous, (174, 246))
    assert stated is not None
    reasons = rendition_reasons(generous, stated, (348, 492), 2.0)
    assert reasons[0].code == "art.rendition", "the 460 px cover holds a 174 px cell at 2x"
    assert reasons[0].params["rule"] == "anilist-cover"
