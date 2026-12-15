"""A logotype is a promotional mark, and never a beacon -- the owner's ruling, in the facts layer.

Split out of `test_facts_junk_pictures.py` when that file passed its recorded budget of 97 lines:
the marks are a **separate ruling from the junk-picture ceiling** (decisions row 28), so they get a
file whose docstring can say what they are instead of one more class in a file about 64 pixels.

Nothing was rewritten in the move: the `LOGOS` addresses, the test and its docstring are
byte-identical to `lane/no-logos-wip`'s copies.
"""

from __future__ import annotations

import pytest

from app.curated.contracts.picture_facts import PictureCapacity, measured_refusal
from app.curated.facts.pictures import is_beacon

LOGOS = [
    "https://www.wired.com/verso/static/wired-us/assets/logo-reverse.svg",
    "https://s2.dev/s2-logotype.svg?dpl=dpl_5psJNq3YzTCo9RfBNnqod4EKsNu2",
    "http://groundworkcollaborative.org/wp-content/themes/groundwork/assets/img/logo-04.svg",
]


@pytest.mark.parametrize("url", LOGOS)
def test_a_logotype_is_a_promotional_mark_and_not_a_beacon(url: str) -> None:
    """The owner's ruling (decisions row 28): a mark reads like an ad, and it is not a counter.

    Both classes drop the picture and neither may borrow the other's name: `is_beacon` says
    ``False`` here, and the refusal the colophon prints is `promotional_mark`.
    """
    assert is_beacon(url) is False
    capacity = PictureCapacity(px_w=800, px_h=300)
    assert measured_refusal(url=url, capacity=capacity) == "promotional_mark"
