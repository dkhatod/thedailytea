"""Frozen expectations for the #129 eligible universe and reader targets.

Expected data is derived upstream from captured intake, style assignment and owner rules,
never from the page selector, flow/more_entries or book findings. Private intake keys, item
titles and URLs stay out of the tracked artifact: identities and targets are joined by opaque
keyed digests, while public synthetic exemplars pin the mandatory destination exceptions.
"""

from __future__ import annotations

import copy
import gzip
import hashlib
import hmac
import json
from collections import defaultdict
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

FREEZE_PATH = Path(__file__).with_name("fixtures") / "curated_eligibility_freeze.json.gz"
SCHEMA = "curated-eligibility-freeze/1"
EXEMPLAR_SCHEMA = "curated-eligibility-exemplars/1"
DAYS = (
    "live-2026-11-16",
    "nopictures-2026-11-13",
    "watching-2026-11-15",
    "quiet-2026-11-10",
    "fullstory-2026-11-16",
    "heavy-2026-11-14",
)
FRAMES = ("a4", "phone")
BODY = "body"
MORE = "more"
BAND = "band"
PRIMARY_HOME_KINDS = (BODY, BAND, MORE)
DESTINATIONS = (BODY, MORE)
_OPAQUE_KEY = b"tdt:curated-eligibility-freeze:1"


def _opaque(kind: str, *parts: object) -> str:
    joined = "\x1f".join((kind, *(str(part) for part in parts)))
    return hmac.new(_OPAQUE_KEY, joined.encode(), hashlib.sha256).hexdigest()


def opaque_item_key(item_id: object, version_id: object) -> str:
    return _opaque("identity", item_id, version_id)


def opaque_version_key(version_id: object) -> str:
    return _opaque("version", version_id)


def opaque_url_key(url: object) -> str | None:
    if url is None:
        return None
    text = str(url).strip()
    return _opaque("url", text) if text else None


def destination_rule(
    *,
    eligible: bool = True,
    excluded: bool = False,
    muted: bool = False,
    hidden_winner: bool = False,
) -> tuple[str, ...]:
    if excluded or muted or not eligible:
        return ()
    if hidden_winner:
        return (MORE,)
    return (BODY, MORE)


def destination_kind(kind: object) -> str | None:
    text = str(kind)
    if text == BAND:
        return BODY
    return text if text in DESTINATIONS else None


def is_primary_home_kind(kind: object) -> bool:
    return str(kind) in PRIMARY_HOME_KINDS


def entry_allowed_destinations(entry: Mapping[str, Any]) -> frozenset[str]:
    forced = entry.get("forced_destinations")
    values = forced if forced is not None else entry.get("allowed_destinations", ())
    return frozenset(destination_kind(one) or "" for one in values) - {""}


def home_allowed(entry: Mapping[str, Any], kind: object) -> bool:
    destination = destination_kind(kind)
    return destination is not None and destination in entry_allowed_destinations(entry)


def load_freeze(path: Path | None = None) -> dict[str, Any]:
    target = path or FREEZE_PATH
    raw = target.read_bytes()
    text = gzip.decompress(raw).decode() if target.suffix == ".gz" else raw.decode()
    return json.loads(text)


def expected_day(day: str, *, path: Path | None = None) -> dict[str, Any]:
    freeze = load_freeze(path)
    return copy.deepcopy(freeze["days"][day])


def expected_identity(
    day: str,
    item_id: object,
    version_id: object,
    *,
    path: Path | None = None,
) -> dict[str, Any] | None:
    return expected_day(day, path=path)["identities"].get(opaque_item_key(item_id, version_id))


def _field(obj: object, name: str, default: Any = None) -> Any:
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _home_key(home: object) -> str | None:
    explicit = _field(home, "identity_key")
    if explicit:
        return str(explicit)
    item_id = _field(home, "item_id")
    version_id = _field(home, "version_id")
    if item_id is None or version_id is None:
        return None
    return opaque_item_key(item_id, version_id)


