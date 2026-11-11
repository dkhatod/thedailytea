"""Identity is evidence for suppression, so it must not collide, and a doubt prints (Q34).

The owner's policy (`harness-local/answers.md` Q33 and Q34). Once an equal identity **deletes** a
picture, two mistakes become deletion of a different image:

- lower-casing the path makes `…/Art.png` and `…/art.png` one picture;
- dropping the query makes `…/image?id=1` and `…/image?id=2` one picture.

So only what provably preserves the asset is normalised: the host is lower-cased (DNS is
case-insensitive), the path keeps its case, a resize token and a resize parameter are dropped,
and every other parameter is identity-bearing. A resize parameter is dropped only when its
**value** is a resize value: `?w=800` and `?w=1200` are one photograph, `?w=cat` and `?w=dog` are
two pictures that share a parameter name (`harness-local/answers.md` Q47 item 2). When the reading
is doubtful — no host, an encoded separator, a wrapper that carries an asset it cannot name, a
known resize parameter holding a value it does not define — the occurrence **prints** and records
`picture.identity-uncertain` with `why`, so the count is visible instead of a picture disappearing.

Classes at risk: 2 (an unbound claim — the record's `why` must be the fact that made it uncertain),
9 (a silent omission — a suppressed repeat is named, an uncertain one is counted), 7 (duplication —
one identity rule, in `intent.identity`, called by both the walk and the ledger).

The pairs below are the falsifiers: each one would delete a different picture if the rule were the
old `host + lower-cased path, query dropped`.
"""

from __future__ import annotations

from app.composition.intent import build_intent, surface_plan
from app.composition.intent.identity import asset_identity, identity_of

SAME_HOST = "https://example.invalid"
#: Two uploads that differ only in case. The old rule made them one identity.
ART = f"{SAME_HOST}/Art.png"
ART_LOWER = f"{SAME_HOST}/art.png"
#: The old rule dropped the whole query, so these two collapsed into one picture.
ID_ONE = f"{SAME_HOST}/image?id=1"
ID_TWO = f"{SAME_HOST}/image?id=2"
#: One asset at two sizes: the parameter is a resize one, so this is one picture.
RESIZED = f"{SAME_HOST}/photo.jpeg?w=800&q=70"
RESIZED_LARGE = f"{SAME_HOST}/photo.jpeg?w=1200&q=70"
#: The case that started it: an encoded `#` in a path segment, two distinct pictures.
HASH_ONE = f"{SAME_HOST}/a%23b/one.png"
HASH_TWO = f"{SAME_HOST}/a%23b/two.png"
#: A size parameter whose value is not a size: `?w=cat` is a name, not 800 pixels, so the two are
#: two pictures. Collapsing them let one picture inherit another's measured shape (Q47 item 2).
ODD_SIZE = f"{SAME_HOST}/photo.jpeg?w=cat"
OTHER_ODD_SIZE = f"{SAME_HOST}/photo.jpeg?w=dog"
#: A parameter that accepts only its own named modes, holding a name it does not define.
ODD_MODE = f"{SAME_HOST}/photo.jpeg?fit=cat"
OTHER_ODD_MODE = f"{SAME_HOST}/photo.jpeg?fit=dog"
#: The Substack fetch wrapper states which asset it serves after its resize tokens.
WRAPPED = (
    "https://substackcdn.com/image/fetch/$s_!Xfmi!,w_1456,c_limit/"
    "https%3A%2F%2Fcdn.example%2Fa%2F969c1e39.png"
)
CARRIED = "https://cdn.example/a/969c1e39.png"


def paragraph(text: str) -> dict:
    return {"kind": "paragraph", "text": text}


def image(url: str) -> dict:
    return {"kind": "image", "url": url}


def material(body: list[dict]) -> dict:
    return {
        "schema": 1,
        "name": "identity",
        "blurb": "",
        "sections": [],
        "items": [
            {
                "id": "item-00",
                "title": "One story",
                "source": "The Harbour Gazette",
                "byline": "A.",
                "deck": "",
                "kind": "article",
                "url": "https://example.invalid/story",
                "body": body,
                "image": None,
            }
        ],
    }


