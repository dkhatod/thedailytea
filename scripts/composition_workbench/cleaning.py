"""Body cleaning for the experimental composer.

The rules are deliberately small and publisher-independent:

- a paragraph or quote that is only ``(Link)`` is an attribution stub, not copy;
- an image URL that repeats in one body is decoration, so every occurrence goes.

The source scenario is never edited. `clean_scenario` returns a new scenario and
a structured audit. The policy travels on the scenario, so the planner, the
drawing, the verifier and the judge all read the same body without threading a
flag through every call.
"""
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any, Literal
from urllib.parse import unquote, urlsplit, urlunsplit

from .model import Item, Scenario

CLEANING_VERSION = 1

Rule = Literal["link_stub", "repeated_image"]


@dataclass(frozen=True, slots=True)
class CleanPolicy:
    """What a paper asks the cleaner to remove.

    Repeated images are on by default and a paper can turn them off. The
    attribution stub has no editorial value, so it stays on unless a test or a
    diagnostic asks otherwise.
    """

    drop_link_stubs: bool = True
    drop_repeated_images: bool = True

    def as_dict(self) -> dict[str, object]:
        return {
            "version": CLEANING_VERSION,
            "drop_link_stubs": self.drop_link_stubs,
            "drop_repeated_images": self.drop_repeated_images,
        }


@dataclass(frozen=True, slots=True)
class Removed:
    """One source block the cleaner removed, with a machine-readable reason."""

    item_id: str
    source_index: int
    rule: Rule
    params: Mapping[str, object] = field(default_factory=dict)

    def as_dict(self) -> dict[str, object]:
        return {
            "item": self.item_id,
            "index": self.source_index,
            "rule": self.rule,
            "params": dict(self.params),
        }


@dataclass(frozen=True, slots=True)
class CleanAudit:
    """Every removal, plus the policy that produced it."""

    policy: CleanPolicy
    removed: tuple[Removed, ...] = ()

    def as_dict(self) -> dict[str, object]:
        return {
            "policy": self.policy.as_dict(),
            "removed": [entry.as_dict() for entry in self.removed],
            "removed_count": len(self.removed),
        }


_LINK_STUB = re.compile(r"^\(\s*link\s*\)$", re.I)


def image_identity(url: str) -> str:
    """A stable identity for an image occurrence.

    Substack serves one asset through transform prefixes. Decode the embedded
    URL and ignore query and fragment, so a resize does not make a repeat look
    new. Ordinary URLs keep their host and path.
    """
    value = str(url or "").strip()
    proxy = re.search(r"/image/fetch/.*?/(https?%3A%2F%2F.+)$", value, re.I)
    if proxy:
        value = unquote(proxy.group(1))
    parts = urlsplit(value)
    return urlunsplit((parts.scheme.casefold(), parts.netloc.casefold(), parts.path, "", ""))


def clean_body(
    body: Sequence[Mapping[str, object]],
    *,
    item_id: str,
    policy: CleanPolicy | None = None,
) -> tuple[tuple[dict[str, Any], ...], tuple[Removed, ...]]:
    """Return a body with the policy's blocks removed, and the removals.

    Indices are source indices. The caller may materialise a shorter body; the
    audit keeps the original position so a review page can compare before and
    after.
    """
    active = policy or CleanPolicy()
    images = [
        image_identity(str(block.get("url") or ""))
        for block in body
        if block.get("kind") == "image" and block.get("url")
    ]
    repeats = Counter(images)
    kept: list[dict[str, Any]] = []
    removed: list[Removed] = []
    for index, raw in enumerate(body):
        block = dict(raw)
        kind = block.get("kind")
        text = str(block.get("text") or "").strip()
        if active.drop_link_stubs and kind in ("paragraph", "quote") and _LINK_STUB.fullmatch(text):
            removed.append(Removed(item_id, index, "link_stub"))
            continue
        if active.drop_repeated_images and kind == "image" and block.get("url"):
            identity = image_identity(str(block["url"]))
            count = repeats[identity]
            if count > 1:
                removed.append(
                    Removed(
                        item_id,
                        index,
                        "repeated_image",
                        {"identity": identity, "repeat_count": count},
                    )
                )
                continue
        kept.append(block)
    return tuple(kept), tuple(removed)


def clean_item(item: Item, policy: CleanPolicy | None = None) -> tuple[Item, tuple[Removed, ...]]:
    """Clean one item and clear a cover that the policy removed."""
    active = policy or CleanPolicy()
    body, removed = clean_body(item.body, item_id=item.id, policy=active)
    cover = image_identity(item.image) if item.image else None
    dropped_cover = cover is not None and any(
        entry.rule == "repeated_image" and entry.params.get("identity") == cover
        for entry in removed
    )
    if dropped_cover:
        item = replace(item, image=None, image_width=None, image_height=None)
    return replace(item, body=body), removed


def clean_scenario(
    scenario: Scenario, policy: CleanPolicy | None = None
) -> tuple[Scenario, CleanAudit]:
    """Apply the policy to every item and return the audit.

    The policy is stored on the returned scenario. A later `Measure` therefore
    uses the same answer, even when the paper turned repeated-image removal off.
    Calling this again is idempotent.
    """
    active = policy or scenario.cleaning or CleanPolicy()
    items: dict[str, Item] = {}
    removed: list[Removed] = (
        list(scenario.cleaning_audit.removed) if scenario.cleaning_audit else []
    )
    for item_id, item in scenario.items.items():
        cleaned, entries = clean_item(item, active)
        items[item_id] = cleaned
        removed.extend(entries)
    audit = CleanAudit(active, tuple(removed))
    return replace(scenario, items=items, cleaning=active, cleaning_audit=audit), audit