def placement_violations(
    expected_identities: Mapping[str, Mapping[str, Any]],
    homes: Iterable[object],
) -> list[str]:
    counts: dict[str, int] = defaultdict(int)
    violations: list[str] = []
    for home in homes:
        if _field(home, "primary", True) is False:
            continue
        kind = _field(home, "kind")
        if not is_primary_home_kind(kind):
            continue
        key = _home_key(home)
        if key is None:
            violations.append("unresolved_home_identity")
            continue
        counts[key] += 1
        entry = expected_identities.get(key)
        if entry is None:
            violations.append(f"foreign_home:{key[:12]}:{kind}")
        elif not home_allowed(entry, kind):
            violations.append(f"forbidden_destination:{key[:12]}:{kind}")
    for key, count in sorted(counts.items()):
        if count > 1:
            violations.append(f"duplicate_primary_home:{key[:12]}:{count}")
    for key, entry in sorted(expected_identities.items()):
        if key in counts:
            continue
        if entry.get("proved") and entry_allowed_destinations(entry):
            violations.append(f"missing_primary_home:{key[:12]}")
    return violations


def _target_key(target: object) -> str | None:
    explicit = _field(target, "identity_key")
    if explicit:
        return str(explicit)
    item_id = _field(target, "item_id")
    version_id = _field(target, "version_id")
    if item_id is None or version_id is None:
        return None
    return opaque_item_key(item_id, version_id)


def target_violations(
    expected_identities: Mapping[str, Mapping[str, Any]],
    targets: Iterable[object],
) -> list[str]:
    violations: list[str] = []
    for target in targets:
        key = _target_key(target)
        if key is None:
            violations.append("unresolved_target_identity")
            continue
        entry = expected_identities.get(key)
        if entry is None:
            violations.append(f"foreign_target:{key[:12]}")
            continue
        opening = _field(target, "opening_target_key")
        if opening != entry.get("opening_target_key"):
            violations.append(f"opening_target_mismatch:{key[:12]}")
        url_key = _field(target, "url_key")
        if url_key != entry.get("url_key"):
            violations.append(f"url_target_mismatch:{key[:12]}")
    return violations


def _identity_entry(
    item_id: object,
    version_id: object,
    url: object,
    *,
    desk: str,
    rule: str,
    rule_allowed: tuple[str, ...],
    forced: tuple[str, ...] | None,
    proved: bool,
    eligibility: str,
) -> dict[str, Any]:
    key = opaque_item_key(item_id, version_id)
    allowed = list(forced if forced is not None else rule_allowed)
    return {
        key: {
            "version_key": opaque_version_key(version_id),
            "url_key": opaque_url_key(url),
            "opening_target_key": key,
            "desk": desk,
            "desk_reason_code": "synthetic.control",
            "desk_reason_kind": "synthetic",
            "rule": rule,
            "rule_allowed": list(rule_allowed),
            "forced_destinations": None if forced is None else list(forced),
            "allowed_destinations": allowed,
            "eligibility": eligibility,
            "proved": proved,
        }
    }


