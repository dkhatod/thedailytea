"""Content-derived, contrast-safe palette for a procedural section.

The palette comes from the selected picture's measured `PicturePalette` clusters and
is bound to that picture's measured content digest; missing facts or failed contrast
fall back to the style's house Look palette with a structured reason. The procedure
is deterministic and reads only contracts, never the image bytes.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.curated.contracts.common import Reason, contrast_ratio, luminance, mix
from app.curated.contracts.page_plan import Palette
from app.curated.contracts.palette import (
    RULE_SHARES,
    muted_ink,
    palette_for_look,
    rule_slots,
)
from app.curated.contracts.palette import (
    palette as house_palette,
)
from app.curated.contracts.picture_facts import PaletteCluster, of
from app.curated.contracts.procedural_section import PaletteTargets, SectionOffer, reason
from app.curated.contracts.style import Style

PALETTE_REVISION = "section-palette-v1"


@dataclass(frozen=True)
class PaletteResult:
    palette: Palette
    reasons: tuple[Reason, ...]
    source: str | None
    digest: str | None
    adjustments: int
    fallback_cause: str | None
    swatches: tuple[str, ...] = ()


def _house(style: Style) -> Palette:
    look = style.chosen_look()
    return palette_for_look(style, look) if look is not None else house_palette(style)


def _rank(
    clusters: tuple[PaletteCluster, ...],
) -> tuple[PaletteCluster, PaletteCluster, PaletteCluster]:
    darkest = min(clusters, key=lambda c: (luminance(c.hex), c.hex))
    lightest = max(clusters, key=lambda c: (luminance(c.hex), c.hex))
    candidates = [c for c in clusters if c.hex not in (darkest.hex, lightest.hex)]
    pool = candidates or list(clusters)
    accent = max(pool, key=lambda c: (round(c.C * (0.35 + c.share), 6), c.C, c.share, c.hex))
    return darkest, lightest, accent


def _step_to_contrast(
    colour: str, toward: str, ground: str, target: float, *, steps: int = 40
) -> tuple[str, float, bool]:
    if contrast_ratio(colour, ground) >= target:
        return colour, round(contrast_ratio(colour, ground), 2), True
    for step in range(1, steps + 1):
        candidate = mix(colour, toward, step / steps)
        ratio = contrast_ratio(candidate, ground)
        if ratio >= target:
            return candidate, round(ratio, 2), True
    return colour, round(contrast_ratio(colour, ground), 2), False


def _built(
    style: Style,
    house: Palette,
    *,
    paper: str,
    ink: str,
    accent: str,
    soft: str,
) -> Palette:
    shares = style.tokens.rule or RULE_SHARES
    paper_rules = rule_slots(ink, paper, shares)
    stock_rules = rule_slots(house.chalk, house.stock, shares)
    top = house.model_dump()
    top.update(
        {
            "paper": paper,
            "ink": ink,
            "accent": accent,
            "accent_paper": accent,
            "soft": soft,
            "mat": mix(paper, accent, 0.12),
            "mat_stock": mix(house.stock, accent, 0.12),
            **paper_rules,
            **{f"{name}_stock": colour for name, colour in stock_rules.items()},
        }
    )
    top["muted_stock"] = muted_ink(house.chalk, house.stock)
    return Palette(**top)


def derive_palette(
    style: Style,
    targets: PaletteTargets,
    source: SectionOffer | None,
    rule: str | None,
) -> PaletteResult:
    """Derive the page palette from the selected picture, or fall back to the house Look."""
    house = _house(style)
    picture = source.picture if source is not None else None
    if source is None or picture is None:
        return PaletteResult(
            palette=house,
            reasons=(
                reason(
                    "fallback",
                    "palette",
                    cause="no_image_source",
                    revision=PALETTE_REVISION,
                    rule=rule or "none",
                ),
            ),
            source=None,
            digest=None,
            adjustments=0,
            fallback_cause="no_image_source",
        )
    facts = of(picture)
    digest = facts.content_hash
    palette_facts = facts.palette
    clusters = palette_facts.clusters if palette_facts is not None else ()
    if palette_facts is None or not clusters:
        return _fallback(house, source.id, digest, rule, "no_picture_palette")
    if not digest:
        return _fallback(house, source.id, None, rule, "unmeasured_content_hash")
    darkest, lightest, accent_cluster = _rank(clusters)
    swatches = tuple(
        one.hex.lower()
        for one in sorted(clusters, key=lambda one: (luminance(one.hex), one.C, one.hex))
    )
    if accent_cluster.C < 0.02:
        return _fallback(house, source.id, digest, rule, "no_chromatic_swatch")
    paper = mix(house.paper, lightest.hex.lower(), targets.paper_tint)
    initial_ink = darkest.hex.lower()
    ink, ink_ratio, ink_ok = _step_to_contrast(initial_ink, house.ink, paper, targets.ink)
    if not ink_ok:
        return _fallback(house, source.id, digest, rule, "ink_contrast_unmet")
    initial_accent = accent_cluster.hex.lower()
    accent, accent_ratio, accent_ok = _step_to_contrast(initial_accent, ink, paper, targets.accent)
    if not accent_ok:
        return _fallback(house, source.id, digest, rule, "accent_contrast_unmet")
    initial_soft = mix(ink, paper, 0.55)
    soft, soft_ratio, soft_ok = _step_to_contrast(initial_soft, ink, paper, targets.soft)
    if not soft_ok:
        return _fallback(house, source.id, digest, rule, "soft_contrast_unmet")
    reasons = [
        reason(
            "source_selected",
            "palette",
            source=source.id,
            rule=rule or "hero_image",
            content_hash=digest,
            revision=PALETTE_REVISION,
            swatches=len(clusters),
        ),
        reason(
            "derived",
            "palette",
            source=source.id,
            paper=paper,
            ink=ink,
            accent=accent,
            contrast_revision=PALETTE_REVISION,
        ),
    ]
    adjustments = 0
    if ink != initial_ink:
        adjustments += 1
        reasons.append(
            reason(
                "contrast_adjusted",
                "palette",
                role="ink",
                target=targets.ink,
                initial=initial_ink,
                final=ink,
                achieved=ink_ratio,
            )
        )
    if accent != initial_accent:
        adjustments += 1
        reasons.append(
            reason(
                "accent_adjusted",
                "palette",
                role="accent",
                target=targets.accent,
                initial=initial_accent,
                final=accent,
                achieved=accent_ratio,
            )
        )
    if soft != initial_soft:
        adjustments += 1
        reasons.append(
            reason(
                "soft_adjusted",
                "palette",
                role="soft",
                target=targets.soft,
                initial=initial_soft,
                final=soft,
                achieved=soft_ratio,
            )
        )
    for role, achieved, target in (
        ("ink", ink_ratio, targets.ink),
        ("soft", soft_ratio, targets.soft),
        ("accent", accent_ratio, targets.accent),
    ):
        reasons.append(
            reason(
                "role_contrast",
                "palette",
                role=role,
                target=target,
                achieved=achieved,
                ok=True,
            )
        )
    return PaletteResult(
        palette=_built(style, house, paper=paper, ink=ink, accent=accent, soft=soft),
        reasons=tuple(reasons),
        source=source.id,
        digest=digest,
        adjustments=adjustments,
        fallback_cause=None,
        swatches=swatches,
    )


def _fallback(
    house: Palette,
    source_id: str,
    digest: str | None,
    rule: str | None,
    cause: str,
) -> PaletteResult:
    return PaletteResult(
        palette=house,
        reasons=(
            reason(
                "fallback",
                "palette",
                source=source_id,
                cause=cause,
                revision=PALETTE_REVISION,
                rule=rule or "hero_image",
                content_hash=digest or "unmeasured",
            ),
        ),
        source=None,
        digest=None,
        adjustments=0,
        fallback_cause=cause,
    )


__all__ = ["PALETTE_REVISION", "PaletteResult", "derive_palette"]
