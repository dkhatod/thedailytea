"""Test-only adapter: join semantic observations to raw primitives and the frozen oracle."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from app.curated.contracts.page_plan import PagePlan, Primitive
from tests import curated_eligibility_oracle as oracle
from tests.curated_fixture import semantic

HEADING_ROLES = frozenset({"masthead", "title", "heading"})

HYPHEN_WRAP = re.compile(r"(?<=\S)[-\u2010\u2011\u2012\u2013\u2014\u2015]\s+(?=\S)")


@dataclass
class Report:
    violations: list[str] = field(default_factory=list)
    more_keys: set[str] = field(default_factory=set)
    body_keys: set[str] = field(default_factory=set)


def identity_index(item: Any) -> str:
    return oracle.opaque_item_key(item.item_id, item.version_id)


def expected_identities(
    facts: Mapping[str, Any],
    *,
    forced: Mapping[str, tuple[str, ...]] | None = None,
    opening: Mapping[str, str] | None = None,
    proved: bool = False,
    eligibility: str = "candidate_unproved",
) -> dict[str, dict[str, Any]]:
    forced_map = forced or {}
    opening_map = opening or {}
    out: dict[str, dict[str, Any]] = {}
    for item_id, item in facts.items():
        key = identity_index(item)
        forced_tuple = forced_map.get(item_id) if item_id in forced_map else None
        allowed = list(forced_tuple if forced_tuple is not None else ("body", "more"))
        opened = opening_map.get(item_id, item_id)
        opened_item = facts.get(opened, item)
        opening_key = oracle.opaque_item_key(opened_item.item_id, opened_item.version_id)
        out[key] = {
            "version_key": oracle.opaque_version_key(item.version_id),
            "url_key": oracle.opaque_url_key(item.url),
            "opening_target_key": opening_key,
            "desk": "",
            "desk_reason_code": "coverage.test",
            "desk_reason_kind": "synthetic",
            "rule": "coverage_test",
            "rule_allowed": allowed,
            "forced_destinations": None if forced_tuple is None else list(forced_tuple),
            "allowed_destinations": allowed,
            "eligibility": eligibility,
            "proved": proved,
        }
    return out


def _page_has_continuation(page: Any, item_id: str) -> bool:
    return any(
        reason.code == "article.cut" and reason.params.get("item") == item_id
        for reason in getattr(page, "reasons", ())
    )


def _more_anchor_count(page: Any, item_id: str) -> int:
    numbers = sum(
        1
        for part in page.primitives
        if part.item_id == item_id and (part.group_id or "").startswith("more:number:")
    )
    titles = sum(
        1
        for part in page.primitives
        if part.item_id == item_id
        and part.role == "title"
        and (part.group_id or "").startswith("more:desk")
    )
    return max(numbers, titles)


def _primary_homes(plan: PagePlan, observation: Any) -> list[Any]:
    pages = semantic.page_identities(plan)
    out = []
    for home in observation.homes:
        if not home.primary:
            continue
        page = pages.get(home.page)
        if (
            home.kind == "more"
            and page is not None
            and _page_has_continuation(page, home.item_id)
            and _more_anchor_count(page, home.item_id) <= 1
        ):
            continue
        out.append(home)
    return out


def _home_anchors(plan: PagePlan, homes: list[Any]) -> dict[str, set[tuple[str, int]]]:
    pages = semantic.page_identities(plan)
    anchors: dict[str, set[tuple[str, int]]] = defaultdict(set)
    for home in homes:
        if home.version_id is None:
            continue
        key = oracle.opaque_item_key(home.item_id, home.version_id)
        page = pages.get(home.page)
        if page is None:
            continue
        for index, part in enumerate(page.primitives):
            owner = part.item_id == home.item_id or (
                home.kind != "more"
                and part.open_item_id == home.item_id
                and part.role in HEADING_ROLES
            )
            if owner and _visible(part):
                anchors[key].add((home.page, index))
    return anchors


def _visible(part: Primitive) -> str:
    if part.lines:
        return " ".join(line.text for line in part.lines).strip()
    return (part.alt or "").strip()


def _unwrapped(text: str) -> str:
    return HYPHEN_WRAP.sub(lambda match: match.group(0)[0], " ".join(text.split()))


def _owns(part: Primitive, item_id: str) -> bool:
    if part.item_id == item_id:
        return part.type == "picture" or bool(_visible(part))
    return part.open_item_id == item_id and part.role == "title" and bool(_visible(part))


def _titles(part: Primitive, item_id: str) -> bool:
    return (
        part.role == "title"
        and bool(_visible(part))
        and item_id in (part.item_id, part.open_item_id)
    )


def _label_matches(label: str, title: str) -> bool:
    said = _unwrapped(label)
    wanted = _unwrapped(title)
    if not said or not wanted:
        return False
    lowered = said.lower().rstrip("… ").strip()
    if lowered and wanted.lower().startswith(lowered):
        return True
    return wanted.lower() in said.lower()


def coverage_report(
    plan: PagePlan,
    facts: Mapping[str, Any],
    expected: Mapping[str, Mapping[str, Any]],
    observation: Any | None = None,
) -> Report:
    observed = observation or semantic.observe(plan, facts)
    pages = semantic.page_identities(plan)
    homes = _primary_homes(plan, observed)
    records = []
    for home in homes:
        if home.version_id is None:
            records.append({"item_id": home.item_id, "kind": home.kind, "primary": True})
        else:
            records.append(
                {
                    "identity_key": oracle.opaque_item_key(home.item_id, home.version_id),
                    "kind": home.kind,
                    "primary": True,
                }
            )
    violations = list(oracle.placement_violations(expected, records))
    counts: Counter[str] = Counter()
    kinds: dict[str, set[str]] = defaultdict(set)
    for page in pages.values():
        continued = {
            str(reason.params.get("item"))
            for reason in getattr(page, "reasons", ())
            if reason.code == "article.cut"
        }
        for item_id in sorted(continued):
            if _more_anchor_count(page, item_id) > 1:
                item = facts.get(item_id)
                if item is not None:
                    key = oracle.opaque_item_key(item.item_id, item.version_id)
                    violations.append(
                        f"duplicate_primary_home:{key[:12]}:{page.n}:cut-continuation"
                    )
    for home in homes:
        key = (
            oracle.opaque_item_key(home.item_id, home.version_id)
            if home.version_id is not None
            else ""
        )
        if not key:
            if "unresolved_home_identity" not in violations:
                violations.append("unresolved_home_identity")
            continue
        counts[key] += 1
        kinds[key].add("body" if home.kind == "band" else home.kind)
        page = pages.get(home.page)
        if page is None:
            violations.append(f"phantom_home:{key[:12]}:{home.page}")
            continue
        owned = [part for part in page.primitives if _owns(part, home.item_id)]
        if not owned:
            violations.append(f"phantom_home:{key[:12]}:{home.page}")
        title_parts = [part for part in page.primitives if _titles(part, home.item_id)]
        title = getattr(facts.get(home.item_id), "title", "")
        if (
            title_parts
            and title
            and not any(_label_matches(_visible(part), title) for part in title_parts)
        ):
            violations.append(f"label_mismatch:{key[:12]}:{home.page}")
        numbers = [
            part
            for part in page.primitives
            if part.item_id == home.item_id and (part.group_id or "").startswith("more:number:")
        ]
        if len(title_parts) > 1:
            violations.append(f"duplicate_anchor:{key[:12]}:{home.page}:title")
        if len(numbers) > 1:
            violations.append(f"duplicate_anchor:{key[:12]}:{home.page}:number")
    for key, entry in sorted(expected.items()):
        allowed = oracle.entry_allowed_destinations(entry)
        if not allowed:
            if counts.get(key):
                violations.append(f"forbidden_destination:{key[:12]}:zero_allowed")
            continue
        if key not in counts:
            marker = f"missing_primary_home:{key[:12]}"
            if marker not in violations:
                violations.append(marker)
            continue
        if counts[key] > 1:
            marker = f"duplicate_primary_home:{key[:12]}:{counts[key]}"
            if marker not in violations:
                violations.append(marker)
        for kind in sorted(kinds[key]):
            if not oracle.home_allowed(entry, kind):
                marker = f"forbidden_destination:{key[:12]}:{kind}"
                if marker not in violations:
                    violations.append(marker)
    more_keys = {key for key, found in kinds.items() if found == {"more"}}
    body_keys = {key for key, found in kinds.items() if "body" in found}
    if more_keys & body_keys:
        violations.append("body_more_overlap")
    required = {key for key, entry in expected.items() if oracle.entry_allowed_destinations(entry)}
    if required and (more_keys | body_keys) != required:
        violations.append("primary_home_partition_mismatch")
    violations.extend(target_report(plan, facts, expected, observed).violations)
    return Report(sorted(dict.fromkeys(violations)), more_keys, body_keys)


@dataclass(frozen=True)
class _Bound:
    target: Any
    identity: str
    primitive: Primitive
    index: int


def _opens(part: Primitive) -> str | None:
    if part.type != "text":
        return None
    if part.open_item_id is not None:
        return part.open_item_id
    if part.role in HEADING_ROLES:
        return part.item_id
    return None


def _bind_targets(plan: PagePlan, observation: Any) -> list[_Bound]:
    pages = semantic.page_identities(plan)
    candidates: dict[str, list[tuple[int, Primitive]]] = {}
    for identity, page in pages.items():
        candidates[identity] = [
            (index, part)
            for index, part in enumerate(page.primitives)
            if part.type == "text" and (_opens(part) is not None or part.page_ref is not None)
        ]
    found: list[_Bound] = []
    used: set[tuple[str, int]] = set()
    for target in observation.targets:
        pool = candidates.get(target.source_page, [])
        pick = None
        for index, part in pool:
            if (target.source_page, index) in used:
                continue
            if target.opening_kind == "page":
                if part.page_ref != target.page_ref:
                    continue
            else:
                if _opens(part) != (target.item_id or target.opening_target):
                    continue
            if _visible(part) != target.label:
                continue
            pick = (index, part)
            break
        if pick is None:
            for index, part in pool:
                if (target.source_page, index) not in used:
                    pick = (index, part)
                    break
        if pick is None:
            continue
        used.add((target.source_page, pick[0]))
        found.append(_Bound(target, target.source_page, pick[1], pick[0]))
    return found


def target_report(
    plan: PagePlan,
    facts: Mapping[str, Any],
    expected: Mapping[str, Mapping[str, Any]],
    observation: Any | None = None,
) -> Report:
    observed = observation or semantic.observe(plan, facts)
    pages = semantic.page_identities(plan)
    violations: list[str] = []
    records: list[dict[str, Any]] = []
    controls: dict[str, set[str]] = defaultdict(set)
    home_pages: dict[str, set[str]] = defaultdict(set)
    homes = _primary_homes(plan, observed)
    anchors = _home_anchors(plan, homes)
    for home in homes:
        if home.version_id is None:
            continue
        key = oracle.opaque_item_key(home.item_id, home.version_id)
        home_pages[key].add(home.page)
    for bound in _bind_targets(plan, observed):
        target = bound.target
        part = bound.primitive
        if target.page_ref is not None and target.page_ref not in {
            page.n for page in pages.values()
        }:
            violations.append(f"page_ref_missing:{target.source_page}:{target.page_ref}")
        if target.opening_kind == "page":
            continue
        if target.opening_kind != "item":
            continue
        opened = target.item_id or target.opening_target
        if opened is None:
            violations.append("unresolved_target_identity")
            continue
        source_id = part.item_id or target.source_item_id
        source_version = target.source_version_id
        if part.item_id is not None and target.source_item_id not in (None, part.item_id):
            violations.append(f"source_conflict:{target.source_page}")
        if opened not in facts:
            violations.append(f"foreign_target:{opened}")
            continue
        page = pages.get(target.source_page)
        if source_id is None and page is not None:
            label = _visible(part)
            matches = [
                home
                for home in _primary_homes(plan, observed)
                if home.page == target.source_page
                and _label_matches(label, getattr(facts.get(home.item_id), "title", ""))
            ]
            if len(matches) == 1:
                source_id = matches[0].item_id
                source_version = matches[0].version_id
        if source_id is None:
            title = getattr(facts.get(opened), "title", "")
            if part.role == "title" and not _label_matches(_visible(part), title):
                violations.append(f"label_mismatch:{target.source_page}:{opened}")
            opened_key = oracle.opaque_item_key(opened, target.version_id)
            records.append(
                {
                    "identity_key": opened_key,
                    "opening_target_key": opened_key,
                    "url_key": oracle.opaque_url_key(target.url),
                }
            )
            continue
        if source_id not in facts:
            violations.append(f"foreign_source:{source_id}")
            continue
        continuation = bool(
            page is not None
            and page.section == "more"
            and _page_has_continuation(page, opened)
            and source_id == opened
        )
        page_is_more_row = (part.group_id or "").startswith("more:")
        home_control = not continuation and (
            source_id == opened
            or part.role in HEADING_ROLES
            or (page_is_more_row and part.role == "title")
        )
        if home_control:
            if source_version is None:
                violations.append("unresolved_source_identity")
                continue
            key = oracle.opaque_item_key(source_id, source_version)
            record = {
                "identity_key": key,
                "opening_target_key": oracle.opaque_item_key(opened, target.version_id),
                "url_key": oracle.opaque_url_key(target.url),
            }
            title = getattr(facts.get(source_id), "title", "")
            label = _visible(part)
            if part.role == "title" and label and title and not _label_matches(label, title):
                violations.append(f"label_mismatch:{key[:12]}:{target.source_page}")
            if (
                source_id == opened
                and target.source_page in home_pages.get(key, set())
                and (target.source_page, bound.index) in anchors.get(key, set())
            ):
                controls[key].add(target.source_page)
        else:
            opened_key = oracle.opaque_item_key(opened, target.version_id)
            record = {
                "identity_key": opened_key,
                "opening_target_key": opened_key,
                "url_key": oracle.opaque_url_key(target.url),
            }
        records.append(record)
    violations.extend(oracle.target_violations(expected, records))
    for key, expected_entry in sorted(expected.items()):
        if not oracle.entry_allowed_destinations(expected_entry):
            continue
        if not controls.get(key):
            violations.append(f"missing_target:{key[:12]}")
    return Report(sorted(dict.fromkeys(violations)))
