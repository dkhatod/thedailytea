"""The land-suite job produces the precheck evidence its green receipt requires.

Red-first guard for the truth-run failure at f118f7b06498: `make land-suite BASE="$BASE"`
consumes `.cache/land/precheck_obligations.json` and refuses to write
`.cache/land/suite_green.json` when that artifact is missing, but the dispatch-only
`land-suite` job never ran `scripts/land_precheck.py`. A successful land-suite job must
produce the evidence before the suite and upload it beside the receipt; a failed precheck
must fail the job before the suite starts (never silently green).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
VERIFY = ROOT / ".github" / "workflows" / "verify.yml"
PRECHECK_STEP = "Merged-tree precheck (precheck obligations evidence)"
SUITE_STEP = "Full suite and receipt (make land-suite)"
PRECHECK_SCRIPT = "scripts/land_precheck.py"
EVIDENCE = ".cache/land/precheck_obligations.json"


def _workflow() -> dict[str, Any]:
    loaded = yaml.safe_load(VERIFY.read_text(encoding="utf-8"))
    assert isinstance(loaded, dict), "verify.yml is not a mapping"
    return loaded


def _job(name: str) -> dict[str, Any]:
    job = (_workflow().get("jobs") or {}).get(name)
    assert job, f"verify.yml has no {name} job"
    return job


def _executed(step: dict[str, Any]) -> list[str]:
    body = step.get("run") or ""
    if not isinstance(body, str):
        return []
    return [
        line.strip()
        for line in body.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]


def _step_at(job: dict[str, Any], name: str) -> tuple[int, dict[str, Any]]:
    for index, step in enumerate(job.get("steps") or []):
        if step.get("name") == name:
            return index, step
    raise AssertionError(f"land-suite has no step named {name!r}")


def test_land_suite_job_produces_precheck_evidence_before_the_suite() -> None:
    job = _job("land-suite")
    steps = job.get("steps") or []
    precheck = [step for step in steps if any(PRECHECK_SCRIPT in line for line in _executed(step))]
    assert len(precheck) == 1, (
        "land-suite must run scripts/land_precheck.py once to write the precheck evidence its "
        f"receipt consumes: {precheck}"
    )
    step = precheck[0]
    assert step.get("name") == PRECHECK_STEP, step
    assert _executed(step) == ['uv run python scripts/land_precheck.py --base "$BASE"'], (
        f"the precheck runs the owning script against the dispatch base: {_executed(step)}"
    )
    assert (step.get("env") or {}).get("BASE") == "${{ github.event.inputs.base }}", step
    assert not step.get("continue-on-error"), (
        "a red precheck must fail the job before the suite starts; it cannot be papered over"
    )
    assert str(step.get("if") or "").strip() == "github.event.inputs.base != ''", (
        "an empty dispatch base keeps the existing land-suite-without-selection contract; "
        f"the base-required precheck is skipped and the receipt still refuses: {step!r}"
    )
    precheck_at = steps.index(step)
    suite_at, _suite = _step_at(job, SUITE_STEP)
    ripgrep_at, _ripgrep = _step_at(job, "Install ripgrep")
    assert ripgrep_at < precheck_at < suite_at, (
        "ripgrep installs before the precheck's owning tests, and the precheck writes the "
        f"evidence before the truth suite: ripgrep {ripgrep_at}, precheck {precheck_at}, "
        f"suite {suite_at}"
    )


def test_land_suite_upload_carries_the_precheck_evidence_with_the_receipt() -> None:
    job = _job("land-suite")
    uploads = [
        step
        for step in job.get("steps") or []
        if "suite_green.json" in str((step.get("with") or {}).get("path") or "")
    ]
    assert len(uploads) == 1, f"land-suite must upload one receipt artifact: {uploads}"
    upload = uploads[0]
    paths = str((upload.get("with") or {}).get("path") or "")
    lines = [line.strip() for line in paths.splitlines() if line.strip()]
    for expected in (
        EVIDENCE,
        ".cache/land/suite_green.json",
        ".cache/land/escape-rate.txt",
        ".cache/land/escape-rate.json",
        ".cache/tdt-visibility/visibility.duckdb",
    ):
        assert expected in lines, (
            f"the suite-green artifact must carry {expected!r} so the receipt's precheck "
            f"anchor and truth lake travel together: {lines}"
        )
