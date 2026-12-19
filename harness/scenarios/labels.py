"""One labelled row per case, written as JSONL before the run and read by it.

The label is the point: a case's expected answer is produced by the same function that writes the
mutation (`cases_impact.py`, `cases_docs.py`, `cases_spawn.py`), so a label cannot drift from the
tree beside it. This module only owns the row's *shape* and its file form, so the runner can judge a
run from disk -- a labels file a reader can inspect without running anything.

`observe` is data, not a closure, for the same reason: a label has to survive the trip through JSON
and still say which view of which instrument the case exercises.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class Labelled:
    """One case: what was mutated, how to read the instrument, and what it must say.

    `expect` is a map of checks, any subset of:

    * `items` -- the exact set the instrument must report (tests selected, findings, claims);
      an empty tuple is the assertion "it reports nothing", which is what precision counts;
    * `contains` -- substrings the emitted output must carry, for the answer that is prose;
    * `caller` -- substrings the instrument's *consumer* must print about the same answer
      (`verify-changed` answering `impact`), so a case can pin "not a pass" where it is acted on;
    * `fallback` -- the fallback sentence must contain this. Omitting the key in an `items` case
      asserts the opposite -- no fallback was printed (`run.judge`'s fallback axis) -- which is how
      an *attributed* empty selection stays distinguishable from an unattributable one;
    * `count` -- an integer answer, for a counter.
    """

    instrument: str
    case: str
    mutation: str
    observe: dict[str, str]
    expect: dict[str, object]
    tree: str


def write_labels(path: Path, rows: list[Labelled]) -> None:
    """Write one JSON object per line, in case order, so a diff of two runs is readable."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(asdict(row), sort_keys=True) + "\n" for row in rows), encoding="utf-8"
    )


def read_labels(path: Path) -> list[Labelled]:
    """Read a labels file; a malformed line is a refusal, never a skipped case."""
    rows: list[Labelled] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            rows.append(Labelled(**json.loads(line)))
        except (json.JSONDecodeError, TypeError) as error:
            raise SystemExit(
                f"scenarios: labels/{path.name}:{number} is not a case row: {error}"
            ) from error
    return rows
