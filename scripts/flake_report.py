"""What a flake sweep found, stated as counts and as an exit code.

The statistical power of a sweep — `1 - (1-p)^N - p^N`, about 65% at a 10%-per-run flake and 40%
at 5% for the default `--runs 10` — is stated in `scripts/flake_hunt.py`'s docstring, where `--runs`
is chosen. Read it before believing a zero: "no evidence of variation" is not "deterministic".

Split out of `scripts/flake_hunt.py` because the runner passed the file ceiling and the answer to
a ceiling is a module with one responsibility, not a longer file. This one is the *presentation and
verdict* half: it owns the vocabulary (`NOT_EVIDENCE`, the exit codes) and the `Swept` result the
runner hands over. Nothing here reads a file, starts a process or touches a database, so the shapes
a reviewer argues about are testable without one.

The three failure modes this module exists to prevent, in order of how quiet they are:

1. **Nothing measured reads as stable.** A run where every node was skipped, or where pytest wrote
   a junit report with no cases at all, has no evidence. `verdict` says so and exits 2 instead of
   printing "0 unstable, exit 0".
2. **A skip is not a pass.** `NOT_EVIDENCE` states are excluded from the pass count *and* from the
   instability test, and the count of nodes never measured is printed rather than absorbed.
3. **A node that is red in every run is not a flake.** It is a failure, and it is reported as one:
   `never passed: 0/8`.

Exit codes: 0 no node varied, 1 a node varied, 2 nothing was measured.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# The one node-id parser.
from harness.core.ids import file_of  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]

EXIT_STABLE, EXIT_UNSTABLE, EXIT_NO_MEASUREMENT = 0, 1, 2

#: A node that never ran (no report, or a timeout) or skipped everywhere is missing evidence.
NOT_EVIDENCE = frozenset({"skipped", "missing", "no-report", "timeout"})

#: One node's outcome across runs: `(run index, state)` per run, in run order.
Histories = dict[str, list[tuple[int, str]]]


@dataclass(frozen=True)
class Swept:
    """Every run's outcome for every node, plus the cost, which is the other half of a verdict."""

    histories: Histories
    messages: dict[str, str]
    seconds: dict[str, float]
    runs: int
    capped: bool


def is_unstable(history: list[tuple[int, str]]) -> bool:
    """Whether a node's outcome varied, ignoring nodes that never gave evidence at all."""
    states = {state for _, state in history}
    return len(states) > 1 and not states <= NOT_EVIDENCE


def first_divergence(history: list[tuple[int, str]]) -> str:
    """`run 2 failed after run 1 passed` -- the pair a reader needs to reproduce a finding."""
    if not history:
        return ""
    first_run, first_state = history[0]
    for iteration, state in history[1:]:
        if state != first_state:
            return f"run {iteration + 1} {state} after run {first_run + 1} {first_state}"
    return ""


def tally(history: list[tuple[int, str]]) -> str:
    """`passed 6/10, failed 4/10`: the counts the finding is stated in."""
    counts = {state: 0 for _, state in history}
    for _, state in history:
        counts[state] += 1
    total = len(history)
    return ", ".join(f"{state} {count}/{total}" for state, count in counts.items())


def verdict(swept: Swept, *, stopped_at: float) -> int:
    """Print the sweep and return the exit code: the tool's answer is its status."""
    states = [state for history in swept.histories.values() for _, state in history]
    unstable = {node: history for node, history in swept.histories.items() if is_unstable(history)}
    counted: dict[str, list[bool]] = {}
    for node, history in swept.histories.items():
        counted.setdefault(file_of(node), []).extend(state == "passed" for _, state in history)

    print(f"\ncompleted {swept.runs} run(s) in {stopped_at:.0f}s")
    print("per file: passed/total node-runs")
    for one, passes in sorted(counted.items()):
        ok = sum(1 for passed in passes if passed)
        cost = swept.seconds.get(one, 0.0) / max(swept.runs, 1)
        print(f"  passed {ok}/{len(passes)}  {cost:5.1f}s/run  {one}")

    unmeasured = [
        node
        for node, history in swept.histories.items()
        if all(state in NOT_EVIDENCE for _, state in history)
    ]
    if unmeasured:
        # A skip is honest; a sweep that quietly counted skips as stability is not.
        print(
            f"\nnot measured: {len(unmeasured)} nodes (skipped, or no report) -- they are "
            "evidence neither way"
        )
    # Nothing that ran at all means the sweep answered a different question than the one asked: a
    # collection error writes a junit report with no cases, which once read as "0 unstable".
    if not [state for state in states if state not in NOT_EVIDENCE]:
        print(
            "\nnothing measured: no node ran in any run, so this proves nothing (a collection "
            "error, a config error, or every node skipping without a database)"
        )
        return EXIT_NO_MEASUREMENT
    if "passed" not in states and "failed" in states:
        print(
            "\nevery run failed: this sweep measured nothing, so it proves nothing "
            "(stale --db-template, no database, or the file is simply red)"
        )
        return EXIT_NO_MEASUREMENT

    never = [
        node
        for node, history in swept.histories.items()
        if "passed" not in {state for _, state in history}
        and not {state for _, state in history} <= NOT_EVIDENCE
    ]
    if never:
        print(f"\nnever passed: {len(never)}")
        for node in sorted(never):
            print(f"  {node}  0/{len(swept.histories[node])}  {tally(swept.histories[node])}")

    print(f"\nunstable nodes: {len(unstable)}")
    for node, history in sorted(unstable.items()):
        print(f"  {node}  {tally(history)}   ({first_divergence(history)})")
        for state in dict.fromkeys(state for _, state in history):
            why = swept.messages.get(f"{node} [{state}]")
            if why:
                print(f"      {state}: {why}")
    if not unstable:
        print(
            "  no node changed its outcome; that is no evidence of variation, not proof "
            "of determinism (see flake_hunt.py's docstring for the detection power)"
        )
        return EXIT_STABLE
    return EXIT_UNSTABLE