def exemplars() -> dict[str, Any]:
    cases: list[dict[str, Any]] = []
    urls = {
        "ordinary": "https://example.test/story/ordinary-1",
        "hidden_winner": "https://example.test/story/hidden-winner-1",
        "hidden_assignment": "https://example.test/story/hidden-assignment-1",
        "hidden_loser": "https://example.test/story/hidden-loser-1",
        "open_assignment": "https://example.test/story/open-assignment-1",
        "excluded": "https://example.test/story/excluded-1",
        "muted": "https://example.test/story/muted-1",
        "opt_in": "https://example.test/story/opt-in-1",
        "shared": "https://example.test/story/shared-url",
        "band": "https://example.test/story/band-promoted-1",
        "continuation": "https://example.test/story/continuation-target-1",
    }

    def add(
        name: str,
        item_id: str,
        version_id: str,
        url: str,
        *,
        desk: str,
        rule: str,
        rule_allowed: tuple[str, ...],
        forced: tuple[str, ...] | None = None,
        proved: bool = True,
        eligibility: str = "proved_eligible",
        declarations: Mapping[str, Any] | None = None,
    ) -> None:
        cases.append(
            {
                "name": name,
                "public": True,
                "items": [{"item_id": item_id, "version_id": version_id, "url": url}],
                "declarations": dict(declarations or {}),
                "expected": _identity_entry(
                    item_id,
                    version_id,
                    url,
                    desk=desk,
                    rule=rule,
                    rule_allowed=rule_allowed,
                    forced=forced,
                    proved=proved,
                    eligibility=eligibility,
                ),
            }
        )

    add(
        "ordinary_open_winner",
        "pub-open-1",
        "v-open-1",
        urls["ordinary"],
        desk="news",
        rule="ordinary_open_winner",
        rule_allowed=destination_rule(),
        declarations={"source_desks": {}, "hidden_desks": [], "excluded": [], "muted_sources": []},
    )
    add(
        "hidden_winner_open_runner_up",
        "pub-hidden-winner-1",
        "v-hidden-winner-1",
        urls["hidden_winner"],
        desk="long_reads",
        rule="hidden_winner_open_runner_up",
        rule_allowed=destination_rule(hidden_winner=True),
        forced=destination_rule(hidden_winner=True),
        declarations={"hidden_desks": ["long_reads"], "runner_up": "news"},
    )
    add(
        "explicit_hidden_source_assignment",
        "pub-hidden-assignment-1",
        "v-hidden-assignment-1",
        urls["hidden_assignment"],
        desk="long_reads",
        rule="explicit_hidden_source_assignment",
        rule_allowed=destination_rule(hidden_winner=True),
        forced=destination_rule(hidden_winner=True),
        declarations={
            "source_desks": {"src-assigned": "long_reads"},
            "hidden_desks": ["long_reads"],
            "open_runner_up": "news",
        },
    )
    add(
        "hidden_loser_open_winner",
        "pub-hidden-loser-1",
        "v-hidden-loser-1",
        urls["hidden_loser"],
        desk="news",
        rule="hidden_loser_open_winner",
        rule_allowed=destination_rule(),
        declarations={"hidden_desks": ["long_reads"], "hidden_loser": "long_reads"},
    )
    add(
        "explicit_open_source_assignment_over_hidden_topic",
        "pub-open-assignment-1",
        "v-open-assignment-1",
        urls["open_assignment"],
        desk="news",
        rule="explicit_open_source_assignment_over_hidden_topic",
        rule_allowed=destination_rule(),
        declarations={
            "source_desks": {"src-open-assigned": "news"},
            "hidden_desks": ["long_reads"],
        },
    )
    add(
        "excluded_item",
        "pub-excluded-1",
        "v-excluded-1",
        urls["excluded"],
        desk="news",
        rule="excluded_item",
        rule_allowed=destination_rule(excluded=True),
        forced=destination_rule(excluded=True),
        declarations={"excluded": ["pub-excluded-1"]},
        eligibility="proved_excluded",
    )
    add(
        "muted_source_item",
        "pub-muted-1",
        "v-muted-1",
        urls["muted"],
        desk="news",
        rule="muted_source_item",
        rule_allowed=destination_rule(muted=True),
        forced=destination_rule(muted=True),
        declarations={"muted_sources": ["src-muted"]},
        eligibility="proved_muted",
    )
    add(
        "never_enabled_opt_in",
        "pub-opt-in-1",
        "v-opt-in-1",
        urls["opt_in"],
        desk="news",
        rule="never_enabled_opt_in",
        rule_allowed=destination_rule(),
        declarations={"hidden_desks": [], "opt_in_never_enabled": "long_reads"},
    )
    cases.append(
        {
            "name": "same_url_distinct_versions",
            "public": True,
            "items": [
                {"item_id": "pub-same-url-a", "version_id": "v-same-url-a", "url": urls["shared"]},
                {"item_id": "pub-same-url-b", "version_id": "v-same-url-b", "url": urls["shared"]},
            ],
            "declarations": {"same_url_distinct_versions": True},
            "expected": {
                **_identity_entry(
                    "pub-same-url-a",
                    "v-same-url-a",
                    urls["shared"],
                    desk="news",
                    rule="same_url_distinct_versions",
                    rule_allowed=destination_rule(),
                    forced=None,
                    proved=True,
                    eligibility="proved_eligible",
                ),
                **_identity_entry(
                    "pub-same-url-b",
                    "v-same-url-b",
                    urls["shared"],
                    desk="news",
                    rule="same_url_distinct_versions",
                    rule_allowed=destination_rule(),
                    forced=None,
                    proved=True,
                    eligibility="proved_eligible",
                ),
            },
        }
    )
    add(
        "band_promoted_transfer_control",
        "pub-band-1",
        "v-band-1",
        urls["band"],
        desk="news",
        rule="band_promoted_transfer_control",
        rule_allowed=destination_rule(),
        forced=(BODY,),
        declarations={"promoted_band_from_more": True},
    )
    add(
        "continuation_reference_not_home",
        "pub-continuation-target-1",
        "v-continuation-target-1",
        urls["continuation"],
        desk="news",
        rule="continuation_reference_not_home",
        rule_allowed=destination_rule(),
        declarations={"reference_to_target": "pub-continuation-target-1"},
    )
    return {"schema": EXEMPLAR_SCHEMA, "public": True, "cases": cases}


