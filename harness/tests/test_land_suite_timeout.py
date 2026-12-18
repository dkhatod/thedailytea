"""The land-suite job's timeout is a CI budget with a dated owner decision, not a silent knob.

Split from `test_verify_jobs.py` when its 151-line budget filled: the measured whole-suite cost
(~18 min pytest + ~1-2 min setup = 19-23 min) left 4-6 min at 25 minutes (review
`land-suite-coverage-gap-1`), so the owner approved 25 -> 35 on 18 Dec 2026 (rot #15).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
VERIFY = ROOT / ".github" / "workflows" / "verify.yml"


def _job(name: str) -> dict[str, Any]:
    loaded = yaml.safe_load(VERIFY.read_text(encoding="utf-8"))
    assert isinstance(loaded, dict), "verify.yml is not a mapping"
    job = (loaded.get("jobs") or {}).get(name)
    assert job, f"verify.yml has no {name} job"
    return job


def test_the_land_suite_job_keeps_its_owner_approved_timeout() -> None:
    """Owner approved 25 -> 35 min on 18 Dec (rot #15); the measured whole-suite cost is 19-23 min.

    The projection leaves 4-6 min of margin at 25 (review land-suite-coverage-gap-1) and the
    ceiling is a CI budget, not a test cap; pinning it catches a silent raise or revert.
    """
    job = _job("land-suite")
    assert job.get("timeout-minutes") == 35, (
        "the land-suite job timeout is owner-approved at 35 minutes (25 -> 35 on 18 Dec): "
        f"{job.get('timeout-minutes')!r}; the measured whole suite leaves under 30% headroom at 25"
    )
