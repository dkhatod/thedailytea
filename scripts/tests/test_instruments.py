"""`make instruments`: the check has to be red when an instrument guesses, not only green at home.

The mechanism shipped because a `capacity-report` printed `—` in every `cpu_s` column and exited 0.
The test that matters is therefore the one that makes a guessing instrument fail the check — with
the real probe set green in the same run, so a passing suite cannot be the result of a probe that
was quietly removed.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import instruments  # noqa: E402  # pyrefly: ignore[missing-import]


def a_probe(
    name: str, code: int, says: str = "NOT MEASURED", prints: str | None = None
) -> instruments.Probe:
    """An instrument that does one thing: print `prints` (default `says`) and exit `code`."""
    said = says if prints is None else prints
    return instruments.Probe(
        name=name,
        argv=lambda _fixture: [
            sys.executable,
            "-c",
            f"import sys; print({said!r}); sys.exit({code})",
        ],
        fixture=lambda scratch: scratch / "unused",
        wants=frozenset({instruments.REFUSAL}),
        says=says,
    )


def test_an_instrument_that_answers_a_malformed_input_is_the_red(tmp_path: Path) -> None:
    """The measured defect, in three lines: exit 0 on input it cannot measure must not pass."""
    outcome = instruments.run_probe(a_probe("guesser", 0), tmp_path)
    assert outcome.code == 0
    assert outcome.refused is False
    assert "ACCEPTED" in outcome.line()


def test_a_non_zero_exit_without_the_phrase_is_not_a_refusal(tmp_path: Path) -> None:
    """Exit 2 for the *wrong* reason (no venv, no lake) read as a pass; the phrase stops it."""
    outcome = instruments.run_probe(
        a_probe("crasher", instruments.REFUSAL, says="NOT MEASURED", prints="Traceback"), tmp_path
    )
    assert outcome.code == instruments.REFUSAL
    assert outcome.refused is False, "an exit code alone cannot say which refusal it saw"


def test_the_declared_set_is_green_and_names_its_own_count() -> None:
    """The real probes, run for real: the census line's number, measured rather than asserted."""
    assert len(instruments.PROBES) >= 3, "a probe set that shrank is a green bought by deleting"
    assert instruments.main([]) == 0


def test_a_filter_that_selects_no_probe_is_not_a_green() -> None:
    """The house rule every gate here follows: measuring nothing exits 2."""
    assert instruments.main(["no-such-instrument"]) == 2


def test_json_writes_the_same_run(tmp_path: Path) -> None:
    path = tmp_path / "run.json"
    assert instruments.main(["--json", str(path)]) == 0
    payload = json.loads(path.read_text())
    assert payload["accepted"] == 0
    assert payload["probes"] == len(instruments.PROBES)


def test_the_capacity_probe_is_the_receipts_file_without_cpu_s(tmp_path: Path) -> None:
    """The fixture is the input that was measured failing: rows with a peak and a wall time only."""
    path = instruments.receipts_without_cpu_s(tmp_path / "receipts.jsonl")
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    assert rows and not any("cpu_s" in row for row in rows)
    assert all({"peak_mb", "seconds", "cmd"} <= set(row) for row in rows)


@pytest.mark.parametrize("name", [probe.name for probe in instruments.PROBES])
def test_every_declared_probe_refuses_alone(name: str) -> None:
    """One probe at a time, so a green cannot hide behind its neighbour."""
    assert instruments.main([name]) == 0
