"""The edition cuts list: a cut row and the response that carries the page's cut stories.

Split out of `schemas/editions.py` when that module reached its 243-line budget (the reader-visible
owed-picture count needed two lines there). Re-exported by `app.schemas.editions`.
"""

from __future__ import annotations

from pydantic import BaseModel


class EditionCutEntry(BaseModel):
    section_key: str
    item_id: str | None = None
    item_version_id: str | None = None
    source_id: str | None = None
    title: str | None = None
    url: str | None = None
    reasons: list[dict[str, object]]


class EditionCutsResponse(BaseModel):
    items: list[EditionCutEntry]
