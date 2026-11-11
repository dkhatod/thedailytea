"""The picture policy: identity, division, repeat and the declarations a picture carries.

A picture is content, so every question here is one a reader can see: is this a picture or a
rule (a name decides, never a shape), is it the same picture as the one above, what does it say
about its own size, and what does it say under itself. `intent/pictures.py` is the one author of
those answers; these tests hold it to the source's own words.
"""

from __future__ import annotations

import pytest

from app.composition.intent.profile import profile_item


def item(ident: str, *, title: str, blocks, image=None, deck="", kind="article"):
    return {
        "id": ident,
        "title": title,
        "source": "A Source",
        "byline": "A Source",
        "deck": deck,
        "kind": kind,
        "url": f"https://example.invalid/{ident}",
        "body": list(blocks),
        "image": image,
    }


def paragraph(text: str):
    return {"kind": "paragraph", "text": text}


def picture(url: str, alt: str | None = None):
    block = {"kind": "image", "url": url}
    if alt is not None:
        block["alt"] = alt
    return block


OPENING = (
    "The harbour clock is wrong on purpose, and the town has stopped minding what it says."
)
STORM = (
    "The harbour clock lost 128 minutes in the storm, and nobody has agreed on the number since."
)
COUNCIL = (
    "Our council counted 412 states and 1,800 boats in the harbour over the last three years."
)
CLOSING = (
    "The keeper of the clock keeps his own record in pencil, in a drawer that nobody has opened "
    "since the tower was closed, and he has never once been asked to explain the difference."
)


def story(**overrides) -> dict:
    fields = {
        "title": "The clock that is wrong",
        "blocks": [paragraph(OPENING), paragraph(STORM), paragraph(COUNCIL), paragraph(CLOSING)],
    }
    fields.update(overrides)
    return item("item-00", **fields)


def test_a_picture_without_readable_dimensions_still_prints():
    """An unreadable aspect is an absence of our knowledge, not evidence about the picture."""
    source = item(
        "item-00",
        title="A photo with no stated size",
        blocks=[
            paragraph(OPENING),
            picture("https://example.invalid/shots/Screenshot-2026-10-14-at-5.42.10---PM.png"),
            paragraph(STORM),
        ],
    )
    profile = profile_item(source)

    assert profile.refusal is None
    assert len(profile.printable_pictures) == 1, "the picture the item carries is printed"
    printed = profile.printable_pictures[0]
    assert printed.aspect is None
    assert printed.aspect_source == "unmeasured"
    assert printed.block == 1
    assert profile.refused_pictures == ()


def test_a_size_in_the_filename_is_a_hint_and_never_a_measurement():
    """`1500x1000` in an asset's name is a hint: the record may not call it measured."""
    source = item(
        "item-00",
        title="A photo with a size in its name",
        blocks=[paragraph(OPENING), picture("https://example.invalid/plates/1500x1000.png")],
    )
    printed = profile_item(source).printable_pictures[0]

    assert printed.aspect == 1.5
    assert printed.aspect_source == "filename-hint"


def test_a_size_in_the_metadata_is_a_measurement():
    block = {
        "kind": "image",
        "url": "https://example.invalid/plates/a.png",
        "width": 1600,
        "height": 900,
    }
    source = item(
        "item-00", title="A photo that states its size", blocks=[paragraph(OPENING), block]
    )
    printed = profile_item(source).printable_pictures[0]

    assert printed.aspect == 1600 / 900
    assert printed.aspect_source == "metadata"


@pytest.mark.parametrize(
    "block,why",
    [
        ({"kind": "image", "url": "https://example.invalid/b.png", "width": 123, "height": 0},
         "zero in the metadata"),
        ({"kind": "image", "url": "https://example.invalid/123x00.png"}, "zero in the name"),
    ],
)
def test_a_zero_dimension_is_unknown_and_not_a_crash(block, why):
    """`123x00.png` parses to a zero height. A broken name is not a dimension."""
    source = item("item-00", title="A broken size", blocks=[paragraph(OPENING), block])
    profile = profile_item(source)

    printed = profile.printable_pictures[0]
    assert printed.aspect is None, why
    assert printed.aspect_source == "unmeasured", why
    assert len(profile.source_pictures) == 1


