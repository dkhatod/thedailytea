"""Investigate the Contents/placement feedback before choosing an algorithm.

These are conditional solver inputs, not a claim that the service selects both
at once or that either result is the required outcome.
"""

from app.composition.arrange import Block, Section
from app.composition.layout import PageGeometry
from app.composition.plan import solve
from app.composition.typography import TypeSpec
from tests.test_layout_pages import _story


def test_contents_pointer_can_make_a_later_claim_self_consistent() -> None:
    story = _story(250)
    results = []
    for include_later in (False, True):
        sections = [
            Section(
                "front",
                (
                    Block("main", (story,), style="lead"),
                    Block(
                        "contents",
                        (story,) if include_later else (),
                        look="contents",
                        from_sections=("later",),
                    ),
                ),
            ),
            Section("later", (Block("news", (story,) if include_later else (), style="story"),)),
        ]
        results.append(solve(sections=sections, geometry=PageGeometry(), type_spec=TypeSpec()))

    assert [(p.block_key, p.page) for p in results[0].placements] == [("main", "A1")]
    assert [(p.block_key, p.page) for p in results[1].placements] == [
        ("contents", "A1"),
        ("news", "B1"),
    ]
    assert [(c.code, c.params.get("reason")) for c in results[1].cuts] == [
        ("cut_moved_for_space", "front_page")
    ]
