"""The production solver under its own default policy.

The workbench's `production-solver` control passes `allow_ceiling_loss=True`, which
is a study: it keeps composing past a section ceiling and reports what it cut. This
control passes nothing. A section whose material cannot fit makes the solver refuse
the whole paper, and that refusal is the honest comparison point, because it is
exactly what a reader of today's composer would get on this material.

A green page count from the forced-partial control says the solver *can* be pushed
to print a partial paper. It says nothing about what production publishes, and
comparing the two without this control would quietly credit the study's cuts to the
composer.
"""

from __future__ import annotations

from composition_workbench.model import Scenario
from composition_workbench.results import ExperimentResult

from .baseline import solve

NAME = "production-default"

LABEL = "Production solver (default policy)"

CAVEAT = (
    "Runs today's solver with its own ceiling policy on the same selected material, "
    "then draws nothing if it refuses. A refusal here is the production outcome, not "
    "a workbench failure: the paper this material would publish today is no paper. "
    "Selection, ranking and the production reader are not exercised."
)


def compose(scenario: Scenario) -> ExperimentResult:
    return solve(
        scenario,
        allow_ceiling_loss=False,
        name=NAME,
        label=LABEL,
        caveat=CAVEAT,
        refusal=(
            "The solver refused this material under the edition page limit. That is "
            "today's production outcome on this corpus: the paper is not laid out at "
            "all, so there is nothing to compare page by page."
        ),
        refusal_warnings=(
            "Production (default policy) refuses this corpus: a section cannot fit "
            "its material inside the edition page limit.",
            "The forced-partial control shows what the solver would print if the "
            "ceiling loss were allowed; that paper is a diagnostic, not a publication.",
        ),
    )
