"""`make instruments`: every declared instrument must **refuse** a malformed input once.

The instrument maintenance bar says an instrument is maintained when it is *invoked, consumed,
and proven able to refuse*. The first two are a grep; the third is a run, and tonight it was a
person: a blind reviewer spent 75 minutes finding a `capacity-report` that printed `—` in every
CPU column and
exited 0, and a `scorecard` that raised `AttributeError` on a JSON `null`. A script finds that class
in 90 seconds, and this is the script.

**Why it runs the module, never `make`.** `make` returns 2 for any failed recipe, so `make X`
arriving with 2 cannot say whether the tool refused the input or merely blew up — the two states
this check exists to tell apart. `check_examples.py` records the same fact (`make-masked`).

**What a refusal is.** A non-zero exit from the declared set *and* a phrase the run must print. The
phrase is not decoration: it is the evidence that the tool refused *this* input, not that it
refused because its lake was missing. A probe is data — name, argv, fixture, wanted codes, phrase —
so declaring the next instrument is one tuple, and the unhappy paths are testable without the tree.
"""

from __future__ import annotations

import json
import sys
import tempfile
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    # Read as a script *and* imported by a test: `harness.core` must resolve either way.
    sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import] - after ROOT

#: A refusal is 2 by this repository's `EXIT_CODES`: 1 is "red", 2 is "cannot measure this".
REFUSAL = 2


def receipts_without_cpu_s(path: Path) -> Path:
    """Rows the guard wrote before `cpu_s` existed: a peak and a wall time, no CPU anywhere."""
    rows = [
        {"ts": "2026-12-14T00:00:01Z", "seconds": 2, "peak_mb": 70, "exit": 0, "cmd": "make tests"},
        {"ts": "2026-12-14T00:00:02Z", "seconds": 3, "peak_mb": 90, "exit": 0, "cmd": "make tests"},
        {
            "ts": "2026-12-14T00:00:03Z",
            "seconds": 9,
            "peak_mb": 120,
            "exit": 0,
            "cmd": "make verify-docs",
        },
    ]
    path.write_text("\n".join(json.dumps(row) for row in rows) + "\n")
    return path


@dataclass(frozen=True)
class Probe:
    """One instrument, one malformed input, and what refusing it must look like."""

    name: str  # the instrument as a person types it
    argv: Callable[[Path], list[str]]  # the command, with the fixture path substituted in
    fixture: Callable[[Path], Path]  # writes the malformed input into a scratch dir
    wants: frozenset[int]  # the exit codes that count as a refusal
    says: str  # the phrase the refusal must print, so it refused *this* input

    def command(self, scratch: Path) -> list[str]:
        return self.argv(self.fixture(scratch))


#: The declared set. One row per instrument that can be handed a malformed input today; an
#: instrument that needs a lake, a compose stack or 40 minutes is not here, and the honest place to
#: say so is the census row rather than a green tick bought by swapping the probe for an easier one.
PROBES: tuple[Probe, ...] = (
    Probe(
        name="capacity-report",
        argv=lambda fixture: [
            sys.executable,
            "-m",
            "harness.core.capacity",
            "report",
            "--path",
            str(fixture),
        ],
        fixture=lambda scratch: receipts_without_cpu_s(scratch / "receipts.jsonl"),
        wants=frozenset({REFUSAL}),
        says="NOT MEASURED",
    ),
    Probe(
        name="cost",
        # Not a pytest command at all: `cost` prices pytest selections, so this is an input it
        # cannot price -- a malformed input whose refusal is a sentence, not a traceback.
        argv=lambda _fixture: [sys.executable, "scripts/cost.py", "SPEC=not-a-pytest-command"],
        fixture=lambda scratch: scratch / "unused",
        wants=frozenset({REFUSAL}),
        says="is not a pytest command",
    ),
    Probe(
        name="explain",
        # An id the catalogue does not know: the exit code is the answer, and it must not be 0.
        argv=lambda _fixture: [sys.executable, "scripts/explain.py", "zzz-no-such-gate-or-rule"],
        fixture=lambda scratch: scratch / "unused",
        wants=frozenset({REFUSAL}),
        says="no gate or rule id",
    ),
)


@dataclass(frozen=True)
class Outcome:
    """What one probe did: the code, whether it refused, and the line that proves it."""

    name: str
    code: int
    refused: bool
    evidence: str

    def line(self) -> str:
        mark = "refused" if self.refused else "ACCEPTED"
        return f"{self.name:18}{mark:10}exit {self.code}  {self.evidence}"


def run_probe(probe: Probe, scratch: Path) -> Outcome:
    """Run one probe once: an instrument that answers a malformed input is the red."""
    try:
        command = probe.command(scratch)
    except OSError as failure:  # the fixture could not even be written
        return Outcome(probe.name, -1, False, f"fixture failed: {failure}")
    done = proc.run(command, timeout=120, text=True)
    # `proc.run`'s sentinel: our own timeout is not the child's exit code, and a probe that hung
    # must never read as a refusal.
    code = proc.TIMEOUT if done.code == proc.TIMEOUT else done.code
    says = probe.says.lower() in done.output.lower()
    lines = done.output.strip().splitlines()
    evidence = lines[-1][:96] if lines else "(no output)"
    return Outcome(probe.name, code, code in probe.wants and says, evidence)


@contextmanager
def _scratch() -> Iterator[Path]:
    with tempfile.TemporaryDirectory(prefix="instruments-") as name:
        yield Path(name)


def main(argv: list[str]) -> int:
    """`instruments [PROBE ...] [--json PATH]`: run each declared probe once.

    0 every probe refused, 1 an instrument answered an input it cannot measure, 2 the filter
    selected nothing -- a check that measured nothing is not a green.
    """
    words = [str(word) for word in argv]
    names: list[str] = []
    json_path: Path | None = None
    index = 0
    while index < len(words):
        if words[index] == "--json":
            index += 1
            json_path = Path(words[index]) if index < len(words) else None
        else:
            names.append(words[index])
        index += 1
    wanted = [probe for probe in PROBES if not names or probe.name in names]
    if not wanted:
        print(
            f"instruments: nothing declared for {names} - a filter that selects no probe is not a "
            "green",
            file=sys.stderr,
        )
        return 2
    outcomes: list[Outcome] = []
    with _scratch() as scratch:
        for probe in wanted:
            outcomes.append(run_probe(probe, scratch))
    for outcome in outcomes:
        print(outcome.line())
    accepted = [outcome for outcome in outcomes if not outcome.refused]
    print(
        f"\ninstruments: {len(outcomes)} ran, {len(outcomes) - len(accepted)} refused a malformed "
        "input"
    )
    for outcome in accepted:
        print(
            f"  · {outcome.name} answered an input it cannot measure (exit {outcome.code}): an "
            "answer a caller cannot tell from a measurement",
            file=sys.stderr,
        )
    if json_path is not None:
        payload: dict[str, Any] = {
            "probes": len(outcomes),
            "accepted": len(accepted),
            "rows": [outcome.__dict__ for outcome in outcomes],
        }
        json_path.write_text(json.dumps(payload, indent=2) + "\n")
    return 1 if accepted else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
