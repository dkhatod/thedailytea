"""A landing floor run compares with the last landed floor, not `main` or a push's before sha.

Owner rulings (18 Dec for PR runs, 21 Dec for push runs): PR #129 at 746ebe584 ran `make land-check`
with base `db5085eb` (`main`) and failed on 8 389 unmarked comment(s) added since it -- comments
across the 4 086 commits from `main` that predate the why-marker rule -- while the land-77 receipt
`8b4a44baa` is green; main push run 50850064662 used its before sha `a66d9d7d5` and reported
7,973 unmarked comments added since it while the tree equalled green `2765`. The floor step
therefore hands its base to one owner (`scripts/land_floor.py`); the seam gate and the selector
shadow row keep the PR base, because they ask what *this* diff changed. The derivation itself is
proved on real git fixtures in `scripts/tests/test_land_floor.py`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
VERIFY = ROOT / ".github" / "workflows" / "verify.yml"
FLOOR_STEP = "Landing floor (make land-check BASE=…)"
SEAM_STEP = "Seam gate (executable check per touched seam, explicit base)"
SHADOW_STEP = "Record selector shadow selection"


def _job(name: str) -> dict[str, Any]:
    loaded = yaml.safe_load(VERIFY.read_text(encoding="utf-8"))
    job: dict[str, Any] = loaded["jobs"][name]
    return job


def _step_at(job: dict[str, Any], name: str) -> tuple[int, dict[str, Any]]:
    for index, step in enumerate(job.get("steps") or []):
        if step.get("name") == name:
            return index, step
    raise AssertionError(f"job has no step named {name!r}")


def test_the_floor_step_derives_a_pull_requests_base_from_the_last_landed_floor() -> None:
    backend = _job("backend")
    _floor_at, floor = _step_at(backend, FLOOR_STEP)
    assert (floor.get("env") or {}).get("PR_BASE") == "${{ github.event.pull_request.base.sha }}", (
        "the floor step hands the PR base to its one derivation owner as PR_BASE (empty on a push "
        f"run, where the floor falls back to COMPARE_BASE only with no receipt): "
        f"{floor.get('env')!r}"
    )
    body = [line.strip() for line in str(floor.get("run") or "").splitlines() if line.strip()]
    assert body == [
        'base="$(uv run python scripts/land_floor.py '
        '--compare-base "$COMPARE_BASE" --pr-base "$PR_BASE")"',
        'make land-check BASE="$base"',
    ], f"the floor step must derive its base through scripts/land_floor.py: {body}"
    assert (ROOT / "scripts" / "land_floor.py").is_file(), (
        "the floor step names scripts/land_floor.py, the one owner of the derivation"
    )
    _seam_at, seam = _step_at(backend, SEAM_STEP)
    assert (seam.get("env") or {}).get("SEAM_BASE") == "${{ env.COMPARE_BASE }}", (
        "the seam gate keeps the workflow's COMPARE_BASE (the PR base): it asks what this diff "
        f"touched, not what landed since the last floor: {seam.get('env')!r}"
    )
    _shadow_at, shadow = _step_at(backend, SHADOW_STEP)
    assert "${{ github.event.pull_request.base.sha }}" in str(shadow.get("run") or ""), (
        "the selector shadow row keeps diffing against the PR base: its denominator is every "
        f"PR's diff, not the floor's delta: {shadow.get('run')!r}"
    )