def story(urls: dict[int, str], total: int = 18) -> list[dict]:
    body = [
        paragraph(f"Paragraph {n} of the piece, long enough to be a sentence on the page.")
        for n in range(total)
    ]
    for index, url in urls.items():
        body[index] = image(url)
    return body


def contract_of(urls: dict[int, str]):
    return build_intent(material(story(urls)))


def suppressed(contract) -> list[int]:
    return [row.start for row in contract.exclusions if row.reason.code == "picture.repeat"]


def drawn(contract) -> list[int]:
    return [
        block["block"]
        for page in surface_plan(contract)["pages"]
        for region in page.get("regions", ())
        for block in region.get("blocks", {}).get("body", ())
        if block["kind"] == "image"
    ]


# 1. The pairs ---------------------------------------------------------------


def test_the_host_is_lower_cased_because_dns_is():
    assert asset_identity("HTTPS://EXAMPLE.INVALID/One.png") == asset_identity(
        "https://example.invalid/One.png"
    )


def test_the_path_keeps_its_case_so_two_uploads_stay_two():
    assert asset_identity(ART) != asset_identity(ART_LOWER)
    assert asset_identity(ART) == "example.invalid/Art.png", (
        "the identity is the raw path: normalising the case is what deleted one of them"
    )


def test_a_query_parameter_that_is_not_a_resize_one_is_identity_bearing():
    assert asset_identity(ID_ONE) != asset_identity(ID_TWO)


def test_a_resize_parameter_is_the_same_picture():
    assert asset_identity(RESIZED) == asset_identity(RESIZED_LARGE)


def test_a_resize_parameter_does_not_hide_a_parameter_that_names_the_asset():
    assert asset_identity(f"{SAME_HOST}/image?id=1&w=800") == asset_identity(
        f"{SAME_HOST}/image?w=1200&id=1"
    ), "one asset, two sizes, and the parameter order is not part of the name"
    assert asset_identity(f"{SAME_HOST}/image?id=1&w=800") != asset_identity(
        f"{SAME_HOST}/image?id=2&w=800"
    )


#: A value that asks for another rendering of the same asset. Dropping it must not change the name.
VALUES_A_PARAMETER_DEFINES = (
    ("w", "800"),
    ("w", "1200"),
    ("w", "0.5"),  # some CDNs size in ratios of the original
    ("h", "600"),
    ("q", "70"),
    ("q", "auto"),  # Cloudinary's own quality name
    ("dpr", "2"),
    ("fit", "cover"),
    ("crop", "faces"),
    ("auto", "format"),
    ("auto", "format,compress"),  # a flag list: every token is one of the parameter's names
    ("fm", "webp"),
)
#: A value on a resize parameter that its domain does not define. It names something other than a
#: rendering, so it is identity-bearing: the parameter's *name* is not evidence, its value is.
VALUES_A_PARAMETER_DOES_NOT_DEFINE = (
    ("w", "cat"),
    ("w", "largest"),
    ("w", "800px"),
    ("w", "-1"),
    ("w", ""),
    ("q", "lots"),
    ("fit", "cat"),
    ("crop", "faces,cat"),  # one token the parameter does not define is enough
    ("auto", "cat"),
    ("fm", "cat"),
)


def test_a_resize_parameter_is_dropped_exactly_when_its_value_is_a_resize_value():
    """The rule reads the value, not the parameter name (Q47 item 2).

    Hand-written expectations, so the oracle is the reader's fact rather than the table the rule
    itself consults: one asset at two sizes is one picture, and two names are two pictures.
    """
    bare = f"{SAME_HOST}/photo.jpeg"
    for name, value in VALUES_A_PARAMETER_DEFINES:
        assert asset_identity(f"{bare}?{name}={value}") == asset_identity(bare), (
            f"{name}={value} asks for another rendering of one picture"
        )
    for name, value in VALUES_A_PARAMETER_DOES_NOT_DEFINE:
        assert asset_identity(f"{bare}?{name}={value}") != asset_identity(bare), (
            f"{name}={value} is a name this parameter does not define"
        )


