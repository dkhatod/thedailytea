"""Core table mirror for notebook account preferences."""

from sqlalchemy import Boolean, Column, Integer, MetaData, Table, Text, Uuid

notebook_prefs = Table(
    "notebook_prefs",
    MetaData(),
    Column("user_id", Uuid, primary_key=True),
    Column("theme", Text, nullable=False),
    Column("accent", Text, nullable=False),
    Column("font", Text, nullable=False),
    Column("size", Integer, nullable=False),
    Column("width", Text, nullable=False),
    Column("density", Text, nullable=False),
    Column("source_mode", Boolean, nullable=False),
)
