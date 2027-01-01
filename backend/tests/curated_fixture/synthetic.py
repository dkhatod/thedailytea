"""Synthetic nights built from tiny tracked inputs, without the private corpus."""

from __future__ import annotations

import copy
import json
from collections.abc import Mapping
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any, Literal

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Frame, Style
from app.curated.editor import PRESETS
from app.curated.flow import compose
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit, edition, facts
from tests.curated_picture_fixtures import recast

INPUTS = Path(__file__).parent / "synthetic_nights.json"

Scene = Literal["desk", "media", "quiet", "phone"]
SCENES: tuple[Scene, ...] = ("desk", "media", "quiet", "phone")


@dataclass(frozen=True)
class SyntheticNight:
    """One composed synthetic night: inputs, editorial plan, page plan and frame."""

    scene: str
    editorial: EditorialPlan
    facts: Mapping[str, ItemFacts]
    style: Style
    frame_id: str
    page_plan: PagePlan

    @property
    def frame(self) -> Frame:
        return next(one for one in self.style.frames if one.frame_id == self.frame_id)

    def copy(self) -> SyntheticNight:
        return SyntheticNight(
            scene=self.scene,
            editorial=self.editorial.model_copy(deep=True),
            facts={key: value.model_copy(deep=True) for key, value in self.facts.items()},
            style=self.style,
            frame_id=self.frame_id,
            page_plan=self.page_plan.model_copy(deep=True),
        )


@cache
def _document() -> dict[str, Any]:
    return json.loads(INPUTS.read_text())


def scenes() -> tuple[Scene, ...]:
    return SCENES


def spec(scene: Scene) -> dict[str, Any]:
    """A copy of one scene's tiny tracked input."""
    raw = _document()["scenes"]
    name = scene
    while "extends" in raw[name]:
        name = raw[name]["extends"]
    resolved = copy.deepcopy(raw[name])
    if "frame" in raw[scene]:
        resolved["frame"] = raw[scene]["frame"]
    return resolved


def _item(entry: Mapping[str, Any]) -> ItemFacts:
    values = dict(entry)
    item_id = str(values.pop("id", values.pop("item_id", "")))
    url = values.pop("url", None)
    picture_url = values.pop("picture_url", None)
    built = facts(item_id, **values)
    update: dict[str, Any] = {}
    if url is not None:
        update["url"] = url
    if picture_url is not None and built.picture is not None:
        update["picture"] = recast(built.picture, url=picture_url)
    return built.model_copy(update=update) if update else built


@cache
def _built(scene: Scene, frame_id: str | None) -> SyntheticNight:
    chosen = spec(scene)
    chosen_frame = frame_id or str(chosen.get("frame", "a4"))
    chosen_style = load_style()
    items = tuple(_item(entry) for entry in chosen["items"])
    preset = PRESETS[str(chosen.get("preset", "Weekend"))]
    source_desks = dict(chosen.get("source_desks", {}))
    plan = edit(edition(*items, preset=preset, source_desks=source_desks))
    by_id = {item.item_id: item for item in items}
    pages = compose(style=chosen_style, plan=plan, facts=by_id, frame_id=chosen_frame)
    return SyntheticNight(
        scene=scene,
        editorial=plan,
        facts=by_id,
        style=chosen_style,
        frame_id=chosen_frame,
        page_plan=pages,
    )


def synthetic_night(
    scene: Scene, *, frame_id: str | None = None, style: Style | None = None
) -> SyntheticNight:
    """Compose one synthetic night in the requested frame."""
    if style is not None:
        chosen = spec(scene)
        chosen_frame = frame_id or str(chosen.get("frame", "a4"))
        items = tuple(_item(entry) for entry in chosen["items"])
        preset = PRESETS[str(chosen.get("preset", "Weekend"))]
        plan = edit(
            edition(*items, preset=preset, source_desks=dict(chosen.get("source_desks", {})))
        )
        by_id = {item.item_id: item for item in items}
        pages = compose(style=style, plan=plan, facts=by_id, frame_id=chosen_frame)
        return SyntheticNight(
            scene=scene,
            editorial=plan,
            facts=by_id,
            style=style,
            frame_id=chosen_frame,
            page_plan=pages,
        )
    return _built(scene, frame_id).copy()


def desk_night(*, frame_id: str | None = None, style: Style | None = None) -> SyntheticNight:
    return synthetic_night("desk", frame_id=frame_id, style=style)


def media_night(*, frame_id: str | None = None, style: Style | None = None) -> SyntheticNight:
    return synthetic_night("media", frame_id=frame_id, style=style)


def quiet_night(*, frame_id: str | None = None, style: Style | None = None) -> SyntheticNight:
    return synthetic_night("quiet", frame_id=frame_id, style=style)


def phone_night(*, style: Style | None = None) -> SyntheticNight:
    return synthetic_night("phone", style=style)
