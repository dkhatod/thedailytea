from __future__ import annotations

from sqlalchemy import Boolean, CheckConstraint, Column, DateTime, Table, Text, text
from sqlalchemy.dialects.postgresql import JSONB

from app.models import Base

plugins = Table(
    "plugins",
    Base,
    Column("id", Text, primary_key=True, nullable=False),
    Column("version", Text, nullable=False),
    Column("manifest", JSONB, nullable=False),
    Column("loaded", Boolean, nullable=False),
    Column("error", Text),
    Column("scanned_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    CheckConstraint("jsonb_typeof(manifest) = 'object'", name="plugins_manifest_check"),
)
