"""One picture is one address across its host's width forms, and a plate fits its picture."""

from __future__ import annotations

from app.curated.contracts.common import Box
from app.curated.contracts.facts import BodyBlock
from app.curated.contracts.picture_facts import src_key
from app.curated.contracts.plates import printed_picture
from app.curated.facts.body import cleaned
from app.curated.facts.pictures import same_photograph, sized
from app.curated.flow.book import compose, cuts_for
from app.curated.flow.exhibit import Exhibit, plate
from app.curated.flow.picture_frame import MAT_PAD_PX
from app.curated.flow.picture_width import aspect_of, negotiated
from app.curated.styles import load_style

STYLE = load_style("magazine")

STATED = (
    "https://substackcdn.com/image/fetch/$s_!{token}!,w_{width},c_limit,f_auto,q_auto:good,"
    "fl_progressive:steep/https%3A%2F%2Fcdn.example.test%2Fpublic%2Fimages%2F{name}.jpeg"
)


def cdn(token: str, width: int, name: str = "photo-one_2560x1440") -> str:
    return STATED.format(token=token, width=width, name=name)


def ratio(label: str) -> float:
    wide, _, tall = label.partition(":")
    return float(wide) / float(tall)


def pillar_picture(signature: str = "TOK1", width: int = 1456):
    box = (0.094, 0.013, 0.844, 0.969)
    picture = sized(
        url=cdn(signature, width),
        width=1456,
        height=701,
        frame=(0.154, 0.0, 0.846, 1.0),
        bars="pillar",
        ink=0.454,
        flat=0.39,
        edge=0.17,
        subject={
            "box": box,
            "coverage": 0.596,
            "source": "subject.mask.u2netp",
            "figures": [{"box": box, "coverage": 0.594}],
            "count": 1,
        },
    )
    assert picture is not None
    return picture


def test_substack_width_forms_are_one_picture_identity() -> None:
    wide, narrow = cdn("TOK1", 1600), cdn("TOK1", 592)
    assert src_key(wide) == src_key(narrow)
    assert same_photograph(wide, narrow) is True
    assert src_key(wide) != src_key(cdn("TOK2", 1600))


def test_cleaned_drops_a_lead_copy_at_another_cdn_width() -> None:
    body = cleaned(
        [
            {"kind": "image", "url": cdn("TOK1", 1456)},
            {"kind": "paragraph", "text": "The article keeps its own words here."},
        ],
        lead=cdn("TOK1", 1600),
    )
    assert [block.kind for block in body.blocks] == ["paragraph"]
    assert [(kind, text) for kind, text in body.edits] == [("duplicate_picture", cdn("TOK1", 1456))]


def test_printed_picture_resolves_a_width_rewritten_body_picture() -> None:
    lead = pillar_picture("TOK1")
    detail = sized(url=cdn("TOK2", 1456, "photo-two_1815x2219"), width=1456, height=1780)
    assert detail is not None
    assert printed_picture(cdn("TOK2", 297, "photo-two_1815x2219"), lead, (detail,)) is detail
    assert printed_picture(cdn("TOK9", 297, "other_1815x2219"), lead, (detail,)) is None


def test_printed_picture_resolves_a_forms_ladder_rendition_to_its_record() -> None:
    lead = sized(url="https://i.ytimg.com/vi/abc/maxresdefault.jpg", width=1280, height=720)
    assert lead is not None
    chosen = negotiated(lead, Box(0, 0, 300, 169), density=2)
    assert chosen.url != lead.url
    assert printed_picture(chosen.url, lead, ()) is lead
    detail = sized(url="https://assets.anilist.co/cover/large/bx1.png", width=460, height=650)
    assert detail is not None
    assert (
        printed_picture("https://assets.anilist.co/cover/medium/bx1.png", None, (detail,)) is detail
    )


def test_aspect_of_uses_the_measured_content_box_not_the_file_edges() -> None:
    picture = pillar_picture()
    assert picture.facts.capacity.frame == (0.154, 0.0, 0.846, 1.0)
    assert abs(ratio(aspect_of(STYLE, picture)) - (1456 * 0.692) / 701) < 0.02


def test_plate_mat_pads_a_whole_measured_picture_by_the_mat_pad_only() -> None:
    picture = pillar_picture()
    first = sized(url=cdn("TOK2", 1456, "photo-two_1815x2219"), width=1456, height=1780)
    second = sized(url=cdn("TOK3", 1456, "photo-three_2017x4404"), width=1456, height=3179)
    assert first is not None and second is not None
    exhibit = Exhibit("story", ("i1", "i2", "i3"), (picture, first, second))
    parts, _height = plate(STYLE, cuts_for(STYLE), exhibit, 646, top_px=0)
    pictures = [part for part in parts if part.type == "picture"]
    mats = [part for part in parts if part.tone == "mat"]
    assert len(pictures) == 3
    assert len(mats) == 1
    anchor = pictures[0]
    assert mats[0].w_px == 422
    assert anchor.x_px == mats[0].x_px + MAT_PAD_PX
    assert anchor.y_px == mats[0].y_px + MAT_PAD_PX
    assert abs(anchor.w_px - (mats[0].w_px - 2 * MAT_PAD_PX)) <= 1
    assert abs(mats[0].height_px - (anchor.height_px + 2 * MAT_PAD_PX)) <= 1