def test_a_non_numeric_value_on_a_size_parameter_is_two_pictures():
    """The pair the shape pass got wrong: `?w=cat` and `?w=dog` are not two widths."""
    assert asset_identity(ODD_SIZE) != asset_identity(OTHER_ODD_SIZE)
    assert asset_identity(ODD_SIZE) == "example.invalid/photo.jpeg?w=cat", (
        "the value stays in the name, because the name is what now differs"
    )


def test_a_size_still_collapses_whether_it_is_whole_or_fractional():
    """The behaviour the old rule got right, kept: one picture, two sizes."""
    bare = f"{SAME_HOST}/photo.jpeg"
    assert asset_identity(f"{bare}?w=800") == asset_identity(f"{bare}?w=1200")
    assert asset_identity(f"{bare}?w=0.5") == asset_identity(f"{bare}?w=1200")


def test_a_value_a_mode_parameter_does_not_define_is_identity_bearing_and_named():
    """`fit` accepts its own rendering modes, so `fit=cat` is not a mode but a name.

    The reason names the fact and the parameter: the reader (and the ledger) can see which
    parameter could not be read.
    """
    bare = f"{SAME_HOST}/photo.jpeg"
    assert asset_identity(f"{bare}?fit=cover") == asset_identity(f"{bare}?fit=fill"), (
        "two renderings of one picture"
    )
    assert asset_identity(ODD_MODE) != asset_identity(OTHER_ODD_MODE)
    found = identity_of(ODD_MODE)
    assert found.why == "non-numeric-resize:fit"
    assert not found.certain, "an unreadable resize value is a doubt, so a repeat prints"


def test_no_two_urls_differing_in_an_identity_bearing_part_collapse():
    """The property the shape pass needs (Q47 item 2): a shape cannot be inherited across a
    difference that the identity keeps, because the difference is in the name."""
    families = (
        ("/image?id=1", "/image?id=2"),
        ("/photo.jpeg?w=cat", "/photo.jpeg?w=dog"),
        ("/photo.jpeg?w=cat", "/photo.jpeg?w=800"),
        ("/photo.jpeg?w=800px", "/photo.jpeg?w=1200px"),
        ("/photo.jpeg?fit=cat", "/photo.jpeg?fit=cover"),
        ("/photo.jpeg?w=800&id=1", "/photo.jpeg?w=800&id=2"),
    )
    for left, right in families:
        assert asset_identity(f"{SAME_HOST}{left}") != asset_identity(f"{SAME_HOST}{right}"), (
            f"{left} and {right} differ in a part that names the asset"
        )


def test_the_encoded_hash_case_stays_two_pictures():
    assert asset_identity(HASH_ONE) != asset_identity(HASH_TWO)
    assert asset_identity(HASH_ONE) == "example.invalid/a#b/one.png", (
        "the encoded `#` is part of the path, not a fragment marker"
    )


def test_a_substack_wrapper_resolves_to_the_asset_it_carries():
    assert asset_identity(WRAPPED) == asset_identity(CARRIED)
    assert identity_of(WRAPPED).why is None, "the wrapper is a statement, not a doubt"


# 2. What the pairs do to the page -------------------------------------------


def test_a_resized_copy_is_suppressed_because_it_is_one_picture():
    """`?w=800` and `?w=1200` are the same photograph: the reader gets it once."""
    contract = contract_of({4: RESIZED, 11: RESIZED_LARGE})
    assert suppressed(contract) == [11]
    assert drawn(contract) == [4]


def test_two_ids_are_two_pictures_and_both_print():
    """The pair the old rule deleted: different parameters, different pictures."""
    contract = contract_of({4: ID_ONE, 11: ID_TWO})
    assert suppressed(contract) == []
    assert drawn(contract) == [4, 11]


