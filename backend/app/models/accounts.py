from __future__ import annotations

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    LargeBinary,
    Numeric,
    PrimaryKeyConstraint,
    SmallInteger,
    Table,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID

from app.models import Base

users = Table(
    "users",
    Base,
    Column(
        "id",
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
        nullable=False,
    ),
    Column("username", Text, nullable=False),
    Column("password_hash", Text, nullable=False),
    Column("timezone", Text, nullable=False, server_default=text("'UTC'")),
    Column("role", Text, nullable=False, server_default=text("'user'")),
    Column("fetch_policy", Text, nullable=False, server_default=text("'safe'")),
    Column("fetch_policy_warning_version", Text),
    Column("fetch_policy_acknowledged_at", DateTime(timezone=True)),
    Column("onboarded_at", DateTime(timezone=True)),
    Column("disabled_at", DateTime(timezone=True)),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    PrimaryKeyConstraint("id", name="users_pkey"),
    UniqueConstraint("username", name="users_username_key"),
    CheckConstraint(
        "username ~ '^[a-z0-9_]{3,}$' AND username <> 'admin'", name="users_username_format"
    ),
    CheckConstraint("role IN ('user', 'admin')", name="users_role_check"),
    CheckConstraint("timezone <> ''", name="users_timezone_check"),
    CheckConstraint("fetch_policy IN ('safe', 'stealth')", name="users_fetch_policy_known"),
    CheckConstraint(
        "fetch_policy <> 'stealth' OR"
        " (fetch_policy_warning_version = 'stealth-fetch-v1'"
        " AND fetch_policy_acknowledged_at IS NOT NULL)",
        name="users_fetch_policy_ack_required",
    ),
)

