"""The picture probe's instrument surface: the numbers a lane compares, and its refusal.

What this file guards is the probe's own surface — the normalisation that makes two runs of one
pool comparable, the table that ranks stages worst-first, and the guard that keeps a probe from
writing editions into the dev reader's database. The pipeline numbers themselves only exist on a
seeded scratch pool with the real models; `make pictures-probe` is the command that produces them.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS / "probes"))
sys.path.insert(0, str(REPO / "backend"))

import pictures_probe  # noqa: E402  # pyrefly: ignore[missing-import]


def _row(**overrides: object) -> dict[str, Any]:
    row: dict[str, Any] = {
        "mode": "first-pool",
        "client": True,
        "wall_ms": 1000.0,
        "ms": {
            "refresh_profile_sources": 0.0,
            "measure_owed": 100.0,
            "ComposeService.compose": 500.0,
        },
        "calls": {},
        "model_ms": {},
        "model_calls": {},
        "sessions": {},
        "pictures_decoded": 1,
        "distinct_decoded": 1,
        "plan_picture_urls": 1,
        "plan_pictures_measured": 1,
        "decoded_placed": 1,
        "edition_items": 1,
        "pool_items": 1,
        "plan_digest": "abc",
        "plan_picture_digests": ["p"],
        "edition_item_digests": ["e"],
        "error": None,
    }
    row.update(overrides)
    return row


def test_plan_digest_ignores_run_local_ids_and_nothing_measured() -> None:
    """Two scratch databases name their edition differently; the page's own choices are identity."""
    plan = {
        "edition_id": "11111111-1111-1111-1111-111111111111",
        "editorial": {
            "features": [
                {"item_id": "a", "cut": {"blocks": [{"picture": {"url": "u", "facts": 1}}]}}
            ]
        },
        "critic": {"a4": {"badness": 0.1}},
    }
    moved = {
        "edition_id": "22222222-2222-2222-2222-222222222222",
        "editorial": {
            "features": [
                {"item_id": "a", "cut": {"blocks": [{"picture": {"url": "u", "facts": 1}}]}}
            ]
        },
        "critic": {"a4": {"badness": 0.1}},
    }
    assert pictures_probe.plan_digest(plan) == pictures_probe.plan_digest(moved)

    changed = dict(moved)
    changed["critic"] = {"a4": {"badness": 0.5}}
    assert pictures_probe.plan_digest(plan) != pictures_probe.plan_digest(changed)


def test_part_digest_separates_the_paper_from_its_proofing() -> None:
    """The editorial plan is the edition; the critic is a judgement over it, reported apart."""
    plan = {"editorial": {"features": []}, "critic": {"a4": {"badness": 1.0}}}
    moved = {"editorial": {"features": []}, "critic": {"a4": {"badness": 2.0}}}
    assert pictures_probe.part_digest(plan, "editorial") == pictures_probe.part_digest(
        moved, "editorial"
    )
    assert pictures_probe.part_digest(plan, "critic") != pictures_probe.part_digest(moved, "critic")
    assert pictures_probe.part_digest(plan, "absent") is None


def test_compare_names_the_speedup_and_the_identity_failure() -> None:
    base = _row(plan_digest="base", edition_item_digests=["one"])
    tip = _row(
        plan_digest="tip",
        edition_item_digests=["one"],
        ms={
            "refresh_profile_sources": 0.0,
            "measure_owed": 10.0,
            "ComposeService.compose": 500.0,
        },
    )
    text = pictures_probe.compare(base, tip)
    assert "10.0x" in text  # the pictures stage: 100 ms -> 10 ms
    assert "plan_digest DIFFERS" in text
    assert "edition_items EQUAL" in text


def test_leaderboard_puts_the_biggest_stage_first() -> None:
    result = _row(
        ms={
            "measure_owed": 30.0,
            "ComposeService.compose": 500.0,
            "refresh_profile_sources": 10.0,
            "matte.matte_of": 295.0,
        },
        calls={"measure_owed": 1, "ComposeService.compose": 1, "matte.matte_of": 4},
        model_ms={"birefnet-portrait.onnx": 250.0},
        model_calls={"birefnet-portrait.onnx": 4},
        sessions={"birefnet-portrait.onnx": 1},
    )
    text = pictures_probe.leaderboard(result)
    order = [
        line.split()[-1]
        for line in text.splitlines()
        if line.startswith("    ") and "  " in line and "runs" not in line
    ]
    assert order[0] == "ComposeService.compose"
    assert order.index("matte.matte_of") < order.index("measure_owed")
    assert "birefnet-portrait.onnx" in text


def test_the_probe_refuses_a_database_that_is_not_a_scratch_pool() -> None:
    with pytest.raises(SystemExit) as stopped:
        pictures_probe._guard_db("postgresql://dailytea:pw@localhost:5432/dailytea")
    assert "_vis_" in str(stopped.value)
    scratch = "postgresql://dailytea:pw@localhost:5432/dailytea_vis_pool"
    assert pictures_probe._guard_db(scratch) == "dailytea_vis_pool"


def test_registered_as_a_non_gate_verb() -> None:
    """The harness owns the loop: a verb, its explain row, its selftest row, its provenance row."""
    makefile = (REPO / "Makefile").read_text()
    assert "pictures-probe:" in makefile
    assert "scripts/probes/pictures_probe.py" in makefile
    selftest = (REPO / "harness" / "selftest.toml").read_text()
    assert 'entry = "scripts/probes/pictures_probe.py"' in selftest
    non_gates = (SCRIPTS / "explain_non_gates_lane.py").read_text()
    assert 'target="pictures-probe"' in non_gates
    provenance = (SCRIPTS / "explain_provenance.py").read_text()
    assert '"pictures-probe"' in provenance


def test_install_wraps_the_whole_file_fetch_for_every_caller() -> None:
    """RED before: `picture_owed` imported `_whole_from` by name before the wrap, so the pass's
    eight fetches read as `decoded=0` in the probe's JSON (measured 2026-12-18 on c9b96b43f)."""
    from pictures_probe import install

    import app.services.picture_owed as po
    import app.services.picture_sizes as ps

    before = ps._whole_from
    install()
    assert ps._whole_from is not before, "the probe wraps the whole-file fetch"
    assert getattr(po, "_whole_from", ps._whole_from) is ps._whole_from, (
        "a module holding a pre-wrap binding would under-report its decodes"
    )


def test_install_wraps_the_owed_measure_for_both_passes() -> None:
    """RED before: `measure_owed` was wrapped only on `picture_owed`, so the page-need pass's
    18 pictures were measured but absent from the `pictures` stage total (2026-12-18)."""
    from pictures_probe import install

    import app.services.picture_owed as po
    import app.services.picture_page_need as ppn
    import app.services.picture_slice as psl

    before = psl.measure_owed
    install()
    assert psl.measure_owed is not before
    assert po.measure_owed is psl.measure_owed
    assert ppn.measure_owed is psl.measure_owed
