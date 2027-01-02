"""The in-body picture facts a photo essay reads (`docs/picture-facts.md`).

The falsifier: a story body with four figures — a copy of the lead, a tracking pixel, a captioned
picture with a credit, and a captioned picture without one — states exactly two in-body pictures,
the two reasons it does not print the others, and each caption's credit. The record is a reading of
the picture's own facts, so the frame, the subjects and the measured pixels arrive with it.
"""

from __future__ import annotations

from app.curated.facts.body import cleaned
from app.curated.facts.body_pictures import essay_pictures, rung_of
from app.curated.facts.pictures import sized
from app.curated.styles import load_style
from thedailytea_sdk.blocks import html_to_blocks

LEAD = "https://cdn.example.test/photos/tehran-320x214.jpg"

#: Four figures: a new photograph with a credit, a tracking pixel, a copy of the lead, and a new
#: photograph with no credit. The first and last are the two the essay may print.
BODY = """
<p>The city woke to sirens.</p>
<figure><img src="https://cdn.example.test/photos/enghelab-1200x800.jpg" width="1200" height="800">
<figcaption>Protesters gather on Enghelab Street. Photo: AP</figcaption></figure>
<figure><img src="https://analytics.example.test/collect?tr=pixel" width="1" height="1"></figure>
<figure><img src="https://cdn.example.test/photos/tehran-1152x648.jpg" width="1200" height="800">
<figcaption>The same frame, larger.</figcaption></figure>
<figure><img src="https://cdn.example.test/photos/market.jpg" width="900" height="600">
<figcaption>A closed market in Tehran.</figcaption></figure>
"""


def _story():
    body = cleaned(html_to_blocks(BODY), lead=LEAD)
    return body, essay_pictures(body.blocks, sized(url=LEAD, width=320, height=214))


def test_a_figure_keeps_its_caption_beside_its_picture() -> None:
    body, _ = _story()
    assert [block.kind for block in body.blocks] == ["paragraph", "image", "image"]
    assert body.blocks[1].caption == "Protesters gather on Enghelab Street. Photo: AP"


def test_exactly_two_in_body_pictures_with_the_right_caption_and_credit() -> None:
    _, pictures = _story()
    assert [one.position for one in pictures] == [1, 2]
    assert [one.caption for one in pictures] == [
        "Protesters gather on Enghelab Street.",
        "A closed market in Tehran.",
    ]
    assert [one.credit for one in pictures] == ["AP", None]


def test_the_copy_of_the_lead_and_the_pixel_state_why_they_do_not_print() -> None:
    body, _ = _story()
    assert body.edits == (
        ("beacon", "https://analytics.example.test/collect?tr=pixel"),
        ("duplicate_picture", "https://cdn.example.test/photos/tehran-1152x648.jpg"),
    )


def test_a_credit_alone_is_a_credit_and_no_caption() -> None:
    body = cleaned(
        html_to_blocks(
            '<figure><img src="https://cdn.example.test/photos/a.jpg" width="800" height="600">'
            "<figcaption>Photograph: Getty Images</figcaption></figure>"
        )
    )
    [picture] = essay_pictures(body.blocks)
    assert picture.caption is None
    assert picture.credit == "Getty Images"


def test_a_copyright_mark_states_the_credit() -> None:
    body = cleaned(
        html_to_blocks(
            '<figure><img src="https://cdn.example.test/photos/a.jpg" width="800" height="600">'
            "<figcaption>A street at dawn. \u00a9 2026 Reuters</figcaption></figure>"
        )
    )
    [picture] = essay_pictures(body.blocks)
    assert picture.caption == "A street at dawn."
    assert picture.credit == "2026 Reuters"


