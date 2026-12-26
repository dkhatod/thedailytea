"""Cross-row style validators that need the whole contract: boards, effects and faces."""

from __future__ import annotations

from typing import Any

from .effect_recipe import EffectRecipeSheet
from .faces import check_faces
from .primitive_walk import walk_primitives


def check_board_presets(style: Any) -> None:
    known = set(style.board_presets)
    for row in style.topic_looks:
        if row.look not in {one.look_id for one in style.looks}:
            raise ValueError(
                f"styles/magazine/looks.json: `topic_looks` gives {row.topic!r} a Look "
                f"`{row.look}` the file does not state; Fix: name a Look id, or add that row."
            )
    for look in style.looks:
        if look.board_preset not in (None, *known):
            raise ValueError(
                f"looks.json: `{look.look_id}` names a board preset "
                f"`{look.board_preset}` that forms.json `board_presets` does not state; "
                f"allowed: {', '.join(sorted(known)) or 'none'}"
            )
    for name, block in style.blocks.items():
        for primitive in walk_primitives(block.primitives):
            if primitive.type == "board" and primitive.preset not in (None, *known):
                raise ValueError(
                    f"blocks.json: `{name}` names a board preset `{primitive.preset}` that "
                    f"forms.json `board_presets` does not state; allowed: "
                    f"{', '.join(sorted(known)) or 'none'}"
                )


def check_effects(style: Any) -> None:
    EffectRecipeSheet(effect_recipes=dict(style.effect_recipes)).check_blocks(dict(style.blocks))


def check_faces_hold(style: Any) -> None:
    check_faces(style.fonts, style.faces)


def check_block_type_roles(style: Any) -> None:
    known = set(style.types)
    allowed = ", ".join(sorted(known))
    for name, block in style.blocks.items():
        for primitive in walk_primitives(block.primitives):
            if primitive.type == "text" and primitive.style not in (None, *known):
                raise ValueError(
                    f"blocks.json: blocks[{name!r}] text style {primitive.style!r} is not a "
                    f"stated type role; allowed: {allowed}; Fix: name a type role the style "
                    f"states in tokens.json or add that role to the style's types."
                )
