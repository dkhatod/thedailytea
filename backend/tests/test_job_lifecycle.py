"""The job state graph has no undeclared transitions."""

from itertools import product

import pytest

from app.services.job_lifecycle import (
    JobState,
    active_state_literals,
    active_states,
    transition,
    validate_transition,
)


def test_active_state_literals_match_active_dedupe_states() -> None:
    assert active_states() == frozenset({JobState.PENDING, JobState.RUNNING})
    assert active_state_literals() == "'pending', 'running'"


def test_transition_supplies_sql_source_and_destination() -> None:
    edge = transition(JobState.PENDING, JobState.RUNNING)
    assert edge.source_literal == "'pending'"
    assert edge.destination == JobState.RUNNING


def test_transition_rejects_undeclared_edge() -> None:
    with pytest.raises(ValueError):
        transition(JobState.FAILED, JobState.RUNNING)


ALLOWED = {
    (JobState.PENDING, JobState.RUNNING),
    (JobState.PENDING, JobState.DEAD),
    (JobState.RUNNING, JobState.PENDING),
    (JobState.RUNNING, JobState.SUCCEEDED),
    (JobState.RUNNING, JobState.FAILED),
    (JobState.RUNNING, JobState.DEAD),
    (JobState.PENDING, JobState.CANCELLED),
    (JobState.RUNNING, JobState.CANCELLED),
}


@pytest.mark.parametrize(("source", "destination"), list(product(JobState, repeat=2)))
def test_transition_graph_is_closed(source: JobState, destination: JobState) -> None:
    if (source, destination) in ALLOWED:
        validate_transition(source, destination)
    else:
        with pytest.raises(ValueError):
            validate_transition(source, destination)