def test_a_named_divider_is_refused_and_the_audit_keeps_every_occurrence():
    """A name decides that an asset is a rule; a shape never does (`docs/adr/0075`).

    The earlier version of this test expected a named divider to be *printable* with the kind
    `rule`. That encoded the rule ADR-0075 replaced: a divider is excluded by the source's own
    words, and the audit keeps the occurrence so a ledger can say which picture went where.
    """
    source = item(
        "item-00",
        title="A divider",
        blocks=[
            paragraph(OPENING),
            picture("https://example.invalid/assets/floating_linebreak_600px-1.png"),
            paragraph(STORM),
        ],
    )
    profile = profile_item(source)

    assert len(profile.source_pictures) == 1, "the occurrence is still in the audit"
    assert profile.printable_pictures == ()
    assert [reason.code for reason in profile.refused_pictures] == ["separator.divider"]
    assert profile.refused_pictures[0].params["block"] == 1
    assert profile.refused_pictures[0].params["signal"] in {"alt", "role", "name"}


def test_an_unnamed_wide_strip_is_a_picture_and_prints():
    """1600x100 is a shape, and a shape is not evidence of intent: the picture prints."""
    block = picture("https://example.invalid/plates/1600x100.png")
    source = item(
        "item-00", title="An unnamed strip", blocks=[paragraph(OPENING), block]
    )
    profile = profile_item(source)

    assert len(profile.printable_pictures) == 1
    assert profile.printable_pictures[0].aspect == 16.0
    assert profile.refused_pictures == ()


def test_the_same_picture_twice_prints_once_and_the_later_occurrence_is_named():
    """A repeat is content that prints once, and it is not a divider: two codes, never one."""
    url = "https://example.invalid/plates/1500x1000.png"
    source = item(
        "item-00",
        title="The same photo twice",
        blocks=[paragraph(OPENING), picture(url), paragraph(COUNCIL), picture(url)],
    )
    profile = profile_item(source)

    assert len(profile.source_pictures) == 2
    assert [picture.block for picture in profile.printable_pictures] == [1]
    assert [reason.code for reason in profile.refused_pictures] == ["picture.repeat"]
    assert profile.refused_pictures[0].params == {
        "block": 3,
        "after_block": 2,
        "first_block": 1,
    }


def test_a_host_that_differs_only_in_case_is_one_picture():
    """`identity_of` lowers the host, because DNS does; a string compare would print twice."""
    source = item(
        "item-00",
        title="Shouting",
        blocks=[
            paragraph(OPENING),
            picture("https://EXAMPLE.com/p.jpg"),
            paragraph(CLOSING),
            picture("https://example.com/p.jpg"),
        ],
    )
    profile = profile_item(source)

    assert len(profile.printable_pictures) == 1
    assert [reason.code for reason in profile.refused_pictures] == ["picture.repeat"]
    assert profile.refused_pictures[0].params["first_block"] == 1


def test_a_size_parameter_on_an_unknown_host_is_doubt_and_both_print():
    """A `?w=800` may name a size or nothing: the identity says it cannot tell, so nothing is
    suppressed (`docs/adr/0075` amendment 03: a doubt prints rather than deletes)."""
    url = "https://cdn.example/p.jpg?w=800"
    source = item(
        "item-00",
        title="Doubt",
        blocks=[paragraph(OPENING), picture(url), paragraph(CLOSING), picture(url)],
    )
    profile = profile_item(source)

    assert len(profile.printable_pictures) == 2, "an uncertain identity never suppresses"
    assert profile.refused_pictures == ()


def test_the_substack_wrapper_is_one_picture_under_two_tokens():
    """The resizer's path names the asset inside it; two tokens are one picture."""
    asset = (
        "https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2Fab_1500x1000.png"
    )
    first = f"https://substackcdn.com/image/fetch/$s_!AAA!,w_1456,c_limit,f_auto/{asset}"
    second = f"https://substackcdn.com/image/fetch/$s_!BBB!,w_800,c_limit,f_auto/{asset}"
    source = item(
        "item-00",
        title="Wrapped",
        blocks=[paragraph(OPENING), picture(first), paragraph(CLOSING), picture(second)],
    )
    profile = profile_item(source)

    assert len(profile.printable_pictures) == 1
    assert [reason.code for reason in profile.refused_pictures] == ["picture.repeat"]


def test_a_refused_occurrence_is_not_proof_that_anything_printed():
    """The first copy is a divider by its `alt`; the second is not named, so it prints."""
    url = "https://example.invalid/assets/one.png"
    source = item(
        "item-00",
        title="One asset, two claims",
        blocks=[
            paragraph(OPENING),
            picture(url, alt="divider"),
            paragraph(CLOSING),
            picture(url, alt="The keeper at the foot of the tower, the morning after."),
        ],
    )
    profile = profile_item(source)

    assert [reason.code for reason in profile.refused_pictures] == ["separator.divider"]
    assert [printed.block for printed in profile.printable_pictures] == [3]


