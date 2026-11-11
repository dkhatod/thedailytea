"""Identity is evidence for suppression, so it must not collide, and a doubt prints (Q34).

The owner's policy (`harness-local/answers.md` Q33 and Q34). Once an equal identity **deletes** a
picture, two mistakes become deletion of a different image:

- lower-casing the path makes `…/Art.png` and `…/art.png` one picture;
- dropping the query makes `…/image?id=1` and `…/image?id=2` one picture.

So only what provably preserves the asset is normalised: the host is lower-cased (DNS is
case-insensitive), the path keeps its case, and nothing else is dropped by the *shape* of a name.
A size token in the path (`w_1456`, `-1100x100`) and a size parameter in the query (`?w=800`) are
how some providers resize one asset, but the corpus shows only the shapes: it has 31 `w_1456` and
23 distinct `_WxH` tokens, and not one pair of URLs serving one asset at two of them. So both need
an entry in `RESIZE_EVIDENCE`, whose evidence requirement is in its docstring, and that mapping
ships **empty** (`harness-local/answers.md` Q47 item 2, Q51 item 3, Q52, Q53). When the reading is
doubtful — no host, an encoded separator, a wrapper that carries an asset it cannot name, a
size-shaped query parameter on a host with no size evidence — the occurrence **prints** and records
`picture.identity-uncertain` with `why`, so the count is visible instead of a picture disappearing.

Classes at risk: 2 (an unbound claim — the record's `why` must be the fact that made it uncertain),
9 (a silent omission — a suppressed repeat is named, an uncertain one is counted), 7 (duplication —
one identity rule, in `intent.identity`, called by both the walk and the ledger).

The pairs below are the falsifiers: each one would delete a different picture if the rule were the
old `host + lower-cased path, query dropped`.
"""

from __future__ import annotations

from app.composition.intent import build_intent, identity, surface_plan
from app.composition.intent.identity import asset_identity, identity_of

#: A host we know nothing about: no size evidence, so no query parameter is dropped there.
SAME_HOST = "https://example.invalid"
#: A host whose own URLs carry no query at all: Ghost bakes the size into the filename instead
#: (`…--1100x100---21-.png`), so it is not evidence that `?w=` is a width either.
GHOST_HOST = "https://storage.ghost.io"
PHOTO = f"{SAME_HOST}/photo.jpeg"
#: A host the *test* promotes, because `SIZE_HOSTS` ships empty: an entry is evidence, and no real
#: host in the corpus has any (Q52). Nothing here claims this host exists.
PROMOTED_HOST = "https://images.known.invalid"
PROMOTED_PHOTO = f"{PROMOTED_HOST}/photo.jpeg"
#: Two uploads that differ only in case. The old rule made them one identity.
ART = f"{SAME_HOST}/Art.png"
ART_LOWER = f"{SAME_HOST}/art.png"
#: The old rule dropped the whole query, so these two collapsed into one picture.
ID_ONE = f"{SAME_HOST}/image?id=1"
ID_TWO = f"{SAME_HOST}/image?id=2"
#: The same asset at two sizes. Two pictures, because no host is known to size by query.
RESIZED = f"{PHOTO}?w=800&q=70"
RESIZED_LARGE = f"{PHOTO}?w=1200&q=70"
#: The case that started it: an encoded `#` in a path segment, two distinct pictures.
HASH_ONE = f"{SAME_HOST}/a%23b/one.png"
HASH_TWO = f"{SAME_HOST}/a%23b/two.png"
#: A size parameter whose value is not a size: `?w=cat` is a name, not 800 pixels, so the two are
#: two pictures. Collapsing them let one picture inherit another's measured shape (Q47 item 2).
ODD_SIZE = f"{PHOTO}?w=cat"
OTHER_ODD_SIZE = f"{PHOTO}?w=dog"
#: A mode parameter holding a name, on a host with no size evidence.
ODD_MODE = f"{PHOTO}?fit=cat"
OTHER_ODD_MODE = f"{PHOTO}?fit=dog"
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


def test_two_sizes_are_two_pictures_because_no_host_is_known_to_size_by_query():
    """Q52: the allowlist ships empty, so a numeric `w` proves nothing.

    A gallery may use `?w=` to select a photograph, and no host in the corpus has evidence that it
    reads `?w=` as a width. So the pair stays two pictures, and the doubt names the host - that
    count is how a host worth promoting is noticed later.
    """
    assert asset_identity(RESIZED) != asset_identity(RESIZED_LARGE)
    found = identity_of(f"{PHOTO}?w=800")
    assert found.asset == "example.invalid/photo.jpeg?w=800", "the parameter stays in the name"
    assert found.why == "unknown-size-host:example.invalid"
    assert not found.certain, "an unproven size is a doubt, so a repeat prints"


