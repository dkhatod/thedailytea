"""The style-row issues the pack front door reports before compose.

One owner for the rules a checked pack shares with `preview`: the house contract checks,
the block-row vocabulary, and the width tables the typeset loader measures with. A pack
issue is a code, a message and a fix; the front door renders it as a finding or a refusal.
"""

from __future__ import annotations

from dataclasses import dataclass

from .contracts import block_rows, kind_policy
from .contracts.form_route import passes_predicate
from .contracts.primitive_walk import walk_primitives
from .contracts.rules import (
    ContractError,
    check_style_body_kinds,
    check_style_fonts,
    check_style_sections,
)
from .contracts.style import Style
from .flow.cut_tables import cut_table_gaps


def check_block_roles(style: Style) -> None:
    roles = sorted(style.types)
    for name, block in style.blocks.items():
        for primitive in walk_primitives(block.primitives):
            if primitive.type != "text":
                continue
            role = primitive.style or "body"
            if role in style.types:
                continue
            raise ValueError(
                f"blocks[{name!r}] text style {role!r} is not a type role in this style; "
                f"allowed: {', '.join(roles) or 'none'}."
            )


def check_listing_claims(style: Style) -> None:
    coming_up = kind_policy.coming_up_kinds()
    for row in style.desks:
        spec = style.formats.get(row.format)
        if spec is None or (spec.listing_days is None and not spec.prints_all):
            continue
        for predicate in row.claim:
            if predicate.path != "facts.kind":
                continue
            if not any(passes_predicate(predicate, kind) for kind in coming_up):
                continue
            where = (
                f"prints_all format {row.format!r}"
                if spec.prints_all
                else f"format {row.format!r} with listing_days={spec.listing_days}"
            )
            raise ValueError(
                f"desks[{row.id!r}].claim matches kind(s) {', '.join(coming_up)} on "
                f"{where}; those kinds print in the end panel's Coming up, never as desk "
                "rows; allowed: claim a lawful kind such as facts.kind == 'event' on a dated "
                "listing or 'article' on a prints_all format, or drop the listing format "
                "from this desk."
            )


@dataclass(frozen=True)
class StyleIssue:
    code: str
    message: str
    fix: str


def style_issues(style: Style) -> list[StyleIssue]:
    issues: list[StyleIssue] = []
    checks = (
        check_style_fonts,
        check_style_body_kinds,
        check_style_sections,
        check_block_roles,
        check_listing_claims,
    )
    for check in checks:
        try:
            check(style)
        except (ContractError, ValueError) as error:
            issues.append(
                StyleIssue(
                    "style_invalid",
                    str(error),
                    "Change the pack row the message names (its face, block, section or desk "
                    "claim); check and preview run the same house loader rules.",
                )
            )
    for reason in block_rows.check(style):
        issues.append(
            StyleIssue(
                "block_contract",
                f"{reason.kind} {reason.code} {dict(reason.params)}",
                "Fix the block row named in the pack; the reader draws only declared primitives.",
            )
        )
    for _cut, metrics_id, detail in cut_table_gaps(style):
        if metrics_id:
            fix = (
                "Add the width table under "
                f"backend/app/curated/typeset/metrics/{metrics_id}.json measured from the "
                "shipped face (preview loads this same table), or name a cut the style "
                "already measures."
            )
        else:
            fix = (
                "State metrics_id on the cut in faces.json and ship "
                "backend/app/curated/typeset/metrics/<id>.json, or remove the cut."
            )
        issues.append(StyleIssue("font_metrics_missing", detail, fix))
    return issues