def paragraph(text: str) -> BodyBlock:
    return BodyBlock(kind="paragraph", text=text, words=len(text.split()))


def image_block(picture) -> BodyBlock:
    return BodyBlock(kind="image", picture=picture)


def article_plan(feature_index: int = 1):
    from tests.curated_fixture import EDITIONS, load_editions, load_facts

    plan = next(one for one in load_editions() if one.edition_id == EDITIONS["reading"])
    feature = next(one for one in plan.features if one.item_id != plan.lead and one.mode == "full")
    feature = feature.model_copy(
        update={
            "cut": None,
            "pull": None,
            "quotes": None,
            "reasons": [one for one in feature.reasons if one.code != "art.long_read"],
        }
    )
    features = [feature if one.item_id == feature.item_id else one for one in plan.features]
    plan = plan.model_copy(update={"features": features})
    return plan, feature.item_id, dict(load_facts())


def picture_primitives(plan, item_id: str):
    return [
        part
        for page in plan.pages
        for part in page.primitives
        if part.type == "picture" and (part.item_id or part.picture_item_id) == item_id
    ]


def test_composed_pages_print_each_story_picture_once() -> None:
    plan, item_id, facts = article_plan()
    item = facts[item_id]
    lead = sized(url=cdn("TOK1", 1600), width=1600, height=900)
    repeated = sized(url=cdn("TOK1", 1456), width=1456, height=819)
    other_one = sized(url=cdn("TOK2", 1456, "photo-two_1456x1780"), width=1456, height=1780)
    other_two = sized(url=cdn("TOK3", 1456, "photo-three_2017x4403"), width=1456, height=3179)
    assert lead and repeated and other_one and other_two
    facts[item_id] = item.model_copy(
        update={
            "picture": lead,
            "body": (
                image_block(repeated),
                paragraph("The article keeps its own first paragraph on the page."),
                image_block(other_one),
                paragraph("The article keeps its own second paragraph on the page."),
                image_block(other_two),
                paragraph("The article closes its thought in the third paragraph."),
            ),
        }
    )
    result = compose(style=STYLE, plan=plan, facts=facts, cuts=cuts_for(STYLE), frame_id="a4")
    drawn = picture_primitives(result, item_id)
    keys = [src_key(part.src) for part in drawn]
    assert len(keys) == len(set(keys))
    assert set(keys) == {src_key(lead.url), src_key(other_one.url), src_key(other_two.url)}


def test_opening_page_of_a_tall_plate_pours_body_and_keeps_picture_shapes() -> None:
    from tests.curated_fixture import EDITIONS, load_editions, load_facts

    plan = next(one for one in load_editions() if one.edition_id == EDITIONS["reading"])
    assert plan.lead is not None
    item_id = plan.lead
    facts = dict(load_facts())
    item = facts[item_id]
    lead = sized(url=cdn("TOK1", 1600), width=1600, height=770)
    tall_one = sized(url=cdn("TOK2", 1456, "tall-one_1815x2219"), width=1456, height=1780)
    tall_two = sized(url=cdn("TOK3", 1456, "tall-two_2017x4404"), width=1456, height=3179)
    tall_three = sized(url=cdn("TOK4", 1456, "tall-three_1940x2986"), width=1456, height=2241)
    assert lead and tall_one and tall_two and tall_three
    facts[item_id] = item.model_copy(
        update={
            "picture": lead,
            "body": (
                image_block(tall_one),
                paragraph("The article opens its prose beside the opening pictures."),
                image_block(tall_two),
                paragraph("The article keeps its second paragraph beside the tall art."),
                image_block(tall_three),
                paragraph("The article closes the passage after the portrait plate."),
            ),
        }
    )
    result = compose(style=STYLE, plan=plan, facts=facts, cuts=cuts_for(STYLE), frame_id="a4")
    opening = next(page for page in result.pages if item_id in (page.feats or []))
    assert any(part.role == "body" and part.item_id == item_id for part in opening.primitives)
    drawn = picture_primitives(result, item_id)
    keys = [src_key(part.src) for part in drawn]
    assert len(keys) == len(set(keys))
    tall_keys = {src_key(tall_one.url), src_key(tall_two.url), src_key(tall_three.url)}
    for part in drawn:
        if src_key(part.src) in tall_keys:
            assert part.h_px > part.w_px

def test_youtube_thumbnail_renditions_share_one_video_identity() -> None:
    maxres = "https://i1.ytimg.com/vi/8j7ZZRlo4fY/maxresdefault.jpg"
    sd = "https://i1.ytimg.com/vi/8j7ZZRlo4fY/sddefault.jpg"
    other_host = "https://img.youtube.com/vi/8j7ZZRlo4fY/hqdefault.jpg"
    assert src_key(maxres) == src_key(sd) == src_key(other_host)
    assert src_key(maxres) != src_key("https://i1.ytimg.com/vi/OTHER111111/maxresdefault.jpg")

