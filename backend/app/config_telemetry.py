"""Telemetry settings: one directory, one master switch, a kinds selector.

A typed model mixin keeps these fields on `Settings`, so they resolve from the
environment like the rest of the configuration (same split as
`config_connections.py`): the store holds job spans, HTTP request spans and
resource samples, so "performance" would only name a third of it.
"""

from __future__ import annotations

from pathlib import Path

from pydantic import AliasChoices, BaseModel, Field, field_validator

#: The path the visibility lake already reads (`lake._performance_dir`); one default
#: for the app, the worker, the API and the host lake.
DEFAULT_TELEMETRY_DIR = str(Path(__file__).resolve().parents[2] / "harness-local" / "performance")


def telemetry_on(settings: object) -> bool:
    """One predicate: the master switch is on and a directory is configured."""
    return bool(getattr(settings, "telemetry", True)) and bool(
        str(getattr(settings, "telemetry_dir", "") or "").strip()
    )


class TelemetryConfig(BaseModel):
    """Where local telemetry goes, whether it runs, and which kinds it writes."""

    telemetry: bool = Field(
        default=True,
        validation_alias=AliasChoices("TDT_TELEMETRY"),
        description=(
            "Master switch for the local telemetry recorder. On by default; false records "
            "nothing: no directory, thread, middleware or query listener."
        ),
    )
    telemetry_dir: str = Field(
        default=DEFAULT_TELEMETRY_DIR,
        validation_alias=AliasChoices(
            "TDT_TELEMETRY_DIR", "TDT_PERFORMANCE_DIR", "PERFORMANCE_DIR"
        ),
        description=(
            "Private owner-only directory for job spans, HTTP request spans and resource "
            "samples; defaults to the repo's gitignored harness-local/performance; empty "
            "disables recording."
        ),
    )
    telemetry_kinds: str = Field(
        default="",
        validation_alias=AliasChoices("TDT_TELEMETRY_KINDS"),
        description=(
            "Comma-separated kinds to record: jobs (job spans), http (request spans), "
            "resources (CPU/RSS samples); empty records all three."
        ),
    )

    @field_validator("telemetry_kinds")
    @classmethod
    def _kinds_are_known(cls, value: str) -> str:
        from app.telemetry_kinds import parse_kinds

        parse_kinds(value)
        return ",".join(part.strip().lower() for part in value.split(",") if part.strip())

    @property
    def telemetry_on(self) -> bool:
        """True when the master switch is on and a directory is configured."""
        return telemetry_on(self)