def test_a_repeated_cover_keeps_the_declaration_that_state_an_aspect():
    """The cover states 1600x900; the body copy states nothing. The plate keeps the aspect."""
    url = "https://example.invalid/plates/cover.png"
    cover = {"url": url, "width": 1600, "height": 900, "alt": "The tower at dawn."}
    source = item(
        "item-00",
        title="A cover",
        blocks=[paragraph(OPENING), picture(url), paragraph(CLOSING)],
        image=cover,
    )
    profile = profile_item(source)

    plate = profile.printable_pictures[0]
    assert plate.plate is True
    assert plate.aspect == 1600 / 900
    assert plate.aspect_source == "metadata", "the number came from the cover's own declaration"
    assert plate.caption == "The tower at dawn."
    assert plate.disagreements == ()
    assert len(profile.source_pictures) == 2, "both declarations are still in the audit"


def test_two_declarations_that_disagree_are_both_kept():
    """The record prints the first and says the other exists, with both blocks."""
    url = "https://example.invalid/plates/cover.png"
    body = {"kind": "image", "url": url, "width": 800, "height": 600}
    source = item(
        "item-00",
        title="A disagreement",
        blocks=[paragraph(OPENING), body, paragraph(CLOSING)],
        image={"url": url, "width": 1600, "height": 900},
    )
    profile = profile_item(source)

    plate = profile.printable_pictures[0]
    assert plate.aspect == 1600 / 900, "the first declaration wins"
    assert plate.aspect_source == "metadata"
    assert [row["field"] for row in plate.disagreements] == ["aspect"]
    assert plate.disagreements[0]["values"] == [round(1600 / 900, 4), round(800 / 600, 4)]
    assert plate.disagreements[0]["blocks"] == [None, 1]


def test_a_picture_that_states_nothing_anywhere_is_still_printable():
    url = "https://example.invalid/plates/unknown.png"
    source = item(
        "item-00",
        title="No metadata",
        blocks=[paragraph(OPENING), picture(url), paragraph(CLOSING)],
        image={"url": url},
    )
    profile = profile_item(source)

    plate = profile.printable_pictures[0]
    assert plate.aspect is None
    assert plate.aspect_source == "unmeasured"
    assert plate.caption is None
    assert plate.disagreements == ()



def test_the_headline_repeated_in_alt_is_not_a_caption():
    """A publisher that repeats the headline in `alt` labels the picture; it does not caption it."""
    titled = profile_item(
        story(
            blocks=[
                paragraph(OPENING),
                picture(
                    "https://example.invalid/plates/1500x1000.png",
                    alt="The clock that is wrong",
                ),
            ]
        )
    )
    captioned = profile_item(
        story(
            blocks=[
                paragraph(OPENING),
                picture(
                    "https://example.invalid/plates/1500x1000.png",
                    alt="The tower clock, photographed the morning after the storm.",
                ),
            ]
        )
    )

    assert titled.printable_pictures[0].caption is None
    assert captioned.printable_pictures[0].caption is not None


def test_an_image_block_that_states_no_url_is_refused_and_keeps_its_block():
    source = item(
        "item-00",
        title="An empty image block",
        blocks=[paragraph(OPENING), {"kind": "image"}, paragraph(STORM)],
    )
    profile = profile_item(source)

    assert [reason.code for reason in profile.refused_pictures] == ["no-url"]
    assert profile.refused_pictures[0].params == {"block": 1, "after_block": 0}
    assert profile.refusal is None


def test_the_item_image_is_the_plate_and_is_listed_once():
    url = "https://example.invalid/plates/1500x1000.png"
    source = story(blocks=[paragraph(OPENING), picture(url), paragraph(STORM)], image={"url": url})
    profile = profile_item(source)

    assert len(profile.source_pictures) == 2, "the cover and its body copy are both declared"
    assert len(profile.printable_pictures) == 1, "and they are one picture"
    assert profile.printable_pictures[0].plate is True
    assert profile.printable_pictures[0].block is None, "the plate prints above the text"
    assert [reason.code for reason in profile.refused_pictures] == ["picture.repeat"]


def test_a_cover_the_body_does_not_repeat_has_no_block():
    source = story(image={"url": "https://example.invalid/plates/1500x1000.png"})
    profile = profile_item(source)

    assert profile.printable_pictures[0].block is None
    assert profile.printable_pictures[0].plate is True

