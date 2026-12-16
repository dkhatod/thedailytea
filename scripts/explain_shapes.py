"""The log-line shapes that identify a gate, apart from what the gate is for.

Two inputs say *which* gate a thing is, and neither is a fact about a gate:

- **`SIGNATURES`** - the line shapes a saved log carries, each with the gate it
  belongs to. `scripts/explain.py --from-log` reads a log against these.
- **`STEP_RULES`** - how a CI step's `run:` text classifies: a gate id, or `SETUP`
  with the reason it judges nothing. It lives in `scripts/explain_shape_steps.py`,
  split off 16 Dec when this file reached its 202/202 budget and a nightly step
  needed a rule; it is re-exported below so `explain.py` reads both inputs here.

They live here, not in `scripts/explain_gates.py`, because that file is the
gate catalogue (what a red gate proves, costs, prevents) and the 2026-12-14
decision field grew it by a further 27 lines. Splitting the classification
inputs out keeps the catalogue under its budget instead of recording growth in
the file that holds the facts; the behaviour is unchanged and
`scripts/tests/test_explain.py` proves it.

Adding a shape here is how a new log line gets a gate instead of a silent pass:
the census test goes red and names it.
"""

from __future__ import annotations

from dataclasses import dataclass

from explain_shape_steps import STEP_RULES  # noqa: F401  # pyrefly: ignore[missing-import]


@dataclass(frozen=True)
class Signature:
    """A line shape in a saved log that identifies one gate's failure."""

    id: str  # rule id, what `make explain <id>` accepts
    gate: str  # the gate the signature belongs to
    rank: int  # 1 = worst; scan_log() prints lower ranks first
    pattern: str  # regex over the escape-stripped log; a `code` group names one match
    proves: str  # one line for the --from-log output
    unit: str = "line"  # what one distinct match is called when the log names it


# The lines a saved log carries. Ranks say what to read first: a static error
# masks everything after it (the tests never ran), so the static rules are 1-4,
# the size budget 5, then the test layers. A log with two reds shows both, worst
# first.
SIGNATURES: tuple[Signature, ...] = (
    Signature(
        id="ruff-error",
        gate="verify-static",
        rank=1,
        pattern=r"(?m)^(?P<code>[A-Z]{1,4}\d{3,5})\b",
        proves="a ruff rule fired; the code starts the line once colour is stripped",
        unit="code",
    ),
    Signature(
        id="ruff-format",
        gate="verify-static",
        rank=2,
        pattern=r"(?m)^(?:unformatted: File would be reformatted|Would reformat: )",
        proves="ruff format --check found a file it would rewrite",
    ),
    Signature(
        id="pyrefly-error",
        gate="verify-static",
        rank=3,
        pattern=r"(?m)^(?:ERROR|WARNING) .*\[(?P<code>[a-z][a-z0-9-]+)\]",
        proves="pyrefly named a type error, with its rule in brackets",
        unit="rule",
    ),
    Signature(
        id="vulture-dead-code",
        gate="verify-static",
        rank=4,
        pattern=(
            r"(?m)^(?P<code>\S+\.py:\d+): unused "
            r"(?:function|variable|import|parameter|class|method) "
        ),
        proves="vulture at 100% found code no path can reach",
        unit="location",
    ),
    Signature(
        id="size-budget",
        gate="check-sizes",
        rank=5,
        pattern=r"(?m)^size: (?P<code>\S+\.py): \d+ lines, ",
        proves="a file is over its recorded line budget",
        unit="file",
    ),
    Signature(
        id="pytest-failed",
        gate="verify-fast",
        rank=6,
        pattern=r"(?m)^FAILED (?P<code>\S+\.py)",
        proves="pytest's short summary named a failing test",
        unit="file",
    ),
    Signature(
        id="vitest-failed",
        gate="verify-full",
        rank=7,
        pattern=r"(?m)^\s*FAIL\s+(?:\|[a-z]+\|\s+)?(?P<code>\S+\.test\.ts)",
        proves="vitest named a failing test file",
        unit="file",
    ),
)
