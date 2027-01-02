"""One pool candidate as the facts builder reads it, and why an item was left out.

Split out of `curated_compose.py` (which sat at its recorded budget) so the shapes
`cap_source_pool` and `CuratedComposeService.facts` hand the builder and the refusal
records own a small module; `curated_compose` imports both names back.
"""

from __future__ import annotations

import hashlib
import json
from collections import OrderedDict
from collections.abc import Mapping
from typing import cast

from sqlalchemy.ext.asyncio import AsyncSession

from app.curated.contracts.facts import ItemFacts
from app.curated.facts import FactsError, StoredVersion, build_facts
from app.curated.facts.dividers import SourcePictures
from app.curated.facts.source_names import host_of
from app.curated.facts.values import text
from app.repositories.editions import PoolCandidate
from app.repositories.plugin_manifests import list_manifests
from thedailytea_sdk.manifest import PluginDeclarations, declarations_from_stored

#: How many built item facts one worker keeps: one issue's capped pool (`SOURCE_POOL_CAP`
#: times the sources) plus a day's new items. Bounded so a long-lived worker's memory is a
#: stated ceiling, never an unbounded growth; the facts are immutable (frozen models) and
#: keyed by their whole content, so a hit is the same facts a rebuild would state.
FACTS_MEMO_LIMIT = 512


class _FactsMemo:
    """A bounded per-process memo of `build_facts`, keyed by the exact content it reads."""

    def __init__(self, limit: int = FACTS_MEMO_LIMIT) -> None:
        self._limit = limit
        self._items: OrderedDict[str, tuple[bool, object]] = OrderedDict()

    def get(self, key: str) -> tuple[bool, object] | None:
        hit = self._items.get(key)
        if hit is not None:
            self._items.move_to_end(key)
        return hit

    def put(self, key: str, value: tuple[bool, object]) -> None:
        self._items[key] = value
        self._items.move_to_end(key)
        while len(self._items) > self._limit:
            self._items.popitem(last=False)

    def clear(self) -> None:
        self._items.clear()


_FACTS = _FactsMemo()


def facts_context_key(
    stored: StoredVersion,
    *,
    siblings: tuple[str, ...],
    source_pictures: SourcePictures,
    named_hosts: Mapping[str, str],
) -> str:
    """One digest of the item-local context `build_facts` reads beside the version itself."""
    address = stored.url or text(stored.payload.get("url"))
    host = host_of(address)
    payload = json.dumps(
        [
            list(siblings),
            dict(source_pictures.get(stored.source_id) or {}),
            [host, (named_hosts or {}).get(host)],
        ],
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def facts_key(stored: StoredVersion, *, siblings: tuple[str, ...], context_key: str) -> str:
    """The exact content identity of one `build_facts` call: the version and its context."""
    digest = hashlib.sha256(
        json.dumps(stored.payload, sort_keys=True, separators=(",", ":"), default=str).encode(
            "utf-8"
        )
    ).hexdigest()
    return json.dumps(
        [
            "facts-v1",
            stored.item_id,
            stored.version_id,
            stored.source_id,
            stored.plugin_id,
            stored.type,
            stored.title or "",
            stored.url or "",
            stored.published_at.isoformat() if stored.published_at is not None else "",
            stored.outlet or "",
            stored.stated_name or "",
            sorted(stored.behaviours),
            stored.facts_contract or "",
            list(stored.facts_capabilities),
            digest,
            list(siblings),
            context_key,
        ],
        separators=(",", ":"),
    )


def facts_with_memo(
    stored: StoredVersion,
    *,
    siblings: tuple[str, ...],
    source_pictures: SourcePictures,
    named_hosts: Mapping[str, str],
) -> ItemFacts:
    """`build_facts` through the bounded content memo (a refusal is remembered too)."""
    key = facts_key(
        stored,
        siblings=siblings,
        context_key=facts_context_key(
            stored,
            siblings=siblings,
            source_pictures=source_pictures,
            named_hosts=named_hosts,
        ),
    )
    hit = _FACTS.get(key)
    if hit is not None:
        ok, value = hit
        if ok:
            return cast(ItemFacts, value)
        raise FactsError(str(value))
    try:
        built = build_facts(
            stored,
            siblings=siblings,
            source_pictures=source_pictures,
            named_hosts=named_hosts,
        )
    except FactsError as error:
        _FACTS.put(key, (False, str(error)))
        raise
    _FACTS.put(key, (True, built))
    return built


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


async def load_plugin_declarations(session: AsyncSession) -> dict[str, PluginDeclarations]:
    """Read every loaded plugin's closed facts/behaviour declaration once per capture."""
    rows = await list_manifests(session)
    return {
        str(row["id"]): declarations_from_stored(row["manifest"])
        for row in rows
        if isinstance(row.get("manifest"), Mapping)
    }


def _stored(
    candidate: PoolCandidate,
    *,
    outlet: str | None,
    plugin_id: str,
    stated_name: str | None = None,
    declarations: PluginDeclarations | None = None,
) -> StoredVersion:
    """One pool candidate as the facts builder reads it: one immutable version."""
    declared = declarations or PluginDeclarations()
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
        behaviours=declared.behaviours,
        facts_contract=declared.facts_contract,
        facts_capabilities=declared.facts_capabilities,
    )