def test_a_caption_and_its_cite_with_no_figure_belong_to_the_picture_above() -> None:
    """theverge.com writes the figcaption and its credit as siblings, with no figure element."""
    body = cleaned(
        html_to_blocks(
            '<div><img src="https://cdn.example.test/photos/ground-stop.jpg" '
            'width="2400" height="1600"></div></div>'
            '<div class="caption"><figcaption>Flight statuses change at San Diego. </figcaption> '
            "<cite>| Photo: Luke Johnson / The San Diego Union-Tribune</cite></div>"
        )
    )
    assert [block.kind for block in body.blocks] == ["image"]
    [picture] = essay_pictures(body.blocks)
    assert picture.caption == "Flight statuses change at San Diego."
    assert picture.credit == "Luke Johnson / The San Diego Union-Tribune"


def test_a_body_picture_keeps_the_facts_the_decode_measured() -> None:
    """Measured like a lead: the frame, the subject and the decoded pixels arrive with it."""
    measured = {
        "kind": "image",
        "url": "https://cdn.example.test/photos/still.jpg",
        "width": 640,
        "height": 480,
        "picture_facts": {
            "capacity": {
                "px_w": 640,
                "px_h": 480,
                "frame": [0.0, 0.125, 1.0, 0.875],
                "px_source": "decoded",
                "shape": None,
            },
            "affordance": {"usable_work_art": True, "refusal": None, "measured": True},
        },
    }
    body = cleaned([{"kind": "paragraph", "text": "Copy."}, measured])
    [picture] = essay_pictures(body.blocks)
    capacity = picture.picture.facts.capacity
    assert capacity.frame == (0.0, 0.125, 1.0, 0.875)
    assert capacity.px_source == "decoded"


def test_the_rung_reads_the_content_pixels_not_the_files_edges() -> None:
    """A 16:9 file holding a 640x360 picture earns the column figure, never the half page."""
    floors = load_style().picture_floors
    assert floors is not None
    letterboxed = sized(
        url="https://cdn.example.test/photos/still.jpg",
        width=640,
        height=480,
        frame=(0.0, 0.125, 1.0, 0.875),
    )
    assert letterboxed is not None
    column = rung_of(letterboxed, floors)
    assert column is not None and column.rung == "column_figure"
    page = sized(url="https://cdn.example.test/photos/page.jpg", width=1200, height=800)
    assert page is not None
    half = rung_of(page, floors)
    assert half is not None and half.rung == "half_page"
    tiny = sized(url="https://cdn.example.test/photos/tiny.jpg", width=200, height=100)
    assert tiny is not None and rung_of(tiny, floors) is None


# --- a figure's words print beside the picture, never again in the text -----------------
#
# The page writes the caption twice: once in the figure (the harvest keeps it on the
# picture) and once as a paragraph of its own, with the credit welded on (the Ars Mercedes
# page: "The main instrument display ... hands-free mode. Credit: Jonathan Gitlin"). The
# paper prints the caption under the picture and the paragraph is gone, with its reason.

CAPTION = (
    "The main instrument display gives you a good idea of what the car perceives around it. "
    "Note the green wheel icon in the top right\u2014the As on either side mean hands-free mode."
)


def test_a_figure_caption_is_not_printed_again_as_a_paragraph() -> None:
    body = cleaned(
        html_to_blocks(
            f'<figure><img src="https://cdn.example.test/mercedes.jpg" width="1600" height="1000">'
            f"<figcaption>{CAPTION} Credit: Jonathan Gitlin</figcaption></figure>"
            f"<p>{CAPTION} Credit: Jonathan Gitlin</p>"
        )
    )
    assert [block.kind for block in body.blocks] == ["image"]
    (record,) = essay_pictures(body.blocks)
    assert (record.caption, record.credit) == (CAPTION, "Jonathan Gitlin")
    assert ("chrome", f"{CAPTION} Credit: Jonathan Gitlin") in body.edits


def test_a_paragraph_that_opens_with_the_caption_keeps_its_own_sentence() -> None:
    """A sentence welded behind the repeated caption is the writer's, and it stays."""
    body = cleaned(
        html_to_blocks(
            f'<figure><img src="https://cdn.example.test/mercedes.jpg" width="1600" height="1000">'
            f"<figcaption>{CAPTION} Credit: Jonathan Gitlin</figcaption></figure>"
            f"<p>{CAPTION} Credit: Jonathan Gitlin The system is a joy on surface streets.</p>"
        )
    )
    assert [block.kind for block in body.blocks] == ["image", "paragraph"]
    assert body.blocks[1].text == "The system is a joy on surface streets."


