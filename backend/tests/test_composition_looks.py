"""The look registry and its resolution (§5, §7, §14 T1).

T1 changes no composed byte: the walk still resolves a role, and the new looks
print nothing until TASK-DK0093. What these tests pin is the table and the
deterministic resolution the walk adopts then.
"""

from __future__ import annotations

import pytest

from app.composition.looks import (
    LOOKS,
    Resolution,
    allowed_looks,
    default_look,
    resolve_look,
)
from app.composition.measure import ROLES, Role, role_name


def test_legacy_layout_resolves_type_default() -> None:
    """A layout with no look key takes the type default and says so."""
    assert resolve_look(12, ["article"]) == Resolution(look="story", chosen_by="type_default")
    assert resolve_look(6, ["event"]) == Resolution(look="agenda", chosen_by="type_default")
    assert resolve_look(6, ["podcast"]) == Resolution(look="row", chosen_by="type_default")
    assert resolve_look(6, ["some_plugin_type"]) == Resolution(
        look="brief", chosen_by="type_default"
    )


def test_unknown_look_name_falls_back_to_the_type_default() -> None:
    """A hand-written or removed look name is ignored, not raised."""
    assert resolve_look(12, ["article"], look="hologram").chosen_by == "type_default"


def test_reader_choice_wins() -> None:
    assert resolve_look(12, ["article"], look="brief") == Resolution(
        look="brief", chosen_by="reader"
    )


def test_automatic_uses_the_arrangements_choice() -> None:
    assert resolve_look(12, ["article"], look="auto", automatic="tile") == Resolution(
        look="tile", chosen_by="automatic"
    )
    # No arrangement picked yet: Automatic is the type default.
    assert resolve_look(12, ["article"], look="auto").chosen_by == "type_default"


def test_look_narrows_when_span_too_small() -> None:
    """A story below six columns prints as a brief and says why."""
    assert resolve_look(4, ["article"], look="story") == Resolution(
        look="brief", chosen_by="reader", adjusted_from="story", because="too_narrow"
    )


def test_narrowing_never_widens_and_stops_at_the_floor() -> None:
    """`line` is the floor; nothing below it can narrow further."""
    assert resolve_look(4, ["track"], look="line") == Resolution(
        look="line", chosen_by="reader"
    )
    assert LOOKS["line"].narrower is None
    for look in LOOKS.values():
        if look.narrower is not None:
            assert LOOKS[look.narrower].min_span <= look.min_span


def test_a_role_rule_beats_a_reader_choice() -> None:
    """A lead prints as a story whatever a layout says (lesson 120b6cb4)."""
    assert resolve_look(12, ["article"], look="tile", style="lead") == Resolution(
        look="story", chosen_by="reader", adjusted_from="tile", because="role"
    )


def test_rail_never_holds_a_tile() -> None:
    """An authored rail is never a covers grid, even at full span."""
    resolved = resolve_look(12, ["track"], look="tile", style="rail")
    assert resolved.look == "row"
    assert resolved.because == "role"


def test_allowed_looks_is_the_intersection_and_never_empty() -> None:
    # Every type also allows a contents line: a pointer needs only a title,
    # which every item carries (ADR-0045 §1).
    assert allowed_looks(["article"]) == frozenset({"story", "brief", "line", "contents"})
    assert allowed_looks(["article", "event"]) == frozenset({"line", "contents"})
    assert allowed_looks(["photo"]) == frozenset({"tile", "contents"})
    assert "line" in allowed_looks(["photo", "some_plugin_type"])
    assert allowed_looks([]) == frozenset({"brief", "line", "row", "contents"})


def test_default_look_uses_the_first_selected_type() -> None:
    assert default_look(["event", "article"]) == "agenda"
    assert default_look(["article", "event"]) == "story"
    assert default_look([]) == "brief"


def test_every_look_name_matches_its_key() -> None:
    for name, look in LOOKS.items():
        assert look.name == name


def test_every_default_and_allowed_look_exists() -> None:
    from app.composition.looks import ALLOWED_LOOKS, DEFAULT_LOOKS

    assert set(DEFAULT_LOOKS.values()) <= set(LOOKS)
    for allowed in ALLOWED_LOOKS.values():
        assert allowed <= set(LOOKS)


def test_roles_are_name_keyed() -> None:
    """A role carries its own name; an equal constructed role is not renamed."""
    assert role_name(ROLES["lead"]) == "lead"
    assert role_name(ROLES["panel"]) == "panel"
    lead = ROLES["lead"]
    equal = Role(
        title_px=lead.title_px,
        title_leading=lead.title_leading,
        plate_aspect=lead.plate_aspect,
        kicker=True,
    )
    assert equal == lead
    assert role_name(equal) == "lead"
    assert role_name(Role()) == "story"


@pytest.mark.parametrize("role", sorted(ROLES))
def test_each_role_answers_with_its_key(role: str) -> None:
    assert role_name(ROLES[role]) == role
