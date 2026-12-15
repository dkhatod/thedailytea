"""How long the capacity queue held a run: the number `C3` could not score without.

`harness/core/capacity.py` admitted and only then wrote `held | gate | bypass | inert | off`, and
`scripts/memguard.sh` starts its `seconds` clock after `plan_wait`. So the lake held 671 rows and
not one could say how long a core was refused, which made `C3` ("the largest wall-time class is
B1 waiting, not B6 capacity queue") unscorable in both directions. The queue is the only process
that knows when admission was asked and answered, so it is the one that times it -- and a refusal
carries the wait it spent, because a refusal nobody can price is a refusal nobody can tune.

The holder harness is `test_capacity.py`'s: the same reservation, one owner, so a queue that
misbehaves here is the queue those tests prove.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from harness.core import capacity  # noqa: E402 - after REPO  # pyrefly: ignore[missing-import]
from harness.tests.test_capacity import _close, _held, _holder  # noqa: E402 - one harness


def test_a_queued_reservation_records_how_long_the_queue_held_it(tmp_path: Path) -> None:
    holders = [_holder(tmp_path, weight=4, sleep_s=1.5, cpu_budget=4)]
    late: subprocess.Popen[str] | None = None
    try:
        _held(holders[0])
        late = _holder(tmp_path, weight=4, sleep_s=0.0, cpu_budget=4, wait_s=30)
        assert late is not None
        line = _held(late)
        assert float(line.rsplit("wait_s=", 1)[1]) > 0.5, line
    finally:
        _close(*holders, *([late] if late is not None else []))


def test_a_refused_run_carries_the_wait_it_spent_before_refusing(tmp_path: Path) -> None:
    holder = _holder(tmp_path, weight=4, sleep_s=1.0, cpu_budget=4)
    policy = capacity.Policy(cpu_budget=4, wait_s=0.3, wait_refresh_s=0.1, load_ceiling=1e9)
    try:
        _held(holder)
        with (
            pytest.raises(capacity.CapacityRefused) as refused,
            capacity.reserve(4, "probe", policy=policy, root=tmp_path, load1=lambda: 0.0),
        ):
            pass
        assert refused.value.wait_s > 0.2
    finally:
        _close(holder)
