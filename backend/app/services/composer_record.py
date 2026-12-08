"""Which engine composed an edition, and the one rule that binds the claim.

`editions.composer_version` is a statement about **which engine produced this
row** (ADR-0082). A constant that no artifact checks is a label, not a claim:
three days of `--measured` estimated because nothing could make it refuse, and a
`composer_version` that names the new engine while the stored paper came from the
old one is the same defect wearing a version string.

So the rule lives here, once, and `write_edition` enforces it at the boundary:

- a version that names an engine which stores a plan (`intent/<schema>`,
  `curated/<schema>`) is written only when that engine's plan is stored on the same row;
- a legacy version is written only when no plan is stored.

Which engine stores a plan is one table (`PLAN_PREFIXES`), not a chain of `startswith`
calls: a third engine adds a line here, and a version naming an engine this code has
never heard of cannot borrow another engine's rule.

Nothing here composes. One function makes the version from the artifact, one
checks the pair, and one builds a reason the edition can be read back with.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.common import SCHEMA_VERSION

INTENT_PREFIX = "intent/"
"""The prefix a version carries when the intent engine composed the edition."""

CURATED_PREFIX = "curated/"
"""The prefix a version carries when the curated engine composed the edition (ADR-0089)."""

PLAN_PREFIXES = (INTENT_PREFIX, CURATED_PREFIX)
"""The engines that store a plan on the edition row, and so earn a version naming them."""

REASON_KIND = "composer"
"""`{kind, code, params}`: every reason about *which engine decided* uses this."""

FELL_BACK = "fell-back"
"""The new engine refused and the legacy path printed the paper."""


class ComposerBindingError(ValueError):
    """`composer_version` and the stored artifact disagree.

    Raised before a row is written, so an edition can never carry a claim about
    an engine whose work is not on it.
    """


def intent_version(plan: Mapping[str, object]) -> str:
    """The version string the intent engine's *stored plan* earns.

    Derived from the plan, never typed beside it: the schema number is what the
    reader of the record needs in order to parse it.
    """
    schema = plan.get("schema")
    return f"{INTENT_PREFIX}{schema if isinstance(schema, int) else 0}"


def plan_index_rows(plan: object) -> int | None:
    """The rows the plan reserved for the index line, or `None` when it states none.

    `contents.attach` puts the record on the sheet that draws it, so the count is read from the
    plan's own page and never recomputed: the sheet draws inside what the plan charged, and a
    second computation in the API would be the author `TASK-DK0351` removed. `None` is a real
    answer — an edition composed before the count was stated carries no plan — which is why the
    reader keeps its own arithmetic as a fallback.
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
    """Refuse a version that does not name the engine whose work is stored."""
    engine = next((prefix for prefix in PLAN_PREFIXES if version.startswith(prefix)), None)
    has_plan = plan is not None
    if engine is not None and not has_plan:
        raise ComposerBindingError(
            f"composer_version {version!r} names the {engine} engine, but no plan is stored"
        )
    if has_plan and engine is None:
        raise ComposerBindingError(
            f"composer_version {version!r} names another engine, but a plan is stored"
        )

    if engine == CURATED_PREFIX and plan is not None:
        schema = version.removeprefix(CURATED_PREFIX)
        editorial = plan.get("editorial")
        if (
            schema != SCHEMA_VERSION
            or not isinstance(editorial, Mapping)
            or editorial.get("schema_version") != schema
            or not page_plans
            or any(page.get("schema_version") != schema for page in page_plans.values())
        ):
            raise ComposerBindingError(
                "curated version must match editorial and every stored page plan"
            )


def composer_reason(code: str, **params: object) -> dict[str, object]:
    """A stored reason about the engine, in the shape every reason takes."""
    return {"kind": REASON_KIND, "code": code, "params": params}
