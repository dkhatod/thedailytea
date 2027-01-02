"""The declared-facts refusal type and field naming, shared by facts validation."""

from __future__ import annotations

import re

from .common import Reason

FIELD_RE = re.compile(r"^[a-z_][a-z0-9_]*$")


class DeclaredFactsError(ValueError):
    """A payload.facts refusal with a closed code, block and field; never item content."""

    def __init__(self, code: str, *, block: str = "facts", field: str = "") -> None:
        self.code = code
        self.block = block
        self.field = field
        where = f"{block}.{field}" if field else block
        super().__init__(f"{code}: {where}")

    @property
    def params(self) -> dict[str, str]:
        values = {"block": self.block}
        if self.field:
            values["field"] = self.field
        return values

    def reason(self) -> Reason:
        return Reason(kind="facts", code=self.code, params=self.params)


def field_name(value: object) -> str:
    return value if isinstance(value, str) and FIELD_RE.fullmatch(value) else "unknown"


def refuse(code: str, block: str, field: str = "") -> DeclaredFactsError:
    return DeclaredFactsError(code, block=block, field=field)
