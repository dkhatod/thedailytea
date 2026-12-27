"""Plan schema and renderer version identifiers shared by contracts and artifacts."""

from __future__ import annotations

from .common import SCHEMA_VERSION

PLAN_SCHEMA_VERSION = int(SCHEMA_VERSION)
RENDERER_VERSION = f"page-plan/{SCHEMA_VERSION}"
