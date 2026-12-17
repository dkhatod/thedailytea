"""One pool candidate as the facts builder reads it, and why an item was left out.

Split out of `curated_compose.py` (which sat at its recorded budget) so the shapes
`cap_source_pool` and `CuratedComposeService.facts` hand the builder and the refusal
records own a small module; `curated_compose` imports both names back.
"""

from __future__ import annotations

from app.curated.facts import StoredVersion
from app.repositories.editions import PoolCandidate


def _left_out(candidate: PoolCandidate, code: str, **params: object) -> dict[str, object]:
    """One item the engine could not read, in the shape every reason takes.

    Two codes: `no_adapter` (its source's plugin states nothing this engine can read, with
    the plugin named) and `facts` (its stored version states too little to make facts, with
    the exception's class name and nothing it said). The sentence `build_facts` raises is
    written for a developer and can name item text, so it stays in the log: a stored reason
    is `{kind, code, params}` and no prose.
    """
    return {
        "item_id": str(candidate.ref.item_id),
        "reason": {"kind": "refusal", "code": code, "params": params},
    }


def _stored(
    candidate: PoolCandidate,
    *,
    outlet: str | None,
    plugin_id: str,
    stated_name: str | None = None,
) -> StoredVersion:
    """One pool candidate as the facts builder reads it: one immutable version."""
    return StoredVersion(
        item_id=str(candidate.ref.item_id),
        version_id=str(candidate.ref.item_version_id),
        source_id=str(candidate.source_id),
        plugin_id=plugin_id,
        type=candidate.item_type,
        payload=candidate.payload,
        title=candidate.title,
        url=candidate.url,
        published_at=candidate.ref.published_at,
        outlet=outlet,
        stated_name=stated_name,
    )
