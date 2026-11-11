"""Which engine composed an edition, and the one rule that binds the claim.

`editions.composer_version` is a statement about **which engine produced this
row** (ADR-0082). A constant that no artifact checks is a label, not a claim:
three days of `--measured` estimated because nothing could make it refuse, and a
`composer_version` that names the new engine while the stored paper came from the
old one is the same defect wearing a version string.

So the rule lives here, once, and `write_edition` enforces it at the boundary:

- a version that names the intent engine (`intent/<plan schema>`) is written only
  when that engine's plan is stored on the same row;
- a legacy version is written only when no plan is stored.

Nothing here composes. One function makes the version from the artifact, one
checks the pair, and one builds a reason the edition can be read back with.
"""

from __future__ import annotations

from collections.abc import Mapping

INTENT_PREFIX = "intent/"
"""The prefix a version carries when the intent engine composed the edition."""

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


def check_binding(version: str, plan: Mapping[str, object] | None) -> None:
    """Refuse a version that does not name the engine whose work is stored."""
    claims_intent = version.startswith(INTENT_PREFIX)
    has_plan = plan is not None
    if claims_intent and not has_plan:
        raise ComposerBindingError(
            f"composer_version {version!r} names the intent engine, but no plan is stored"
        )
    if has_plan and not claims_intent:
        raise ComposerBindingError(
            f"composer_version {version!r} names another engine, but a plan is stored"
        )


def composer_reason(code: str, **params: object) -> dict[str, object]:
    """A stored reason about the engine, in the shape every reason takes."""
    return {"kind": REASON_KIND, "code": code, "params": params}
