"""A page's order is the letters decoded as a number, and a page is not ahead of itself.

`_page_order` decodes `A`=1, `Z`=26, `AA`=27, so `AA1` comes *after* `B1` — comparing the label
as text would put it before. The mutation probe
(`make mutation-score MODULE=backend/app/composition/plan.py`) found that only one-letter order
was pinned, so two breaks survived:

- `literal@64#1` (`64 -> 65`): every leading `A` decodes to 0, so `A2` stops being later than
  `AA2` and the two-letter pages lose their order — the cases below;
- `cmp@75#0` (`> -> >=`): a page becomes later than itself. The only caller (`_number_parts`)
  drops an equal target *before* it asks, so this is pinned as the helper's own contract, and the
  test says so rather than pretending a product path reaches it.

`literal@64#0` (`26 -> 27`) is deliberately not pinned: base 26 with digits 1-26 is bijective
base-26, so every base above 26 orders these labels identically (`B1` before `AA1`, `Z9` before
`AAA1`, `A2` before `A10`). A test that failed it would measure the number, not the order.
"""

from __future__ import annotations

from app.composition.plan import _is_later_page, _page_order
from tests.test_composition_pointer import _contents, _pointers, _story


def test_a_two_letter_page_comes_after_every_one_letter_page() -> None:
    """`literal@64#1`: `AA` is 27, not 0 — `B1` prints before `AA1`, so a pointer may name it."""
    assert _pointers(_contents("B1"), _story("AA1")) == ["AA1"]
    # And the other way round the page is behind the reader: the line keeps its row, no pointer.
    assert _pointers(_contents("AA1"), _story("B1")) == []


def test_two_pages_that_differ_only_in_letter_count_keep_their_order() -> None:
    """`literal@64#1`: `A2` is behind `AA2`; a remap of `ord(...) - 64` ties them."""
    # Both are Optional in the signature, so the test says what it assumes instead of letting the
    # type checker read `None > None` (pyrefly caught exactly that, 13 Dec).
    later, earlier = _page_order("AA2"), _page_order("A2")
    assert later is not None and earlier is not None and later > earlier
    assert _pointers(_contents("A2"), _story("AA2")) == ["AA2"]
    assert _pointers(_contents("AA2"), _story("A2")) == []


def test_a_page_is_not_ahead_of_itself() -> None:
    """`cmp@75#0`: `_is_later_page` excludes its own page by contract, not only by its caller."""
    assert _is_later_page("A2", "A2") is False
    assert _is_later_page("AA7", "AA7") is False
    # The rule still says yes to a page genuinely ahead, and no to one behind.
    assert _is_later_page("A2", "A1") is True
    assert _is_later_page("A1", "A2") is False
