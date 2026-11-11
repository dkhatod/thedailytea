"""Legal job state transitions, independent of worker execution.

Database updates must also guard the expected source state and claim ownership.
"""

from dataclasses import dataclass
from enum import StrEnum


class JobState(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    DEAD = "dead"


@dataclass(frozen=True)
class StateRule:
    destinations: frozenset[JobState]
    active: bool


_RULES: dict[JobState, StateRule] = {
    JobState.PENDING: StateRule(frozenset({JobState.RUNNING, JobState.DEAD}), active=True),
    JobState.RUNNING: StateRule(
        frozenset({JobState.PENDING, JobState.SUCCEEDED, JobState.FAILED, JobState.DEAD}),
        active=True,
    ),
    JobState.SUCCEEDED: StateRule(frozenset(), active=False),
    JobState.FAILED: StateRule(frozenset(), active=False),
    JobState.DEAD: StateRule(frozenset(), active=False),
}


def state_literal(state: JobState) -> str:
    """Quote an internally declared state for fixed partial-index predicates."""
    return "'" + state.value.replace("'", "''") + "'"


def active_states() -> frozenset[JobState]:
    """Return the states that hold a job's deduplication key."""
    return frozenset(state for state, rule in _RULES.items() if rule.active)


def active_state_literals() -> str:
    """Return the declared active states in stable graph order."""
    return ", ".join(state_literal(state) for state, rule in _RULES.items() if rule.active)


@dataclass(frozen=True)
class Transition:
    source: JobState
    destination: JobState

    @property
    def source_literal(self) -> str:
        """A fixed SQL literal, needed for PostgreSQL partial-index predicates."""
        return state_literal(self.source)


def transition(source: JobState, destination: JobState) -> Transition:
    validate_transition(source, destination)
    return Transition(source, destination)


def validate_transition(source: JobState, destination: JobState) -> None:
    """Reject an undeclared edge; the database must enforce the source state."""
    if destination not in _RULES[source].destinations:
        raise ValueError(f"Illegal job transition: {source} -> {destination}")