def test_every_query_parameter_names_the_asset_until_a_host_has_evidence(monkeypatch):
    """The rule reads the host's evidence, not the parameter's name or its value.

    `SIZE_HOSTS` is empty, so nothing is dropped on any host. Promoting one host for one parameter
    must drop that parameter there and nowhere else: the entry is a statement about that host, and
    a test may make it because the shipped list carries no unevidenced entry (Q52 item 4).
    """
    for query in ("w=800", "w=0.5", "h=600", "q=70", "fit=cover", "crop=faces", "id=1"):
        assert asset_identity(f"{PHOTO}?{query}") != asset_identity(PHOTO), (
            f"?{query} names something, and no host evidence says it is a size"
        )
    monkeypatch.setattr(
        identity,
        "RESIZE_EVIDENCE",
        {
            PROMOTED_HOST.removeprefix("https://"): identity.ResizeEvidence(
                query_parameters=frozenset({"w"})
            )
        },
    )
    assert asset_identity(f"{PROMOTED_PHOTO}?w=800") == asset_identity(PROMOTED_PHOTO)
    assert asset_identity(f"{PROMOTED_PHOTO}?w=1200") == asset_identity(PROMOTED_PHOTO)
    assert asset_identity(f"{PROMOTED_PHOTO}?q=70") != asset_identity(PROMOTED_PHOTO), (
        "the entry names one parameter, not a family"
    )
    assert asset_identity(f"{PHOTO}?w=800") != asset_identity(PHOTO), (
        "the entry says nothing about any other host"
    )


def test_a_path_token_names_the_asset_on_a_host_with_no_size_evidence(monkeypatch):
    """Q53: `w_1456` is a documented path convention, not proof that the token is a size.

    `Plaid-Mock--1100x100---21-.png` is a name as easily as a width, so on an unknown host the
    token stays in the name. Nothing is deleted on the strength of the token's shape, so there is
    no doubt to record either: the whole path is the name.
    """
    one = f"{SAME_HOST}/a/w_1456/photo.png"
    other = f"{SAME_HOST}/a/w_800/photo.png"
    assert asset_identity(one) != asset_identity(other)
    assert asset_identity(one) == "example.invalid/a/w_1456/photo.png", (
        "the token stays in the name, because no host says it is a size"
    )
    assert identity_of(one).certain, "a name that was not normalised is not a doubt"


def test_a_path_token_is_dropped_only_on_a_host_with_evidence(monkeypatch):
    """The known branch, proved by an entry the test makes: `RESIZE_EVIDENCE` ships empty."""
    monkeypatch.setattr(
        identity,
        "RESIZE_EVIDENCE",
        {PROMOTED_HOST.removeprefix("https://"): identity.ResizeEvidence(path_tokens=True)},
    )
    one = asset_identity(f"{PROMOTED_HOST}/a/w_1456/photo.png")
    other = asset_identity(f"{PROMOTED_HOST}/a/w_800/photo.png")
    assert one == other, "one host's evidence drops the token, so the two sizes are one picture"
    assert "w_" not in one, "the token is gone from the name"
    assert asset_identity(f"{GHOST_HOST}/a/w_1456/photo.png") != asset_identity(
        f"{GHOST_HOST}/a/w_800/photo.png"
    ), "one host's evidence says nothing about another host"


def test_ghost_storage_is_not_known_to_size_by_query_and_says_so():
    """The counterexample Q51 names: Ghost's own URLs carry no query at all.

    The size is in the filename (`…--1100x100---21-.png`), so nothing in this tree is evidence
    that `?w=` means a width there, and a numeric value is not proof of sameness.
    """
    ghost = f"{GHOST_HOST}/c/a0/4c/a04c7225/content/images/2026/10/Plaid-Mock-21-.png"
    assert asset_identity(f"{ghost}?w=800") != asset_identity(f"{ghost}?w=1200")
    assert identity_of(f"{ghost}?w=800").why == "unknown-size-host:storage.ghost.io"


def test_a_parameter_that_names_the_asset_is_kept_however_the_query_is_ordered():
    """Parameter order is not part of the name, and a name parameter is never hidden."""
    assert asset_identity(f"{SAME_HOST}/image?id=1&w=800") == asset_identity(
        f"{SAME_HOST}/image?w=800&id=1"
    )
    assert asset_identity(f"{SAME_HOST}/image?id=1&w=800") != asset_identity(
        f"{SAME_HOST}/image?id=2&w=800"
    )
    assert asset_identity(f"{PROMOTED_HOST}/image?id=1&w=800") != asset_identity(
        f"{PROMOTED_HOST}/image?id=2&w=800"
    ), "a promoted size parameter does not hide a parameter that names the asset"


