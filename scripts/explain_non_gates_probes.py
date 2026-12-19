"""The composition probes' own non-gates: `engine-ab` and `bench`.

Split out of `explain_non_gates.py` at its 700-line ceiling (the same seam as
`explain_non_gates_lane.py` and `explain_discovery_pages.py`: a wall that recurs is a missing
splice, not bad luck). Both verbs are human-driven evidence runs over the composer: the answer
is the table or the JSON they write, never the exit code, and neither decides anything about
the tree. Nothing here is code: it is the declaration that `explain_targets.census()` reads
through `explain_non_gates.NON_GATES`.
"""

from __future__ import annotations

from makefile_census import NonGate  # pyrefly: ignore[missing-import]

#: The composition probes, moved verbatim from the owner table plus `bench` (perf-loop §1b).
PROBE_NON_GATES: tuple[NonGate, ...] = (
    NonGate(
        target="engine-ab",
        does=(
            "composes one day two ways, shoots every page of both, and writes the A/B row "
            '(costs, pages differ, foot · air · hole) beside the sheets; `ARGS="--render-only"` '
            "re-renders the row from costs.json and changes.json without composing"
        ),
        because=(
            "an evidence run, not a verdict: `--expect none` exits 0 with pages that differ, and "
            "the answer is the table it prints and the sheets beside it, never the exit code"
        ),
    ),
    NonGate(
        target="eval",
        does=(
            "the evaluation loop's one command: runs the compose bench (or reuses --bench-json), "
            "reads the telemetry dir's spans for grab / warm-build / per-source rows, and prints "
            "the scorecard, bottleneck leaderboard and 10x ladder; `ARGS=--json` is the raw "
            "sample snapshot (`ARGS=--record` writes harness/perf/eval.json)"
        ),
        because=(
            "an evidence run, not a verdict: the table and its raw samples are the answer, and a "
            "row with no measurement prints NOT MEASURED with its reason; `make check-perf` is "
            "the gate that reads the recorded snapshot"
        ),
    ),
    NonGate(
        target="bench",
        does=(
            "composes one warm-up plus N issues from the frozen pool on a throwaway DB, writes "
            "the median compose span, the family rows the tree records and the page-side "
            "identity as JSON (scripts/probes/compose_bench.py)"
        ),
        because=(
            "an evidence run, not a verdict: the answer is the JSON and the table it prints, and "
            "exit 2 only says NOT MEASURED (no frozen pool, no snapshot header, n < 5 with "
            "`--record`); no product path is gated"
        ),
    ),
)