# --- the lead picture states its own words (GAP 10) -------------------------------------
#
# The News study's opener printed the day's biggest photograph with no cutline and no
# credit: the lead record carried neither, and every stored body predates the harvest. The
# page states both in the figure under the headline, so the card keeps them.

LEAD_HTML = """
<figure><img src="https://cdn.example.test/vulcan-3970x2778.jpg" width="3970" height="2778">
<figcaption>A Vulcan rocket lifts off from Cape Canaveral.
Credit: United Launch Alliance</figcaption>
</figure>
<p>The launch failed after 40 satellites were lost.</p>
"""


def test_the_lead_picture_states_the_caption_and_credit_the_page_prints() -> None:
    from app.curated.facts.pictures import lead_picture
    from thedailytea_sdk.feedparse import _image_card

    card = _image_card(html_to_blocks(LEAD_HTML))
    assert card is not None
    assert card.get("caption") == (
        "A Vulcan rocket lifts off from Cape Canaveral. Credit: United Launch Alliance"
    )
    lead = lead_picture({"image": card})
    assert lead is not None
    assert (lead.caption, lead.credit, lead.credit_label) == (
        "A Vulcan rocket lifts off from Cape Canaveral.",
        "United Launch Alliance",
        "credit",
    )


def test_an_alt_is_not_a_credit() -> None:
    """The og:image alt says what the picture is; it never states who made it."""
    from app.curated.facts.pictures import lead_picture

    lead = lead_picture(
        {"image": {"url": "https://cdn.example.test/a.jpg", "alt": "Photo: Getty Images"}}
    )
    assert lead is not None
    assert lead.caption is None
    assert lead.credit is None


def test_a_lead_with_no_stated_words_states_none() -> None:
    """Negative control: no cutline states no caption, and nothing is invented."""
    from app.curated.facts.pictures import lead_picture

    lead = lead_picture({"image": {"url": "https://cdn.example.test/a.jpg", "alt": ""}})
    assert lead is not None
    assert (lead.caption, lead.credit, lead.credit_label) == (None, None, None)


def test_a_caption_printed_twice_belongs_to_the_picture_above_it() -> None:
    """A stored body keeps no figcaption: the caption is the paragraph, its words set twice."""
    from app.curated.facts.body import cleaned as build_body

    body = build_body(
        [
            {
                "kind": "image",
                "url": "https://cdn.example.test/mb-adas.jpg",
                "width": 1600,
                "height": 1000,
            },
            {
                "kind": "paragraph",
                "text": (
                    "The main instrument display shows what the car perceives. "
                    "Credit: Jonathan Gitlin The main instrument display shows what the car "
                    "perceives. Credit: Jonathan Gitlin"
                ),
            },
            {"kind": "paragraph", "text": "The driving behavior was cautious."},
        ]
    )
    assert [block.kind for block in body.blocks] == ["image", "paragraph"]
    (record,) = essay_pictures(body.blocks)
    assert record.caption == "The main instrument display shows what the car perceives."
    assert record.credit == "Jonathan Gitlin"
    assert (
        "chrome",
        (
            "The main instrument display shows what the car perceives. Credit: Jonathan Gitlin "
            "The main instrument display shows what the car perceives. Credit: Jonathan Gitlin"
        ),
    ) in body.edits


def test_a_doubled_caption_with_no_picture_above_it_prints_no_twice() -> None:
    """Negative control for the picture: the words go, and nothing is invented as prose."""
    from app.curated.facts.body import cleaned as build_body

    body = build_body(
        [
            {"kind": "paragraph", "text": "The deck of the story."},
            {
                "kind": "paragraph",
                "text": (
                    "A launch at dawn over the cape. Credit: ULA A launch at dawn over the "
                    "cape. Credit: ULA"
                ),
            },
        ]
    )
    assert [block.text for block in body.blocks] == ["The deck of the story."]