sessions = Table(
    "sessions",
    Base,
    Column(
        "id",
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
        nullable=False,
    ),
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("token_hash", LargeBinary(), nullable=False),
    Column("expires_at", DateTime(timezone=True), nullable=False),
    Column("last_seen_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    PrimaryKeyConstraint("id", name="sessions_pkey"),
    UniqueConstraint("token_hash", name="sessions_token_hash_key"),
    ForeignKeyConstraint(
        ["user_id"], ["users.id"], name="sessions_user_id_fkey", ondelete="CASCADE"
    ),
)

auth_throttle = Table(
    "auth_throttle",
    Base,
    Column("scope", Text, nullable=False),
    Column("key", Text, nullable=False),
    Column("window_start", DateTime(timezone=True), nullable=False),
    Column("attempts", Integer, nullable=False, server_default=text("0")),
    PrimaryKeyConstraint("scope", "key", "window_start", name="auth_throttle_pkey"),
    CheckConstraint("attempts >= 0", name="auth_throttle_attempts_nonneg"),
)

appearance_prefs = Table(
    "appearance_prefs",
    Base,
    Column("user_id", UUID(as_uuid=True), primary_key=True, nullable=False),
    Column("time_preference", Text, nullable=False),
    ForeignKeyConstraint(
        ["user_id"], ["users.id"], name="appearance_prefs_user_id_fkey", ondelete="CASCADE"
    ),
    CheckConstraint(
        "time_preference IN ('auto', 'day', 'night')", name="appearance_prefs_time_known"
    ),
)

weather_prefs = Table(
    "weather_prefs",
    Base,
    Column("user_id", UUID(as_uuid=True), primary_key=True, nullable=False),
    Column("location_version", Integer),
    Column("label", Text),
    Column("latitude", Numeric(5, 2)),
    Column("longitude", Numeric(5, 2)),
    Column("unit", Text, nullable=False),
    Column("mode", Text, nullable=False, server_default=text("'manual'")),
    ForeignKeyConstraint(
        ["user_id"], ["users.id"], name="weather_prefs_user_id_fkey", ondelete="CASCADE"
    ),
    CheckConstraint("unit IN ('F', 'C')", name="weather_prefs_unit_known"),
    CheckConstraint("mode IN ('manual', 'device')", name="weather_prefs_mode_known"),
    CheckConstraint(
        "location_version IS NOT NULL OR mode = 'manual'", name="weather_prefs_mode_location"
    ),
    CheckConstraint(
        "(location_version IS NULL AND label IS NULL AND latitude IS NULL AND longitude IS NULL) "
        "OR (location_version IS NOT NULL AND location_version = 1 AND label IS NOT NULL "
        "AND length(label) BETWEEN 1 AND 200 AND latitude IS NOT NULL "
        "AND latitude BETWEEN -90 AND 90 AND longitude IS NOT NULL "
        "AND longitude BETWEEN -180 AND 180)",
        name="weather_prefs_location_valid",
    ),
)

music_follows = Table(
    "music_follows",
    Base,
    Column("user_id", UUID(as_uuid=True), primary_key=True, nullable=False),
    Column("schema_version", Integer, nullable=False, server_default=text("1")),
    Column(
        "artists",
        JSONB,
        nullable=False,
        server_default=text("'[]'::jsonb"),
    ),
    ForeignKeyConstraint(
        ["user_id"], ["users.id"], name="music_follows_user_id_fkey", ondelete="CASCADE"
    ),
    CheckConstraint("schema_version = 1", name="music_follows_schema_one"),
    CheckConstraint("jsonb_typeof(artists) = 'array'", name="music_follows_artists_array"),
)

reader_prefs = Table(
    "reader_prefs",
    Base,
    Column("user_id", UUID(as_uuid=True), primary_key=True, nullable=False),
    Column("pace", Text, nullable=False, server_default=text("'paper'")),
    Column("pages", SmallInteger, nullable=False, server_default=text("2")),
    Column("text_size_px", Numeric(4, 1), nullable=False, server_default=text("17.0")),
    Column("turn", Text, nullable=False, server_default=text("'slide'")),
    Column("motion", Text, nullable=False, server_default=text("'auto'")),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    ForeignKeyConstraint(
        ["user_id"], ["users.id"], name="reader_prefs_user_id_fkey", ondelete="CASCADE"
    ),
    CheckConstraint("pace IN ('paper', 'magazine')", name="reader_prefs_pace_known"),
    CheckConstraint("pages IN (1, 2)", name="reader_prefs_pages_one_or_two"),
    CheckConstraint(
        "text_size_px >= 14 AND text_size_px <= 26", name="reader_prefs_text_size_range"
    ),
    CheckConstraint("turn IN ('none', 'slide')", name="reader_prefs_turn_known"),
    CheckConstraint("motion IN ('auto', 'reduce')", name="reader_prefs_motion_known"),
)

notebook_prefs = Table(
    "notebook_prefs",
    Base,
    Column("user_id", UUID(as_uuid=True), primary_key=True, nullable=False),
    Column("theme", Text, nullable=False, server_default=text("'light'")),
    Column("accent", Text, nullable=False, server_default=text("'default'")),
    Column("font", Text, nullable=False, server_default=text("'serif'")),
    Column("size", Integer, nullable=False, server_default=text("19")),
    Column("width", Text, nullable=False, server_default=text("'focused'")),
    Column("density", Text, nullable=False, server_default=text("'comfortable'")),
    Column("source_mode", Boolean, nullable=False, server_default=text("false")),
    ForeignKeyConstraint(
        ["user_id"], ["users.id"], name="notebook_prefs_user_id_fkey", ondelete="CASCADE"
    ),
    CheckConstraint("theme IN ('light', 'sepia', 'night')", name="notebook_prefs_theme_known"),
    CheckConstraint(
        "accent IN ('default', 'blue', 'sage', 'plum')", name="notebook_prefs_accent_known"
    ),
    CheckConstraint("font IN ('serif', 'sans', 'mono')", name="notebook_prefs_font_known"),
    CheckConstraint("size BETWEEN 15 AND 25", name="notebook_prefs_size_range"),
    CheckConstraint("width IN ('focused', 'full')", name="notebook_prefs_width_known"),
    CheckConstraint("density IN ('comfortable', 'compact')", name="notebook_prefs_density_known"),
)


Index("sessions_user_id_idx", sessions.c.user_id)
Index("sessions_expires_at_idx", sessions.c.expires_at)
Index("auth_throttle_window_start_idx", auth_throttle.c.window_start)
