"""The procedural section path: negotiate a measured fit and build a PagePlan.

One section is a sequence of atomic blocks in reading order. Derived mode arranges
eligible offers by the contract's capability order and priority; arranged mode
follows explicit assignments. Every form is measured with the style's own type and
frame; when a form overflows, optional blocks drop in reverse declared order and whole
article paragraphs may be trimmed at their boundary with a structured reason. Every
block stays atomic, and the emitted primitives carry structured reasons and a colophon.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace

from app.curated.contracts.common import SCHEMA_VERSION, Reason
from app.curated.contracts.page_plan import (
    FrameBox,
    Page,
    PagePlan,
    Primitive,
    PrimitiveRef,
    Provenance,
)
from app.curated.contracts.procedural_section import (
    FormName,
    SectionContract,
    SectionInput,
    SectionOffer,
    reason,
)
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from .cut_tables import cuts_for
from .placement_errors import FlowError
from .section_audition import audition, neutral_contract
from .section_blocks import build_block
from .section_colophon import build_colophon
from .section_obligations import check_obligations
from .section_palette import PaletteResult, derive_palette
from .section_resolve import resolve_section
from .section_result import BuiltBlock, Resolution, SectionResult
from .section_sheet import compose_sheet_section


@dataclass
class Attempt:
    form: FormName
    primitives: list[Primitive]
    blocks: list[BuiltBlock]
    reasons: list[Reason]
    paragraph_limit: int | None
    used_paragraphs: int
    total_paragraphs: int
    dropped: tuple[str, ...]
    slack_px: int
    deepest_px: int


def _block_order(form: str, ordered: Sequence[SectionOffer]) -> list[SectionOffer]:
    del form
    return list(ordered)


def _build_attempt(
    style: Style,
    frame: Frame,
    contract: SectionContract,
    input_: SectionInput,
    resolution: Resolution,
    palette_result: PaletteResult,
    form: FormName,
    active: Sequence[SectionOffer],
    *,
    paragraph_limit: int | None,
    dropped: tuple[str, ...],
    drop_reasons: Sequence[Reason],
    prior: Sequence[Reason],
    cuts: dict[str, Cut],
) -> tuple[Attempt | None, list[Reason]]:
    left = frame.margin_left_px
    width = frame.content_px
    top = frame.margin_top_px
    bottom = frame.height_px - frame.margin_bottom_px
    content_height = bottom - top
    layout = contract.layout
    roles = contract.type_roles
    reasons: list[Reason] = [*prior, *drop_reasons]
    findings: list[Reason] = []
    primitives: list[Primitive] = []
    y = top
    if input_.name:
        from .section_text import text_primitive

        header = text_primitive(
            style,
            frame,
            roles.kicker,
            input_.name,
            x=left,
            y=y,
            width=width,
            cuts=cuts,
            item_id=None,
            group_id=f"section:{input_.id}:header",
            findings=findings,
        )
        if header is not None:
            primitive, box = header
            primitives.append(primitive)
            y = box[1] + box[3] + layout.gap_px
    blocks: list[BuiltBlock] = []
    for index, offer in enumerate(_block_order(form, active)):
        if index:
            y += layout.block_gap_px
        built = build_block(
            style,
            frame,
            contract,
            input_,
            offer,
            form=form,
            block_form=resolution.forms[offer.id],
            is_featured=resolution.featured is not None and offer.id == resolution.featured.id,
            is_hero=resolution.hero is not None and offer.id == resolution.hero.id,
            x=left,
            y=y,
            width=width,
            content_height=content_height,
            cuts=cuts,
            reasons=reasons,
            findings=findings,
            paragraph_limit=paragraph_limit,
        )
        if not built.primitives:
            return None, [*reasons, *findings]
        blocks.append(built)
        primitives.extend(built.primitives)
        y += built.height
    if blocks:
        y += layout.block_gap_px
    colophon_prims, _colophon_box, colophon_h = build_colophon(
        style,
        frame,
        contract,
        input_,
        active,
        form=form,
        featured=resolution.featured.id if resolution.featured is not None else "-",
        palette_source=palette_result.source or "house",
        palette_digest=(palette_result.digest or "none")[:16],
        palette_adjustments=palette_result.adjustments,
        palette_fallback=palette_result.fallback_cause,
        x=left,
        y=y,
        width=width,
        cuts=cuts,
        findings=findings,
    )
    if colophon_prims:
        primitives.extend(colophon_prims)
        y += colophon_h
    reasons.extend(findings)
    offsets: dict[str, int] = {}
    cursor = 0
    for block in blocks:
        offsets[block.source_id] = cursor
        cursor += len(block.primitives)
    problems = check_obligations(resolution.obligations, blocks, offsets)
    if problems:
        reasons.extend(problems)
        return None, reasons
    deepest = max((p.y_px + p.h_px for p in primitives), default=top)
    if deepest > bottom:
        reasons.append(
            reason(
                "form_rejected",
                "layout",
                form=form,
                cause="page_budget",
                needed_px=deepest - top,
                room_px=content_height,
            )
        )
        return None, reasons
    used = max((block.used_paragraphs for block in blocks), default=0)
    total = max((block.total_paragraphs for block in blocks), default=0)
    return (
        Attempt(
            form=form,
            primitives=primitives,
            blocks=blocks,
            reasons=reasons,
            paragraph_limit=paragraph_limit,
            used_paragraphs=used,
            total_paragraphs=total,
            dropped=dropped,
            slack_px=max(0, bottom - deepest),
            deepest_px=deepest,
        ),
        reasons,
    )


def _plan_from_attempt(
    style: Style,
    frame: Frame,
    input_: SectionInput,
    palette_result: PaletteResult,
    attempt: Attempt,
    *,
    page_id: str,
    edition_id: str,
    resolution: Resolution,
) -> SectionResult:
    reasons = list(attempt.reasons)
    reasons.append(
        reason(
            "form_chosen",
            "layout",
            form=attempt.form,
            height_px=attempt.deepest_px - frame.margin_top_px,
            room_px=frame.height_px - frame.margin_top_px - frame.margin_bottom_px,
            slack_px=attempt.slack_px,
        )
    )
    reasons.append(
        reason(
            "fit_measured",
            "layout",
            form=attempt.form,
            deepest_px=attempt.deepest_px,
            bottom_px=frame.height_px - frame.margin_bottom_px,
            slack_px=attempt.slack_px,
        )
    )
    if attempt.paragraph_limit is not None and attempt.used_paragraphs < attempt.total_paragraphs:
        source = next(
            (
                block.source_id
                for block in attempt.blocks
                if block.kind == "prose" and block.used_paragraphs < block.total_paragraphs
            ),
            "-",
        )
        words_kept = next(
            (block.words_kept for block in attempt.blocks if block.source_id == source),
            0,
        )
        words_total = next(
            (block.words_total for block in attempt.blocks if block.source_id == source),
            0,
        )
        reasons.append(
            reason(
                "body_truncated",
                "layout",
                source=source,
                kept=attempt.used_paragraphs,
                total=attempt.total_paragraphs,
                words_kept=words_kept,
                words_total=words_total,
            )
        )
    page = Page(
        n=1,
        role="body",
        section=input_.id,
        desk=page_id,
        palette=palette_result.palette,
        slack_px=attempt.slack_px,
        primitives=attempt.primitives,
        reasons=reasons,
    )
    plan = PagePlan(
        schema_version=SCHEMA_VERSION,
        edition_id=edition_id,
        frame_id=frame.frame_id,
        frame_box=FrameBox(width_px=frame.width_px, height_px=frame.height_px),
        style_id=style.name,
        provenance=Provenance(
            engine="curated",
            engine_version="1",
            style_name=style.name,
            style_version=style.version,
            contract_versions={
                "facts": SCHEMA_VERSION,
                "editorial": SCHEMA_VERSION,
                "style": SCHEMA_VERSION,
                "page_plan": SCHEMA_VERSION,
            },
        ),
        palette=palette_result.palette,
        pages=[page],
        reading_order=[
            PrimitiveRef(page_n=1, index=index) for index in range(len(attempt.primitives))
        ],
        findings=[],
    )
    return SectionResult(
        frame_id=frame.frame_id,
        form=attempt.form,
        plan=plan,
        reasons=tuple(reasons),
        refused=False,
        used_paragraphs=attempt.used_paragraphs,
        total_paragraphs=attempt.total_paragraphs,
        dropped=attempt.dropped,
        runs={"resolution": resolution, "palette": palette_result, "blocks": attempt.blocks},
    )


def _timeline_policy_problems(
    style: Style, contract: SectionContract, resolution: Resolution
) -> tuple[Reason, ...]:
    from .section_text import word

    selected = contract.presentation
    recipes = style.presentation.recipes.timeline if selected is not None else {}
    recipe = recipes.get(selected.timeline) if selected is not None else None
    mode = recipe.undated.mode if recipe is not None else "refuse"
    word_key = recipe.undated.word_key if recipe is not None else "section.event.undated"
    problems: list[Reason] = []
    for offer in resolution.ordered:
        if resolution.forms.get(offer.id) != "start_times":
            continue
        undated = [event for event in offer.facts.events if not event.at]
        if not undated:
            continue
        if mode != "tail":
            for event in undated:
                problems.append(
                    reason(
                        "event_invalid",
                        "source",
                        source=offer.id,
                        event=event.id or "unidentified",
                        need="id, label, aware at",
                    )
                )
        elif not word(style, word_key):
            problems.append(reason("word_missing", "layout", key=word_key))
    return tuple(problems)


def compose_section(
    style: Style,
    contract: SectionContract,
    input_: SectionInput,
    frame_id: str = "a4",
    *,
    page_id: str | None = None,
    edition_id: str | None = None,
) -> SectionResult:
    """Resolve the request, audition coverage across forms, and emit a PagePlan."""
    frame = next((one for one in style.frames if one.frame_id == frame_id), None)
    if frame is None:
        raise FlowError(f"the style has no frame {frame_id!r}")
    resolution = resolve_section(contract, input_)
    if resolution.status != "ok":
        return SectionResult(
            frame_id=frame_id,
            form=None,
            plan=None,
            reasons=resolution.reasons,
            refused=True,
        )
    policy_problems = _timeline_policy_problems(style, contract, resolution)
    if policy_problems:
        return SectionResult(
            frame_id=frame_id,
            form=None,
            plan=None,
            reasons=policy_problems,
            refused=True,
        )
    palette_result = derive_palette(
        style, contract.palette_targets, resolution.palette_source, resolution.palette_rule
    )
    if contract.presentation is not None and any(
        resolution.forms.get(offer.id) == "ordered_rows" for offer in resolution.ordered
    ):
        return compose_sheet_section(
            style,
            contract,
            input_,
            resolution,
            palette_result,
            frame,
            page_id=page_id,
            edition_id=edition_id,
        )
    base_reasons = [*resolution.reasons, *palette_result.reasons]
    form_list = tuple(
        input_.form_preference
        if input_.form_preference
        else contract.forms_for(input_.intent.emphasis)
    ) or tuple(contract.forms)
    cuts = cuts_for(style)
    audition_contract = neutral_contract(contract)
    tried: list[Reason] = []

    def build_trial(
        form: FormName,
        active: Sequence[SectionOffer],
        *,
        paragraph_limit: int | None,
        dropped: tuple[str, ...],
        drop_reasons: Sequence[Reason],
        prior: Sequence[Reason],
    ) -> tuple[Attempt | None, list[Reason]]:
        return _build_attempt(
            style,
            frame,
            audition_contract,
            input_,
            resolution,
            palette_result,
            form,
            active,
            paragraph_limit=paragraph_limit,
            dropped=dropped,
            drop_reasons=drop_reasons,
            prior=prior,
            cuts=cuts,
        )

    pick = audition(
        audition_contract,
        input_,
        resolution,
        form_list,
        base_reasons,
        tried,
        build_trial,
        trim=False,
    )
    if pick is None:
        article_sources = [
            offer
            for offer in resolution.ordered
            if resolution.forms[offer.id] == "prose"
            and len([p for p in offer.facts.body if p.strip()]) > 1
        ]
        if article_sources:
            pick = audition(
                audition_contract,
                input_,
                resolution,
                form_list,
                base_reasons,
                tried,
                build_trial,
                trim=True,
            )
    if pick is not None:
        attempt, active, dropped, drop_reasons, prior, yield_reason = pick
        final_attempt = attempt
        if yield_reason is not None:
            prior = [*prior, yield_reason]
        if contract.layout.seed_jitter_px > 0:
            decorated, _trail = _build_attempt(
                style,
                frame,
                contract,
                input_,
                resolution,
                palette_result,
                attempt.form,
                active,
                paragraph_limit=attempt.paragraph_limit,
                dropped=dropped,
                drop_reasons=drop_reasons,
                prior=prior,
                cuts=cuts,
            )
            if decorated is not None:
                final_attempt = decorated
            elif yield_reason is not None:
                final_attempt = replace(attempt, reasons=[*attempt.reasons, yield_reason])
        elif yield_reason is not None:
            final_attempt = replace(attempt, reasons=[*attempt.reasons, yield_reason])
        return _plan_from_attempt(
            style,
            frame,
            input_,
            palette_result,
            final_attempt,
            page_id=page_id or style.name,
            edition_id=edition_id or page_id or style.name,
            resolution=resolution,
        )
    reasons = [
        *base_reasons,
        *tried,
        reason(
            "no_form_fit",
            "layout",
            forms=len(form_list),
            room_px=frame.height_px - frame.margin_top_px - frame.margin_bottom_px,
            reasons=len(tried),
        ),
    ]
    return SectionResult(
        frame_id=frame_id,
        form=None,
        plan=None,
        reasons=tuple(reasons),
        refused=True,
    )


def compose_sections(
    style: Style,
    contract: SectionContract,
    input_: SectionInput,
    frames: Sequence[str] = (),
    *,
    page_id: str | None = None,
    edition_id: str | None = None,
) -> dict[str, SectionResult]:
    """Compose the same section in every requested frame (or every style frame)."""
    chosen = tuple(frames) or tuple(frame.frame_id for frame in style.frames)
    return {
        frame_id: compose_section(
            style, contract, input_, frame_id, page_id=page_id, edition_id=edition_id
        )
        for frame_id in chosen
    }


__all__ = [
    "Attempt",
    "Resolution",
    "SectionResult",
    "check_obligations",
    "compose_section",
    "compose_sections",
    "resolve_section",
]
