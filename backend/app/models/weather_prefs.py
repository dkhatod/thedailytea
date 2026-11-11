"""Core table mirror for account weather preferences."""

from sqlalchemy import Column, Integer, MetaData, Numeric, Table, Text, Uuid

weather_prefs = Table(
    "weather_prefs",
    MetaData(),
    Column("user_id", Uuid, primary_key=True),
    Column("location_version", Integer),
    Column("label", Text),
    Column("latitude", Numeric(5, 2)),
    Column("longitude", Numeric(5, 2)),
    Column("unit", Text, nullable=False),
    Column("mode", Text, nullable=False),
)
