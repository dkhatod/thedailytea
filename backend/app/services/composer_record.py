"""Which engine composed an edition, and the one rule that binds the claim.

`editions.composer_version` is a statement about **which engine produced this
row** (ADR-0089; ADR-0088 am.38). A constant that no artifact checks is a label, not a claim:
three days of `--measured` estimated because nothing could make it refuse, and a
`composer_version` that names the new engine while the stored paper came from the
old one is the same defect wearing a version string.

So the rule lives here, once, and `write_edition` enforces it at the boundary:
the one current version (`curated/<schema>`) is written only when that engine's
plan is stored on the same row and names the same schema.

Nothing here composes. One function checks the pair, and one reads the index
count from the stored plan.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.common import SCHEMA_VERSION
from app.curated.contracts.procedural_section import SectionComposerRecord

CURRENT_VERSION = f"curated/{SCHEMA_VERSION}"
"""The one version the curated composer writes: the only one a stored edition may carry."""
REASON_KIND = "composer"
"""`{kind, code, params}`: every reason about *which engine decided* uses this."""


class ComposerBindingError(ValueError):
    """`composer_version` and the stored artifact disagree.

    Raised before a row is written, so an edition can never carry a claim about
    an engine whose work is not on it.
    """


def plan_index_rows(plan: object) -> int | None:
    """The rows the plan reserved for the index line, or `None` when it states none.

    `contents.attach` puts the record on the sheet that draws it, so the count is read from the
    plan's own page and never recomputed.
    """
    pages = plan.get("pages") if isinstance(plan, Mapping) else None
    for page in pages if isinstance(pages, list) else ():
        record = page.get("index") if isinstance(page, Mapping) else None
        rows = record.get("rows") if isinstance(record, Mapping) else None
        if isinstance(rows, int) and not isinstance(rows, bool):
            return rows
    return None


def check_binding(
    version: str,
    plan: Mapping[str, object] | None,
    page_plans: Mapping[str, Mapping[str, object]] | None = None,
) -> None:
    """Refuse a version or plan that does not match the one current engine."""
    if version != CURRENT_VERSION:
        raise ComposerBindingError(
            f"composer_version {version!r} is not the current {CURRENT_VERSION!r}"
        )
    if plan is None:
        raise ComposerBindingError("the curated version requires a stored plan")
    schema = SCHEMA_VERSION
    if not page_plans or any(page.get("schema_version") != schema for page in page_plans.values()):
        raise ComposerBindingError(
            "curated version must match editorial or section and every stored page plan"
        )
    editorial = plan.get("editorial")
    section = plan.get("section")
    if editorial is not None and section is not None:
        raise ComposerBindingError("a composer plan names one composition kind")
    if editorial is not None:
        if not isinstance(editorial, Mapping) or editorial.get("schema_version") != schema:
            raise ComposerBindingError(
                "curated version must match editorial and every stored page plan"
            )
        return
    if section is None or set(plan) != {"section"} or not isinstance(section, Mapping):
        raise ComposerBindingError(
            "curated version requires an editorial or section composer record"
        )
    try:
        record = SectionComposerRecord.model_validate(section)
    except ValueError as error:
        raise ComposerBindingError("the section composer record is invalid") from error
    if record.schema_version != schema:
        raise ComposerBindingError("the section composer record schema does not match")
    for page in page_plans.values():
        provenance = page.get("provenance")
        if not isinstance(provenance, Mapping):
            continue
        if (
            provenance.get("style_name") != record.style_name
            or provenance.get("style_version") != record.style_version
        ):
            raise ComposerBindingError("section page plans must match the composer record style")
