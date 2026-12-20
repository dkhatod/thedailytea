"""Validate the contract versions entering a new page composition."""

from collections.abc import Mapping

from app.curated.contracts.common import SCHEMA_VERSION
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Style

from .placement_errors import FlowError


def require_current_inputs(
    style: Style, plan: EditorialPlan, facts: Mapping[str, ItemFacts]
) -> None:
    """Never label a page plan current when any of its inputs is historical."""
    if (
        style.schema_version != SCHEMA_VERSION
        or plan.schema_version != SCHEMA_VERSION
        or any(item.schema_version != SCHEMA_VERSION for item in facts.values())
    ):
        raise FlowError(f"new compositions require schema version {SCHEMA_VERSION} inputs")