def test_a_name_on_a_size_parameter_is_two_pictures_and_both_print():
    """The reviewer's reproduction: `?w=cat` and `?w=dog` collapsed, so the page reported no
    missing picture and could reuse one shape for the other."""
    contract = contract_of({4: ODD_SIZE, 11: OTHER_ODD_SIZE})
    assert suppressed(contract) == []
    assert drawn(contract) == [4, 11]
    assert contract.identity_uncertain == (), "two pictures, so no repeat to be doubtful about"


def test_an_unreadable_resize_value_is_not_grounds_for_suppression():
    """Same value, same doubt: the pair prints, and the count records which parameter."""
    contract = contract_of({4: ODD_MODE, 11: ODD_MODE})
    assert suppressed(contract) == []
    assert drawn(contract) == [4, 11]
    assert contract.identity_uncertain[0].params == {
        "identity": "example.invalid/photo.jpeg?fit=cat",
        "block": 11,
        "why": "non-numeric-resize:fit",
    }


def test_a_case_only_difference_is_not_a_repeat():
    contract = contract_of({4: ART, 11: ART_LOWER})
    assert suppressed(contract) == []
    assert drawn(contract) == [4, 11]


def test_a_wrapper_and_its_own_asset_are_one_picture():
    contract = contract_of({4: WRAPPED, 11: CARRIED})
    assert suppressed(contract) == [11], "the wrapper names the asset it serves"
    assert drawn(contract) == [4]


# 3. Uncertainty preserves, and says so --------------------------------------


def test_a_hostless_url_is_not_an_identity_so_the_repeat_prints_and_is_counted():
    """Class 2: the record's `why` must be the fact that made it uncertain, not prose.

    A bare filename is not an identity (ADR-0075): if two occurrences are the same string and the
    string names no host, sameness is a guess. Guessing in the deleting direction is the defect,
    so the occurrence prints and the count is visible.
    """
    contract = contract_of({4: "cover.jpg", 11: "cover.jpg"})
    assert suppressed(contract) == [], "nothing is deleted on an uncertain identity"
    assert drawn(contract) == [4, 11]
    assert [row.code for row in contract.identity_uncertain] == ["picture.identity-uncertain"]
    assert contract.identity_uncertain[0].params == {
        "identity": "cover.jpg",
        "block": 11,
        "why": "no-host",
    }


def test_an_encoded_separator_makes_sameness_uncertain_so_the_repeat_prints():
    """Decoding `%2F` merges two path segments: equal identities may be two assets."""
    contract = contract_of({4: f"{SAME_HOST}/a%2Fb.png", 11: f"{SAME_HOST}/a%2Fb.png"})
    assert suppressed(contract) == []
    assert drawn(contract) == [4, 11]
    assert [row.params["why"] for row in contract.identity_uncertain] == ["encoded-separator"]


def test_an_uncertain_first_print_does_not_hide_a_certain_one():
    """Uncertainty is per occurrence, so the certain pair still suppresses."""
    contract = contract_of({2: "cover.jpg", 6: "cover.jpg", 10: ART, 14: ART})
    assert suppressed(contract) == [14], "the certain repeat is deleted, the doubtful one is not"
    assert [row.params["block"] for row in contract.identity_uncertain] == [6]


def test_an_inline_payload_is_certain_because_the_url_is_the_picture():
    """A `data:` URL carries its own bytes, so two equal ones are one picture, not a doubt.

    The slice fixtures are built from inline SVGs, and a repeat there must be suppressed like any
    other. The doubt is reserved for a name that proves nothing, such as a bare filename.
    """
    payload = "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='60'/>"
    contract = contract_of({4: payload, 11: payload})
    assert suppressed(contract) == [11]
    assert drawn(contract) == [4]
    assert contract.identity_uncertain == (), "payload is the picture: no doubt"
