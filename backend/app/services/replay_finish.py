"""Shared recipe-receipt stage and status assembly for editorial and section replay."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.curated.contracts.composition_identity import ReplayReason, ReplayReceipt, ReplayScope
from app.services.reader_plan import wire_artifacts
from app.services.replay_receipt import (
    CheckState,
    ReceiptStatus,
    StageState,
    build_receipt,
)

INPUT_CHECKS = ("engine", "style", "presentation", "inputs", "materials", "picture_facts")
ARTIFACT_CHECKS = ("plan", "wire", "manifest", "assets", "inclusions", "shipped")


def wire_rows_for_plans(
    plans: Mapping[str, Mapping[str, object]],
) -> tuple[dict[str, object], ...]:
    return tuple(
        {
            "frame_id": frame_id,
            "page_n": page_n,
            "gzip": artifact.gzip,
            "etag": artifact.etag,
        }
        for frame_id, plan in plans.items()
        for page_n, artifact in wire_artifacts(plan).items()
    )


def stages_for(states: Mapping[str, CheckState]) -> dict[str, StageState]:
    inputs_failed = any(states.get(name) == "fail" for name in INPUT_CHECKS)
    plan_failed = states.get("plan") == "fail"
    artifacts_failed = any(states.get(name) == "fail" for name in ARTIFACT_CHECKS)
    return {
        "inputs": "fail" if inputs_failed else "pass",
        "compose": "fail" if plan_failed else "pass",
        "fit": "fail" if plan_failed else "pass",
        "artifacts": "fail" if artifacts_failed else "pass",
        "verify": "fail" if (inputs_failed or plan_failed or artifacts_failed) else "pass",
    }


def recipe_finish(
    *,
    status: ReceiptStatus,
    identity_digest: str | None,
    states: Mapping[str, CheckState],
    reasons: Sequence[ReplayReason],
    stages: Mapping[str, StageState],
) -> ReplayReceipt:
    return build_receipt(
        level="recipe",
        status=status,
        complete=status != "unavailable",
        scope=ReplayScope(selection_ran=True, ranking_ran=True, layout_ran="replay"),
        identity_digest=identity_digest,
        recipe_recorded=True,
        states=states,
        stage_states=stages,
        reasons=reasons,
    )


__all__ = ["recipe_finish", "stages_for", "wire_rows_for_plans"]
