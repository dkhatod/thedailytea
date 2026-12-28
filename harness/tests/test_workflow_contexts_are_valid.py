"""Every workflow uses a step-scoped context only inside a step.

GitHub refuses to *plan* a workflow that names `runner` or `steps` outside a
step. The push does not fail as a normal red run: GitHub creates a run named
after the file's path with zero jobs, zero check runs, a 0.0 s duration and
the annotation `Invalid workflow file`. Because `nightly.yml` declares no
`push:` trigger, those runs read as a phantom event rather than as a broken
file, and 98 of them sat unowned on `land/final5` from 2026-12-15.

PyYAML accepts the file, so this scope walk is the only cheap local proof.
`runner.temp` in `jobs.schemathesis.env` was the single offender.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
#: Every file in the directory, not a `*.yml` glob: a `.yaml` workflow that the
#: glob skipped would be the same absence-as-fact this file exists to catch.
WORKFLOW_DIR = ROOT / ".github" / "workflows"
WORKFLOWS = sorted(path for path in WORKFLOW_DIR.iterdir() if path.is_file())

#: Contexts GitHub provides in `jobs.<id>.steps.<step>.*` and nowhere else.
#: `github`, `needs`, `strategy`, `matrix`, `vars`, `secrets` and `inputs` are
#: legal in some job-level block too, so only these two are unconditionally
#: out of scope outside a step — which is what makes the rule false-positive
#: free on a valid file.
STEP_SCOPED = frozenset({"runner", "steps"})

#: Job keys whose values run before any step exists (job outputs may read steps context).
JOB_BLOCKS = (
    "env",
    "if",
    "concurrency",
    "strategy",
    "continue-on-error",
    "timeout-minutes",
    "permissions",
)

#: Workflow keys that are not a job, a trigger or a step.
WORKFLOW_BLOCKS = ("env", "concurrency", "defaults", "permissions")


def _strings(value: object, scope: str) -> Iterator[tuple[str, str]]:
    """Every string under `value`, labelled with the block it sits in."""
    if isinstance(value, str):
        yield scope, value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item, scope)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item, scope)


def _outside_steps(doc: dict) -> Iterator[tuple[str, str]]:
    """(scope, string) for every value that is not a step's own field."""
    for key in WORKFLOW_BLOCKS:
        if key in doc:
            yield from _strings(doc[key], key)
    for name, job in (doc.get("jobs") or {}).items():
        for key in JOB_BLOCKS:
            if key in job:
                yield from _strings(job[key], f"jobs.{name}.{key}")


def _contexts(value: str) -> set[str]:
    """Context names referenced by any `${{ }}` expression in `value`."""
    expressions = re.findall(r"\$\{\{(.+?)\}\}", value, re.S)
    return {
        match.group(1) for expr in expressions for match in re.finditer(r"\b([A-Za-z_]\w*)\.", expr)
    }


def _line_of(text: str, needle: str) -> int:
    return next((n for n, line in enumerate(text.splitlines(), 1) if needle in line), 0)


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda path: path.name)
def test_step_scoped_contexts_stay_inside_a_step(path: Path) -> None:
    text = path.read_text()
    doc = yaml.safe_load(text)
    assert isinstance(doc, dict) and doc.get("jobs"), (
        f"{path.name}: every file in .github/workflows must be a workflow with jobs"
    )

    offenders = [
        f"{path.name}:{_line_of(text, value)}: {scope} uses `{name}`, "
        f"which exists only inside a step -> {value.strip()}"
        for scope, value in _outside_steps(doc)
        for name in sorted(_contexts(value) & STEP_SCOPED)
    ]
    assert offenders == [], "\n".join(
        ["GitHub would reject these as an invalid workflow file:", *offenders]
    )


def test_schemathesis_steps_name_the_cookie_file_the_fuzzer_reads(tmp_path: Path) -> None:
    # `default_cookie_header()` returns "" when SCHEMATHESIS_COOKIE_FILE is
    # unset, so the file is not advisory: without it on the fuzzing step the
    # contracts run unauthenticated and the job still goes green. Naming it at
    # step level (never job level — `runner` is out of scope there) is the
    # contract both ends read.
    text = (ROOT / ".github" / "workflows" / "nightly.yml").read_text()
    cookie = "SCHEMATHESIS_COOKIE_FILE: ${{ runner.temp }}/schemathesis-cookie.txt"
    for step in ("Mint fuzz-user session cookie", "Schemathesis contract fuzz"):
        section = text.split(f"- name: {step}", 1)[1].split("\n      - ", 1)[0]
        assert cookie in section, step
