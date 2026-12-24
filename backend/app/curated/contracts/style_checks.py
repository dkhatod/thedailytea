"""Cross-row style validators that need the whole contract: boards, effects and faces."""

from __future__ import annotations

from typing import Any

from .coming_up import COMING_UP_KINDS
from .effect_recipe import EffectRecipeSheet
from .faces import check_faces
from .form_route import passes_predicate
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


def check_block_roles(style: Any) -> None:
    roles = sorted(style.types)
    for name, block in style.blocks.items():
        for primitive in walk_primitives(block.primitives):
            if primitive.type != "text":
                continue
            role = primitive.style or "body"
            if role in style.types:
                continue
            raise ValueError(
                f"styles/magazine/blocks.json: blocks[{name!r}] text style {role!r} is not a "
                f"type role in this style; allowed: {', '.join(roles) or 'none'}; "
                "Fix: name a type role the style's rows state (for example body, label, meta)."
            )


def check_listing_claims(style: Any) -> None:
    for row in style.desks:
        spec = style.formats.get(row.format)
        if spec is None or spec.listing_days is None:
            continue
        for predicate in row.claim:
            if predicate.path != "facts.kind":
                continue
            if not any(passes_predicate(predicate, kind) for kind in COMING_UP_KINDS):
                continue
            raise ValueError(
                f"styles/magazine/desks.json: desks[{row.id!r}].claim matches kind(s) "
                f"{', '.join(COMING_UP_KINDS)} on format {row.format!r} with "
                f"listing_days={spec.listing_days}; those kinds print in the end panel's "
                "Coming up, not as desk listing rows; allowed: claim a dated kind such as "
                "facts.kind == 'event', or drop listing_days/group_by; "
                "Fix: change the desk claim to lawful listing material or remove the "
                "listing format from this desk."
            )
