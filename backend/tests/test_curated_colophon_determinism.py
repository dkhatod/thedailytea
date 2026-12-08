"""The desk paper's record is the same paper in every process (PERF, slot 2).

The existing hash-order test compares ids, roles and page numbers. It cannot see
`LedgerNumber.item_ids` order or ledger key insertion order, both of which can change
with `PYTHONHASHSEED`, so this test compares the bytes of a whole composed desk paper
in two fresh processes instead.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

#: The private corpus the probe composes; absent on any machine without `harness-local/`.
CORPUS = ROOT / "harness-local" / "corpus" / "real"

requires_corpus = pytest.mark.skipif(
    not CORPUS.is_dir(),
    reason="the private corpus is absent; harness-local/ is untracked",
)

PROBE = """
import hashlib
from app.curated.dev.review import one_day_edition
from app.curated.flow import compose, cuts_for
from app.curated.styles import load_style

style = load_style()
cuts = cuts_for(style)
day = one_day_edition("live-2026-11-28-repaired", desks=True)
facts = {item.item_id: item for item in day.pool}
pages = compose(style=style, plan=day.plan, facts=facts, cuts=cuts, frame_id="a4")
print(hashlib.sha256(pages.model_dump_json().encode()).hexdigest())
"""


def _plan_digest(seed: int) -> str:
    env = {**os.environ, "PYTHONHASHSEED": str(seed), "PYTHONPATH": str(ROOT / "backend")}
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-c", PROBE], cwd=ROOT, env=env, capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
    return result.stdout


@requires_corpus
def test_compose_prints_the_same_bytes_under_two_hash_seeds() -> None:
    """A printed ledger may not carry a set's iteration order into the paper."""
    first, second = _plan_digest(0), _plan_digest(1)
    assert first, "the corpus is absent, so no paper was composed"
    assert first == second, f"seed 0: {first}seed 1: {second}"
