from __future__ import annotations

from dataclasses import dataclass

from app.services.job_states import (
    _RULES,
)
from app.services.job_states import (
    JobState as JobState,
)
from app.services.job_states import active_state_literals as active_state_literals
from app.services.job_states import active_states as active_states
from app.services.job_states import state_literal as state_literal


@dataclass(frozen=True)
class Transition:
    source: JobState
    destination: JobState

    @property
    def source_literal(self) -> str:
        return state_literal(self.source)


def transition(source: JobState, destination: JobState) -> Transition:
    validate_transition(source, destination)
    return Transition(source, destination)


def validate_transition(source: JobState, destination: JobState) -> None:
    if destination not in _RULES[source].destinations:
        raise ValueError(f"Illegal job transition: {source} -> {destination}")
