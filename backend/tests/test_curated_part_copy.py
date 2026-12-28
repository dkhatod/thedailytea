"""Part copies match dataclasses.replace without rerunning its many-field init."""

from __future__ import annotations

import dataclasses

import pytest

from app.curated.flow.block_parts import Part, copy_part

_PART = Part(
    type="rule", role="rule", tone="ink", cut="", size_px=0, line_px=0, w_px=10, height_px=1
)


def test_copy_part_matches_replace_and_refuses_unknown_fields() -> None:
    changed = copy_part(_PART, x_px=3, y_px=4, item_id="i1")
    assert changed == dataclasses.replace(_PART, x_px=3, y_px=4, item_id="i1")
    assert changed is not _PART
    with pytest.raises(TypeError):
        copy_part(_PART, no_such_field=1)


def test_copy_part_does_not_call_the_dataclass_init(monkeypatch) -> None:
    def refuse(*args, **kwargs):
        raise AssertionError("Part.__init__ ran")

    monkeypatch.setattr(Part, "__init__", refuse)
    assert copy_part(_PART, w_px=20).w_px == 20
