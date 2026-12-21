"""The dry run that must precede any default-tag change (docs/composition-engine.md)."""

from __future__ import annotations

import uuid

from app.services.source_tags import LEGACY_SUFFIX, plan_tag_changes

A = uuid.uuid4()
B = uuid.uuid4()
C = uuid.uuid4()


def test_a_declared_kind_is_added_and_nothing_else_moves() -> None:
    changes = plan_tag_changes([(A, "channel", ("youtube",))], {A: ("video",)})

    (change,) = changes
    assert change.added == ("video",)
    assert change.converted == ()
    assert change.after == ("youtube", "video")
    assert change.changed


def test_a_colliding_custom_tag_becomes_a_label_that_keeps_its_word() -> None:
    # The reader's own word `video`, on a source whose plugin emits articles.
    changes = plan_tag_changes([(A, "mixed", ("video", "article"))], {A: ("article",)})

    (change,) = changes
    assert change.converted == ("video",)
    assert change.after == (f"video{LEGACY_SUFFIX}", "article")
    # The declared kind is already present, so nothing is added twice.
    assert change.added == ()


def test_a_custom_label_that_is_not_a_kind_word_is_untouched() -> None:
    changes = plan_tag_changes([(A, "local", ("local-news", "video"))], {A: ("video",)})

    (change,) = changes
    assert change.converted == ()
    assert change.after == ("local-news", "video")


def test_a_label_collision_gets_a_distinct_name() -> None:
    changes = plan_tag_changes(
        [(A, "mixed", ("video", f"video{LEGACY_SUFFIX}"))], {A: ("article",)}
    )

    (change,) = changes
    assert change.after == (f"video{LEGACY_SUFFIX}-1", f"video{LEGACY_SUFFIX}", "article")


def test_the_plan_is_deterministic_and_ordered_by_alias() -> None:
    sources: list[tuple[uuid.UUID, str, tuple[str, ...]]] = [
        (B, "beta", ("video",)),
        (A, "alpha", ()),
        (C, "gamma", ("x",)),
    ]
    declared: dict[uuid.UUID, tuple[str, ...]] = {
        A: ("article",),
        B: ("article",),
        C: (),
    }

    first = plan_tag_changes(sources, declared)
    second = plan_tag_changes(sources[::-1], declared)

    assert [one.alias for one in first] == ["alpha", "beta", "gamma"]
    assert first == second


def test_a_source_with_no_changes_reports_no_change() -> None:
    changes = plan_tag_changes([(A, "steady", ("substack", "article"))], {A: ("article",)})

    (change,) = changes
    assert not change.changed
    assert change.after == change.before
