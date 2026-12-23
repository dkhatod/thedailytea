"""How one frame sets the paper's type: its own role table, not a factor."""

from __future__ import annotations

from pydantic import Field

from .common import CuratedModel
from .type_spec import TypeSpec


class TypeScale(CuratedModel):
    """How a frame sets the paper's type: its own role table, not a factor (§12).

    A phone is not a smaller A4. The old model was one factor per family (93 % text, 75 %
    display), and every phone drift came from that factor: a 342 px column read from further
    away is a different setting, not a scaled one. The token sheet states a cell per role per
    device; a non-A4 frame carries that table here and `spec()` answers with it. An empty
    table is A4, which sets the style's own roles, so a hand-built fixture is unchanged.
    """

    roles: dict[str, TypeSpec] = Field(
        default_factory=dict,
        description="The frame's role table: `{}` on A4, the device's cells on a phone.",
    )
    text: float = Field(default=1.0, gt=0, le=1.5)
    display: float = Field(default=1.0, gt=0, le=1.5)

    def of(self, family: str) -> float:
        """The factor a frame's table leaves at 1: a lead head's fit steps are the only user."""
        return self.display if family == "display" else self.text

    def spec(self, role: str, base: TypeSpec) -> TypeSpec:
        """This frame's cell for a role, else the style's own (which is the A4 cell)."""
        return self.roles.get(role, base)

    def scaled(self, step: float) -> TypeScale:
        """The same table with every measurement multiplied: a bounded fit step (§7.5)."""
        if not self.roles:
            return TypeScale(text=round(self.text * step, 4), display=round(self.display * step, 4))
        return TypeScale(
            roles={
                name: spec.model_copy(
                    update={
                        "size_px": round(spec.size_px * step, 2),
                        "line_px": round(spec.line_px * step, 2),
                    }
                )
                for name, spec in self.roles.items()
            },
            text=round(self.text * step, 4),
            display=round(self.display * step, 4),
        )
