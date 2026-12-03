"""The picture route proves a published size of the item's own picture (ADR-0127 §2).

The page prints the size a host's rule row publishes, so the route must answer for it. It answers
only when the address is a stated one, a published form of one, or that address asking for a
width — each rebuilt from the stated address and compared whole, so no prose, no other host and no
other item's picture can pass.
"""

from __future__ import annotations

from app.services.picture_scope import (
    StatedPictureScope,
    addresses_for,
    is_this_picture,
    stated_pictures,
    width_in,
)

STATED = (
    "https://substackcdn.com/image/fetch/$s_!HYKn!,w_1600,c_limit,f_auto,q_auto:good,"
    "fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages"
    "%2Fx_2000x1000.png"
)
FORM = STATED.replace(",w_1600,", ",w_613,")
OTHER = STATED.replace("x_2000x1000.png", "y_2000x1000.png")


def test_the_stated_address_is_served() -> None:
    assert is_this_picture([STATED], STATED)


def test_a_size_the_page_prints_is_served() -> None:
    """The plan prints the size its rule row publishes; the route must answer for it."""
    assert is_this_picture([STATED], FORM)


def test_another_picture_is_refused() -> None:
    assert not is_this_picture([STATED], OTHER)
    assert not is_this_picture([STATED], "https://example.test/prose.jpg")


def test_a_width_ask_of_the_stated_address_is_served() -> None:
    """D164's exact ask: the same address, asking its host for the pixels the box prints."""
    asked = STATED.replace(",w_1600,", ",w_364,")
    assert is_this_picture([STATED], asked)


def test_the_scope_speaks_the_routes_interface() -> None:
    """`served` asks a duck-typed scope, so this one answers the same question."""
    import asyncio

    scope = StatedPictureScope([STATED])
    assert asyncio.run(scope.holds(item_id="any", url=FORM))


def test_the_addresses_a_page_may_print_are_the_stated_ones_and_their_forms() -> None:
    """A width host publishes no ladder (`forms_for` is empty), so its sizes are width asks."""
    allowed = addresses_for([STATED])
    assert allowed == frozenset({STATED})
    assert is_this_picture([STATED], STATED.replace(",w_1600,", ",w_613,"))
    assert OTHER not in allowed


def test_width_in_reads_the_last_directive() -> None:
    assert width_in(FORM) == 613
    assert width_in("https://example.test/a.jpg") is None


def test_a_payloads_stated_pictures_are_the_ones_the_engine_extracts() -> None:
    """Card and extra pictures retain their scope when no body figure is present."""
    payload = {"image": {"url": STATED}, "image_extra_large": {"url": OTHER}}
    assert stated_pictures([payload]) == frozenset({STATED, OTHER})


class _Repo:
    """The picture repository's two reads, as the route's scope sees them.

    `holds` is the one-substring fast path the route actually has: it answers the address the item
    stored and misses every rewritten one, which is the defect the reader saw as a dashed box.
    """

    def __init__(self, payloads: list[dict], stored: set[str]) -> None:
        self._payloads = payloads
        self._stored = stored

    async def holds(self, *, item_id: object, url: str) -> bool:
        return url in self._stored

    async def payloads(self, *, item_id: object) -> list[dict]:
        return self._payloads


def test_the_scope_proves_a_rewritten_size_the_substring_cannot() -> None:
    """The reader's bug: the item stored `w_1600`, the page printed `w_613`, the route said 404.

    The cheap read misses (it is a substring of the payload), and the scope's second read proves
    the address is a width ask of a picture the item states — so the page's size is served.
    """
    import asyncio

    from app.services.picture_scope import ScopedPictures

    payload = {"image": {"url": STATED}}
    repo = _Repo([payload], stored={STATED})
    scope = ScopedPictures(repo)
    assert asyncio.run(scope.holds(item_id="any", url=FORM)) is True
    assert asyncio.run(scope.holds(item_id="any", url=STATED)) is True
    assert asyncio.run(scope.holds(item_id="any", url=OTHER)) is False


def test_body_figures_state_only_typed_picture_addresses() -> None:
    payload = {
        "body": [
            {"kind": "paragraph", "url": OTHER, "text": OTHER},
            {"kind": "image", "url": STATED, "best_form": {"url": FORM}},
            {"kind": "image", "url": None, "best_form": "not a picture"},
        ]
    }
    assert stated_pictures([payload]) == frozenset({STATED, FORM})


def test_a_resized_body_image_is_scoped_to_its_item() -> None:
    """A typed body figure owns its rendition; prose and another figure do not."""
    import asyncio

    from app.services.picture_scope import ScopedPictures

    payload = {
        "body": [
            {"kind": "paragraph", "text": OTHER, "url": OTHER},
            {"kind": "image", "url": STATED},
        ]
    }
    scope = ScopedPictures(_Repo([payload], stored={STATED, OTHER}))
    assert asyncio.run(scope.holds(item_id="own", url=FORM)) is True
    assert (
        asyncio.run(scope.holds(item_id="own", url=OTHER.replace(",w_1600,", ",w_613,"))) is False
    )
    assert asyncio.run(ScopedPictures(_Repo([], set())).holds(item_id="other", url=FORM)) is False


def test_the_scope_refuses_a_stranger_whose_payload_states_nothing() -> None:
    """An item that states no picture proves nothing: the 404 cannot be used to probe."""
    import asyncio

    from app.services.picture_scope import ScopedPictures

    assert asyncio.run(ScopedPictures(_Repo([], set())).holds(item_id="any", url=FORM)) is False
