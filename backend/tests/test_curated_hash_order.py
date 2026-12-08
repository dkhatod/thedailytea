"""A sheet is the same paper in every process, whatever the hash seed (OakNova 00:05).

Score measured 28 of 36 frame digests changing between two unpinned runs of identical code.
This test composes two days in both frames in fresh subprocesses under seeds 0 and 1 and
compares only ids, roles and page numbers — no item text leaves either process.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

#: The private captures the probe composes; absent on any machine without `harness-local/`.
CORPUS = ROOT / "harness-local" / "corpus" / "real"

requires_corpus = pytest.mark.skipif(
    not CORPUS.is_dir(),
    reason="the private corpus is absent; harness-local/ is untracked",
)

PROBE = """
import hashlib
from app.curated.critic.rhythm import score
from app.curated.dev.review import real_day_plans
from app.curated.flow import compose, cuts_for
from app.curated.styles import load_style

days = ("live-2026-11-16-desks", "heavy-2026-11-14-desks")
frames = ("a4", "phone")
style = load_style()
cuts = cuts_for(style)
for name, plan, pool in real_day_plans():
    if name not in days:
        continue
    facts = {item.item_id: item for item in pool}
    for frame in frames:
        pages = compose(style=style, plan=plan, facts=facts, cuts=cuts,
                        frame_id=frame, judge=score).pages
        shape = [
            (
                page.n,
                tuple(page.feats),
                tuple(page.rids),
                tuple(
                    (part.item_id, part.picture_item_id, part.role)
                    for part in page.primitives
                    if part.item_id or part.picture_item_id
                ),
            )
            for page in pages
        ]
        digest = hashlib.sha256(repr(shape).encode()).hexdigest()
        print(f"{name} {frame} {len(pages)} {digest}")
"""


def _frame_digests(seed: int) -> str:
    env = {**os.environ, "PYTHONHASHSEED": str(seed), "PYTHONPATH": str(ROOT / "backend")}
    # The command is this interpreter and an embedded probe: no caller input is executed.
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-c", PROBE], cwd=ROOT, env=env, capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
    return result.stdout


@requires_corpus
def test_two_hash_seeds_print_the_same_paper() -> None:
    """The item order the paper prints must not depend on a process's hash seed."""
    first, second = _frame_digests(0), _frame_digests(1)
    assert first, "the corpus is absent, so no frame was composed"
    assert first == second, f"seed 0:\n{first}seed 1:\n{second}"
