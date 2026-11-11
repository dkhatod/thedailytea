"""Core table mirror for account appearance preferences."""

from sqlalchemy import Column, MetaData, Table, Text, Uuid

appearance_prefs = Table(
    "appearance_prefs",
    MetaData(),
    Column("user_id", Uuid, primary_key=True),
    Column("time_preference", Text, nullable=False),
)
