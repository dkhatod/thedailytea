"""Pure preview ReplayReceipt v1 helper for schema16 section compositions.

Composes a pack preview fixture twice from data, compares the two identities and plan
digests, and returns the shared ReplayReceipt shape with stored-artifact checks skipped
(`scope_unstored_preview`). No route, no database row, no network.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

from app.curated.contracts.canonical import json_digest
from app.curated.contracts.composition_identity import (
    CHECK_NAMES,
    STAGE_NAMES,
    CompositionIdentity,
    ReplayCheck,
    ReplayReason,
    ReplayReceipt,
    ReplayScope,
    ReplayStage,
)
from app.curated.contracts.procedural_section import SectionContract, SectionInput
from app.curated.contracts.style import Style
from app.curated.flow.section_engine import compose_sections
from app.curated.flow.section_result import SectionResult
from app.curated.identity import build_section_identity

SKIPPED_STORED = frozenset({"wire", "manifest", "assets", "inclusions", "shipped"})
SKIPPED_TODO = frozenset({"strategy", "proposal"})
CheckState = Literal["pass", "fail", "skipped"]
ReceiptStatus = Literal["match", "diverged", "unavailable"]


def _plan_digest(results: Mapping[str, SectionResult]) -> str:
    payload = {
        frame: result.plan.model_dump(mode="json")
        for frame, result in sorted(results.items())
        if result.plan is not None
    }
    return json_digest(payload)[0]


def _receipt(
    identity: CompositionIdentity | None,
    states: Mapping[str, CheckState],
    reasons: list[ReplayReason],
    *,
    status: ReceiptStatus,
    complete: bool,
) -> ReplayReceipt:
    checks = tuple(ReplayCheck(name=name, state=states.get(name, "pass")) for name in CHECK_NAMES)
    stages = (
        ReplayStage(name="inputs", state="pass" if complete else "skipped"),
        ReplayStage(name="compose", state="pass" if complete else "skipped"),
        ReplayStage(name="fit", state="pass" if complete else "skipped"),
        ReplayStage(name="artifacts", state="skipped"),
        ReplayStage(name="verify", state="skipped"),
    )
    if tuple(stage.name for stage in stages) != STAGE_NAMES:
        raise AssertionError("stage order drifted")
    return ReplayReceipt(
        level="recipe",
        status=status,
        complete=complete,
        scope=ReplayScope(selection_ran=True, ranking_ran=True, layout_ran="replay"),
        identity_digest=identity.identity_digest if identity is not None else None,
        recipe_recorded=identity is not None,
        checks=checks,
        stages=stages,
        reasons=tuple(reasons),
    )


def preview_receipt(
    style: Style,
    contract: SectionContract,
    input_: SectionInput,
    *,
    frames: tuple[str, ...] = ("a4", "phone"),
    expected: CompositionIdentity | None = None,
    expected_plan_digest: str | None = None,
    base_style: str = "magazine",
) -> ReplayReceipt:
    """Compose twice and return one closed ReplayReceipt v1 for the preview fixture."""
    states: dict[str, CheckState] = dict.fromkeys(CHECK_NAMES, "pass")
    for name in SKIPPED_STORED | SKIPPED_TODO:
        states[name] = "skipped"
    reasons: list[ReplayReason] = []
    identity = build_section_identity(style, contract, input_, base_style=base_style)
    first = compose_sections(style, contract, input_, frames=frames, page_id=style.name)
    refused = [frame for frame, result in first.items() if result.refused]
    if refused:
        states["plan"] = "fail"
        reasons.append(
            ReplayReason(
                code="presentation_unavailable",
                params={"frame": refused[0]},
            )
        )
        return _receipt(identity, states, reasons, status="unavailable", complete=False)
    second = compose_sections(style, contract, input_, frames=frames, page_id=style.name)
    plan_digest = _plan_digest(first)
    other_digest = _plan_digest(second)
    diverged = False
    if plan_digest != other_digest:
        diverged = True
        states["plan"] = "fail"
        reasons.append(ReplayReason(code="plan_differs", params={"cause": "unstable"}))
    if expected_plan_digest is not None and plan_digest != expected_plan_digest:
        diverged = True
        states["plan"] = "fail"
        reasons.append(ReplayReason(code="plan_differs", params={"scope": "preview"}))
    if expected is not None:
        if expected.identity_digest != identity.identity_digest:
            diverged = True
            reasons.append(ReplayReason(code="identity_digest_differs"))
        engine_now = identity.engine.model_dump(mode="json")
        engine_then = expected.engine.model_dump(mode="json")
        if engine_now != engine_then:
            diverged = True
            states["engine"] = "fail"
            reasons.append(ReplayReason(code="engine_differs"))
        if expected.style.name != identity.style.name or (
            expected.style.version != identity.style.version
        ):
            diverged = True
            states["style"] = "fail"
            reasons.append(
                ReplayReason(code="style_digest_differs", params={"field": "name_version"})
            )
        if (
            expected.style.base_style_digest != identity.style.base_style_digest
            or expected.style.merged_style_digest != identity.style.merged_style_digest
            or expected.style.frames_digest != identity.style.frames_digest
        ):
            diverged = True
            states["style"] = "fail"
            reasons.append(ReplayReason(code="style_digest_differs"))
        now_pack = identity.style.pack.model_dump(mode="json") if identity.style.pack else None
        then_pack = expected.style.pack.model_dump(mode="json") if expected.style.pack else None
        if now_pack != then_pack:
            diverged = True
            states["style"] = "fail"
            if (now_pack or {}).get("digest") != (then_pack or {}).get("digest"):
                reasons.append(ReplayReason(code="pack_digest_differs"))
            if (now_pack or {}).get("presentation_digest") != (then_pack or {}).get(
                "presentation_digest"
            ):
                reasons.append(ReplayReason(code="presentation_digest_differs"))
        if expected.presentation.presentation_digest != identity.presentation.presentation_digest:
            diverged = True
            states["presentation"] = "fail"
            reasons.append(ReplayReason(code="presentation_digest_differs"))
        if expected.presentation.words_digest != identity.presentation.words_digest:
            diverged = True
            states["presentation"] = "fail"
            reasons.append(ReplayReason(code="words_digest_differs"))
        now_section = identity.composition.section
        then_section = expected.composition.section
        if now_section is None or then_section is None:
            diverged = True
            states["sections"] = "fail"
            reasons.append(ReplayReason(code="scope_editorial_only"))
        else:
            if (
                now_section.contract_digest != then_section.contract_digest
                or now_section.sheet != then_section.sheet
            ):
                diverged = True
                states["sections"] = "fail"
                reasons.append(ReplayReason(code="contract_digest_differs"))
            if now_section.offers_digest != then_section.offers_digest:
                diverged = True
                states["inputs"] = "fail"
                reasons.append(
                    ReplayReason(code="identity_digest_differs", params={"scope": "inputs"})
                )
        now_facts = [one.model_dump(mode="json") for one in identity.materials.picture_facts]
        then_facts = [one.model_dump(mode="json") for one in expected.materials.picture_facts]
        if now_facts != then_facts:
            diverged = True
            states["materials"] = "fail"
            states["picture_facts"] = "fail"
            reasons.append(ReplayReason(code="picture_facts_differs"))
    if not diverged:
        reasons.append(ReplayReason(code="scope_unstored_preview"))
    else:
        reasons.append(ReplayReason(code="scope_unstored_preview"))
    unique: list[ReplayReason] = []
    seen: set[tuple[str, tuple[tuple[str, object], ...]]] = set()
    for one in reasons:
        key = (str(one.code), tuple(sorted(one.params.items())))
        if key not in seen:
            seen.add(key)
            unique.append(one)
    return _receipt(
        identity,
        states,
        unique,
        status="diverged" if diverged else "match",
        complete=True,
    )


__all__ = ["preview_receipt"]
