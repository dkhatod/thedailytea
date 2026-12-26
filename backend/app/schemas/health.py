"""Response model for the readiness probe (`app.main.create_app`)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class ReadyzResponse(BaseModel):
    """The readiness body: database reachability, migration head and status."""

    database: bool
    migration_head: str | None
    status: Literal["ok", "degraded"]
