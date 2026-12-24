"""The style-row issues the pack front door reports before compose.

One owner for the rules a checked pack shares with `preview`: the house contract checks,
the block-row vocabulary, and the width tables the typeset loader measures with. A pack
issue is a code, a message and a fix; the front door renders it as a finding or a refusal.
"""

from __future__ import annotations

from dataclasses import dataclass

from .contracts import block_rows
from .contracts.rules import (
    ContractError,
    check_style_body_kinds,
    check_style_fonts,
    check_style_sections,
)
from .contracts.style import Style
from .contracts.style_checks import check_block_roles, check_listing_claims
from .flow.cut_tables import cut_table_gaps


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
                    "Fix the pack row or face/block/section it names; "
                    "the house loaders own the shape.",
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
