"""Scheduler timing policy settings: one typed home for lead and grace floor."""

from __future__ import annotations

from pydantic import BaseModel, Field


class SchedulerConfig(BaseModel):
    ingest_lead_time_minutes: int = Field(
        default=15,
        ge=0,
        description="How long before compose time ingest jobs are enqueued (§8).",
    )
    catchup_grace_minutes: int = Field(
        default=5,
        ge=0,
        description=(
            "Floor of the catch-up grace: a slot run within max(lead, grace) is on time; "
            "later is one catch-up edition."
        ),
    )
