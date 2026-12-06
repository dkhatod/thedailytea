"""A short page may share within a desk, but not across desk boundaries."""

from dataclasses import replace

from tests.test_curated_pour import at, box, section


def _page_locations(second_desk: str) -> tuple[set[int], set[int]]:
    first = replace(section(box(120, item_id="one", group_id="rundown:one")), desk_id="desk-a")
    second = replace(
        section(box(120, item_id="two", group_id="rundown:two")),
        desk_id=second_desk,
        starts_page=True,
    )
    pages = at(first, second).pages

    def pages_of(item: str) -> set[int]:
        return {
            page.n
            for page in pages
            if any(primitive.item_id == item for primitive in page.primitives)
        }

    return pages_of("one"), pages_of("two")


def test_a_hollow_page_cannot_pull_up_another_desk() -> None:
    first, second = _page_locations("desk-b")
    assert first and second and first.isdisjoint(second)


def test_a_hollow_page_can_still_share_with_its_own_desk() -> None:
    first, second = _page_locations("desk-a")
    assert first == second and first
