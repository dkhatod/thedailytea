"""The nightly binding guard: a picture may not print without its story's headline.

The base engine's suite plates printed three pictures with only `[n]` credit lines under
them. This rule reads the printed plan, not the exhibit's intent: a picture and a title
must stand in the same group on the same page. A valid story card is the positive control.
"""

from __future__ import annotations

from app.curated.critic import rules as critic
from tests.test_curated_critic_fixture import LEFT, TOP, page, picture, plenty, text, world_of


def test_an_orphan_picture_fails_with_a_structured_reason() -> None:
    """A group with a picture and a `[1] title` credit still has no headline."""
    world = world_of(
        [
            page(
                1,
                [
                    picture(LEFT, TOP, 280, 180).model_copy(
                        update={"item_id": "story-1", "group_id": "rundown:desk:news:1"}
                    ),
                    text(
                        LEFT,
                        TOP + 200,
                        role="credit",
                        words="[1] A headline · 6 min read",
                        item_id="story-1",
                        group_id="rundown:desk:news:1",
                    ),
                ],
            ),
            plenty(2),
        ]
    )
    rows = [row for row in critic.RULES["picture_binding"](world.context)]
    assert len(rows) == 1
    row = rows[0]
    assert row.code == "picture_binding.unbound"
    assert row.page == 1
    assert row.params["item"] == "story-1"
    assert row.finding.kind == "limit"


def test_a_bound_story_card_passes() -> None:
    """The same picture with its own title in the group is the valid case."""
    world = world_of(
        [
            page(
                1,
                [
                    picture(LEFT, TOP, 280, 180).model_copy(
                        update={"item_id": "story-1", "group_id": "rundown:desk:news:1"}
                    ),
                    text(
                        LEFT,
                        TOP + 200,
                        role="title",
                        words="A headline worth reading",
                        item_id="story-1",
                        group_id="rundown:desk:news:1",
                    ),
                ],
            ),
            plenty(2),
        ]
    )
    assert critic.RULES["picture_binding"](world.context) == []
