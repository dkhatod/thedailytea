from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class JobState(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    DEAD = "dead"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class StateRule:
    destinations: frozenset[JobState]
    active: bool


_RULES: dict[JobState, StateRule] = {
    JobState.PENDING: StateRule(
        frozenset({JobState.RUNNING, JobState.DEAD, JobState.CANCELLED}), active=True
    ),
    JobState.RUNNING: StateRule(
        frozenset(
            {
                JobState.PENDING,
                JobState.SUCCEEDED,
                JobState.FAILED,
                JobState.DEAD,
                JobState.CANCELLED,
            }
        ),
        active=True,
    ),
    JobState.SUCCEEDED: StateRule(frozenset(), active=False),
    JobState.FAILED: StateRule(frozenset(), active=False),
    JobState.DEAD: StateRule(frozenset(), active=False),
    JobState.CANCELLED: StateRule(frozenset(), active=False),
}


def state_literal(state: JobState) -> str:
    return "'" + state.value.replace("'", "''") + "'"


def active_states() -> frozenset[JobState]:
    return frozenset(state for state, rule in _RULES.items() if rule.active)


def active_state_literals() -> str:
    return ", ".join(state_literal(state) for state, rule in _RULES.items() if rule.active)
