"""One owned scheduler policy: lead, catch-up grace, and on-time boundaries.

The scheduler and the worker ask this object, never scattered constants, whether
a slot is on time, when a scheduled compose becomes a catch-up, and how long
ingest runs before its slot.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

DEFAULT_LEAD = timedelta(minutes=15)
DEFAULT_GRACE_FLOOR = timedelta(minutes=5)


@dataclass(frozen=True)
class SchedulerPolicy:
    lead: timedelta = DEFAULT_LEAD
    grace_floor: timedelta = DEFAULT_GRACE_FLOOR

    @property
    def grace(self) -> timedelta:
        """How late a slot may start and still count as on time."""
        return max(self.lead, self.grace_floor)

    def is_on_time(self, slot: datetime, now: datetime) -> bool:
        """Exact boundary is on time; one second past the grace is catch-up."""
        return now - slot <= self.grace

    def effective_trigger(self, trigger: str, *, slot: datetime | None, now: datetime) -> str:
        """A scheduled run past the grace is a catch-up; other triggers keep their name."""
        if trigger == "schedule" and slot is not None and not self.is_on_time(slot, now):
            return "catchup"
        return trigger

    @classmethod
    def from_settings(cls, settings: object) -> SchedulerPolicy:
        lead = int(getattr(settings, "ingest_lead_time_minutes", 15))
        floor = int(getattr(settings, "catchup_grace_minutes", 5))
        return cls(lead=timedelta(minutes=lead), grace_floor=timedelta(minutes=floor))


DEFAULT_POLICY = SchedulerPolicy()