def test_a_non_numeric_value_on_a_size_parameter_is_two_pictures():
    """The pair the shape pass got wrong: `?w=cat` and `?w=dog` are not two widths."""
    assert asset_identity(ODD_SIZE) != asset_identity(OTHER_ODD_SIZE)
    assert asset_identity(ODD_SIZE) == "example.invalid/photo.jpeg?w=cat", (
        "the value stays in the name, because the name is what differs"
    )


def test_a_size_shaped_parameter_is_a_doubt_and_the_reason_names_the_host():
    """A parameter a CDN would give a size may be a size here, and we cannot tell.

    So the value stays in the name *and* the identity is uncertain: a repeat prints rather than
    being deleted, and the record names the host that made it a guess.
    """
    assert asset_identity(ODD_MODE) != asset_identity(OTHER_ODD_MODE)
    found = identity_of(ODD_MODE)
    assert found.why == "unknown-size-host:example.invalid"
    assert not found.certain, "an unproven size is a doubt, so a repeat prints"


def test_a_parameter_that_is_not_size_shaped_is_a_name_and_not_a_doubt():
    """`?id=1` is not a size on any CDN we know, so a repeat of it is still deleted (Q34).

    Marking it uncertain would print a duplicate of a picture that is certainly the same one.
    """
    found = identity_of(ID_ONE)
    assert found.why is None
    assert found.certain


def test_no_two_urls_differing_in_an_identity_bearing_part_collapse():
    """The property the shape pass needs (Q47 item 2): a shape cannot be inherited across a
    difference that the identity keeps, because the difference is in the name."""
    families = (
        ("/image?id=1", "/image?id=2"),
        ("/photo.jpeg?w=cat", "/photo.jpeg?w=dog"),
        ("/photo.jpeg?w=cat", "/photo.jpeg?w=800"),
        ("/photo.jpeg?w=800", "/photo.jpeg?w=1200"),
        ("/photo.jpeg?fit=cat", "/photo.jpeg?fit=cover"),
        ("/a/w_1456/b.png", "/a/w_800/b.png"),
        ("/p/Plaid-Mock--1100x100---21-.png", "/p/Plaid-Mock--1100x200---21-.png"),
        ("/photo.jpeg?w=800&id=1", "/photo.jpeg?w=800&id=2"),
    )
    for host in (SAME_HOST, GHOST_HOST):
        for left, right in families:
            assert asset_identity(f"{host}{left}") != asset_identity(f"{host}{right}"), (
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


def test_a_picture_re_served_at_two_sizes_prints_twice_because_no_host_is_known_to_size():
    """Q52's accepted cost: the reader may see the same photograph at two sizes.

    The alternative is deleting a picture on the strength of a parameter name, which is how a
    different picture disappears. Printing is the direction Q34 chose.
    """
    contract = contract_of({4: RESIZED, 11: RESIZED_LARGE})
    assert suppressed(contract) == []
    assert drawn(contract) == [4, 11]


def test_a_picture_at_two_path_tokens_prints_twice():
    """The same photograph at two path tokens, on a host with no evidence: two pictures."""
    contract = contract_of(
        {4: f"{SAME_HOST}/a/w_1456/photo.png", 11: f"{SAME_HOST}/a/w_800/photo.png"}
    )
    assert suppressed(contract) == []
    assert drawn(contract) == [4, 11]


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


def test_an_unproven_size_is_not_grounds_for_suppression_and_is_counted():
    """Same URL, same doubt: the pair prints, and the count names the host."""
    contract = contract_of({4: ODD_MODE, 11: ODD_MODE})
    assert suppressed(contract) == []
    assert drawn(contract) == [4, 11]
    assert contract.identity_uncertain[0].params == {
        "identity": "example.invalid/photo.jpeg?fit=cat",
        "block": 11,
        "why": "unknown-size-host:example.invalid",
    }


def test_a_name_that_is_not_size_shaped_still_suppresses_its_repeat():
    """The doubt is only for a parameter that may be a size; `?id=1` twice is one picture."""
    contract = contract_of({4: ID_ONE, 11: ID_ONE})
    assert suppressed(contract) == [11]
    assert drawn(contract) == [4]
    assert contract.identity_uncertain == ()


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