def _url_collisions(identities: Mapping[str, Mapping[str, Any]]) -> list[list[str]]:
    by_url: dict[str, list[str]] = defaultdict(list)
    for key, entry in identities.items():
        url_key = entry.get("url_key")
        if url_key:
            by_url[str(url_key)].append(key)
    groups = [sorted(keys) for keys in by_url.values() if len(keys) > 1]
    return sorted(groups, key=lambda group: (-len(group), group[0]))


def expected_identities_from_intake(
    document: Mapping[str, Any], *, style: Any = None
) -> dict[str, Any]:
    from app.curated.contracts.body_cut import HOUSE_RULE
    from app.curated.editor.desks import desk_for
    from app.curated.probes.review import _real_pool
    from app.curated.styles import load_style

    house = style if style is not None else load_style()
    items = list(document.get("items") or [])
    pool = _real_pool(items)
    if len(pool) != len(items):
        raise ValueError("intake facts did not account for every stored version")
    declared_desks = document.get("source_desks")
    source_desks_declared = isinstance(declared_desks, dict)
    source_desks = declared_desks if source_desks_declared else {}
    identities: dict[str, dict[str, Any]] = {}
    for item in pool:
        desk, reason = desk_for(item, source_desks, HOUSE_RULE, house)
        key = opaque_item_key(item.item_id, item.version_id)
        identities[key] = {
            "version_key": opaque_version_key(item.version_id),
            "url_key": opaque_url_key(item.url),
            "opening_target_key": key,
            "desk": desk,
            "desk_reason_code": reason.code,
            "desk_reason_kind": reason.kind,
            "rule": "ordinary_candidate",
            "rule_allowed": list(destination_rule()),
            "forced_destinations": None,
            "allowed_destinations": list(destination_rule()),
            "eligibility": "candidate_unproved",
            "proved": False,
        }
    declaration_status = {
        "source_desks": "declared" if source_desks_declared else "unavailable",
        "exclusions": "unavailable",
        "mutes": "unavailable",
        "desk_rooms": "unavailable",
        "desk_hidden": "unavailable",
        "desk_order": "unavailable",
    }
    return {
        "identities": identities,
        "count": len(identities),
        "url_collision_groups": _url_collisions(identities),
        "url_missing_count": sum(1 for entry in identities.values() if entry["url_key"] is None),
        "declaration_status": declaration_status,
        "declarations_in_capture": {
            "source_desks": source_desks_declared,
            "exclusions": False,
            "muted_sources": False,
            "desk_rooms": False,
            "desk_hidden": False,
            "desk_order": False,
        },
        "source_assignment_basis": (
            "derived from captured intake facts and style claims via editor.desks.desk_for; "
            "reader source_desks, desk rooms, hidden and order are not stated in the capture"
        ),
        "unproved_inputs": [
            "reader exclusions",
            "reader source mutes",
            "reader source_desks",
            "reader desk_rooms, desk_hidden and desk_order",
            "held-out reader profile state",
        ],
    }
