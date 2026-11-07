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


_TRANSITIONS: dict[JobState, frozenset[JobState]] = {
    JobState.PENDING: frozenset({JobState.RUNNING, JobState.DEAD}),
    JobState.RUNNING: frozenset(
        {JobState.PENDING, JobState.SUCCEEDED, JobState.FAILED, JobState.DEAD}
    ),
    JobState.SUCCEEDED: frozenset(),
    JobState.FAILED: frozenset(),
    JobState.DEAD: frozenset(),
}


@dataclass(frozen=True)
class Transition:
    source: JobState
    destination: JobState

    @property
    def source_literal(self) -> str:
        """A fixed SQL literal, needed for PostgreSQL partial-index predicates."""
        return "'" + self.source.value.replace("'", "''") + "'"


def transition(source: JobState, destination: JobState) -> Transition:
    validate_transition(source, destination)
    return Transition(source, destination)


def validate_transition(source: JobState, destination: JobState) -> None:
    """Reject an undeclared edge; the database must enforce the source state."""
    if destination not in _TRANSITIONS[source]:
        raise ValueError(f"Illegal job transition: {source} -> {destination}")
