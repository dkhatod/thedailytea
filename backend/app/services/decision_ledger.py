"""The read-only decision ledger: stored reasons and frozen metadata in the paper's words.

The ledger is a pure projection: it reads stored `{kind, code, params}` reasons, the
edition's frozen style and source snapshots, and the style-owned reason words. It writes
nothing, calls no model and composes nothing. Anything the stored record cannot prove is a
typed gap rather than a sentence.
"""

from __future__ import annotations

import re
import uuid
from collections.abc import Mapping, Sequence
from datetime import date, datetime
from typing import Literal, cast

from app.curated.contracts.editorial import Preset
from app.curated.contracts.style import Style
from app.curated.styles import load_style
from app.schemas.edition_why import (
    EditionWhyResponse,
    WhyControl,
    WhyFact,
    WhyGap,
    WhyItem,
    WhyLedger,
    WhyOption,
    WhyReason,
    WhyRules,
    WhySource,
    WhyStyle,
)
from app.services.edition_source_facts import matched_alias

READER_CONTROLS = frozenset({name.capitalize() for name in Preset.model_fields} | {"Favourites"})
PLACEHOLDER = re.compile(r"\{([A-Za-z_][A-Za-z0-9_.]*)\}")
TEA_FIELDS = ("state", "reason", "fresh", "pending", "owed_pictures", "paywall", "next_check_at")


def _mapping(value: object) -> Mapping[str, object] | None:
    return value if isinstance(value, Mapping) else None


def _text(value: object) -> str | None:
    return value if isinstance(value, str) and value.strip() != "" else None


def _id_text(value: object) -> str | None:
    if isinstance(value, uuid.UUID):
        return str(value)
    return _text(value)


def _jsonable(value: object) -> object:
    if isinstance(value, Mapping):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    return value


def _frozen_identity(
    frozen_layout: Mapping[str, object] | None,
) -> tuple[str | None, str | None, str | None, Mapping[str, object] | None]:
    layout = frozen_layout or {}
    engine = _text(layout.get("engine"))
    raw = _mapping(layout.get("style"))
    if raw is None:
        return engine, None, None, None
    return engine, _text(raw.get("name")), _text(raw.get("version")), _mapping(raw.get("pack"))


def _pack_key(pack: object) -> tuple[str | None, str | None, str | None, str | None] | None:
    if pack is None:
        return None
    raw = _mapping(pack)
    if raw is not None:
        return (
            _text(raw.get("id")),
            _text(raw.get("version")),
            _text(raw.get("schema_version")),
            _text(raw.get("digest")),
        )
    return (
        _text(getattr(pack, "id", None)),
        _text(getattr(pack, "version", None)),
        _text(getattr(pack, "schema_version", None)),
        _text(getattr(pack, "digest", None)),
    )


def style_for_frozen(frozen_layout: Mapping[str, object] | None) -> Style | None:
    """The installed style whose words and options a frozen layout names, when it loads."""
    _, name, _, pack = _frozen_identity(frozen_layout)
    pack_id = _text(pack.get("id")) if pack is not None else None
    key = pack_id or name
    if key is None:
        return None
    try:
        return load_style(key)
    except (FileNotFoundError, ValueError):
        return None


def _style_projection(
    style: Style | None,
    engine: str | None,
    name: str | None,
    version: str | None,
    pack: Mapping[str, object] | None,
) -> tuple[WhyStyle, list[WhyGap]]:
    frozen_pack = _pack_key(pack)
    current_pack = _pack_key(style.pack) if style is not None else None
    gaps: list[WhyGap] = []
    if name is None or version is None:
        basis: Literal["frozen_style", "other_style_words", "unstated"] = "unstated"
        gaps.append(WhyGap(scope="style", code="style_unstated", params={}))
    elif style is None:
        basis = "unstated"
        gaps.append(
            WhyGap(
                scope="style",
                code="style_words_unavailable",
                params={"name": name, "version": version},
            )
        )
    elif name != style.name or version != style.version:
        basis = "other_style_words"
        gaps.append(
            WhyGap(
                scope="style",
                code="style_words_other",
                params={
                    "frozen_name": name,
                    "frozen_version": version,
                    "current_name": style.name,
                    "current_version": style.version,
                },
            )
        )
        if frozen_pack != current_pack:
            gaps.append(_pack_mismatch(frozen_pack, current_pack))
    elif frozen_pack != current_pack:
        basis = "other_style_words"
        gaps.append(_pack_mismatch(frozen_pack, current_pack))
    else:
        basis = "frozen_style"
    projected = WhyStyle(
        engine=engine,
        name=name,
        version=version,
        pack=dict(pack) if pack is not None else None,
        words_basis=basis,
    )
    return projected, gaps


def _pack_mismatch(
    frozen: tuple[str | None, str | None, str | None, str | None] | None,
    current: tuple[str | None, str | None, str | None, str | None] | None,
) -> WhyGap:
    return WhyGap(
        scope="style",
        code="style_pack_mismatch",
        params={
            "frozen_pack": frozen[0] if frozen is not None else None,
            "current_pack": current[0] if current is not None else None,
        },
    )


def _resolve_reason(raw: object, *, style: Style | None) -> WhyReason:
    if not isinstance(raw, Mapping):
        return WhyReason(
            gaps=[WhyGap(scope="reason", code="malformed_reason", params={"field": "not_object"})]
        )
    gaps: list[WhyGap] = []
    kind = _text(raw.get("kind"))
    if kind is None:
        gaps.append(WhyGap(scope="reason", code="malformed_reason", params={"field": "kind"}))
    code = _text(raw.get("code"))
    if code is None:
        gaps.append(WhyGap(scope="reason", code="malformed_reason", params={"field": "code"}))
    raw_params = raw.get("params")
    if isinstance(raw_params, Mapping):
        params = {str(key): _jsonable(value) for key, value in raw_params.items()}
    else:
        params = {}
        gaps.append(WhyGap(scope="reason", code="malformed_reason", params={"field": "params"}))
    sentence: str | None = None
    control: str | None = None
    owner: Literal["reader", "author", "unstated"] = "unstated"
    if code is not None:
        words = style.reason_text.get(code) if style is not None else None
        if words is None:
            gaps.append(WhyGap(scope="reason", code="no_style_words", params={"code": code}))
        else:
            control = words.control
            owner = "reader" if control in READER_CONTROLS else "author"
            missing = sorted(
                {name for name in PLACEHOLDER.findall(words.says) if name not in params}
            )
            if missing:
                gaps.append(
                    WhyGap(
                        scope="reason",
                        code="missing_params",
                        params={"code": code, "missing": missing},
                    )
                )
            else:
                sentence = PLACEHOLDER.sub(lambda match: str(params[match.group(1)]), words.says)
    return WhyReason(
        kind=kind,
        code=code,
        params=params,
        sentence=sentence,
        control=control,
        control_owner=owner,
        gaps=gaps,
    )


def _alias_for_item(
    reasons: Sequence[object],
    frozen_sources: Mapping[str, object],
    item_source_id: str | None,
) -> tuple[str | None, list[WhyGap]]:
    alias = matched_alias(reasons)
    if alias is not None:
        return alias, []
    has_feed = any(
        isinstance(reason, Mapping) and reason.get("code") == "matched_feed" for reason in reasons
    )
    if has_feed:
        return None, [WhyGap(scope="source", code="source_alias_unstated", params={})]
    if item_source_id is not None:
        matches = [
            key
            for key, row in frozen_sources.items()
            if isinstance(row, Mapping) and _text(row.get("source_id")) == item_source_id
        ]
        if len(matches) == 1:
            return matches[0], []
        if len(matches) > 1:
            return None, [
                WhyGap(
                    scope="source",
                    code="source_alias_ambiguous",
                    params={"source_id": item_source_id},
                )
            ]
        return None, [
            WhyGap(
                scope="source",
                code="source_not_in_snapshot",
                params={"source_id": item_source_id},
            )
        ]
    return None, [WhyGap(scope="source", code="source_unstated", params={})]


def _resolve_source(
    reasons: Sequence[object],
    frozen_sources: Mapping[str, object],
    item_source_id: str | None,
) -> tuple[WhySource | None, list[WhyGap]]:
    alias, alias_gaps = _alias_for_item(reasons, frozen_sources, item_source_id)
    if alias is None:
        return None, alias_gaps
    snapshot = _mapping(frozen_sources.get(alias))
    if snapshot is None:
        return None, [
            WhyGap(scope="source", code="source_not_in_snapshot", params={"alias": alias})
        ]
    gaps: list[WhyGap] = []
    label = _text(snapshot.get("name")) or alias
    source_id = _text(snapshot.get("source_id"))
    facts = [WhyFact(owner="reader", field="label", value=label, verified=False)]
    stated = _text(snapshot.get("stated_name"))
    if stated is None:
        gaps.append(WhyGap(scope="source", code="publisher_label_unrecorded", params={}))
    else:
        facts.append(WhyFact(owner="publisher", field="stated_name", value=stated, verified=False))
    for field in TEA_FIELDS:
        if field in snapshot and snapshot[field] is not None:
            facts.append(
                WhyFact(owner="tea", field=field, value=_jsonable(snapshot[field]), verified=True)
            )
    state = _text(snapshot.get("state"))
    if state is None:
        gaps.append(WhyGap(scope="source", code="source_state_unstated", params={}))
    elif state == "failed":
        reason = _mapping(snapshot.get("reason"))
        kind = _text(reason.get("kind")) if reason is not None else None
        code = _text(reason.get("code")) if reason is not None else None
        gaps.append(
            WhyGap(
                scope="source",
                code="source_check_failed",
                params={"kind": kind, "code": code},
            )
        )
    elif state != "ok":
        gaps.append(WhyGap(scope="source", code="source_state", params={"state": state}))
    fresh = snapshot.get("fresh")
    if fresh is False:
        gaps.append(WhyGap(scope="source", code="source_not_fresh", params={}))
    elif not isinstance(fresh, bool):
        gaps.append(WhyGap(scope="source", code="source_freshness_unstated", params={}))
    return WhySource(alias=alias, label=label, source_id=source_id, facts=facts), gaps


def _item(
    row: Mapping[str, object], frozen_sources: Mapping[str, object], style: Style | None
) -> WhyItem:
    raw = row.get("reasons")
    item_gaps: list[WhyGap] = []
    if isinstance(raw, list):
        raw_reasons = raw
    else:
        raw_reasons = []
        if raw is not None:
            item_gaps.append(WhyGap(scope="item", code="malformed_reasons", params={}))
    resolved = [_resolve_reason(one, style=style) for one in raw_reasons]
    if not raw_reasons:
        item_gaps.append(WhyGap(scope="item", code="no_reasons", params={}))
    source: WhySource | None = None
    if raw_reasons:
        item_source_id = _id_text(row.get("item_source_id"))
        source, source_gaps = _resolve_source(raw_reasons, frozen_sources, item_source_id)
        item_gaps.extend(source_gaps)
    position = row.get("position")
    return WhyItem(
        item_id=_id_text(row.get("item_id")),
        item_version_id=_id_text(row.get("item_version_id")),
        section_key=_text(row.get("section_key")) or "",
        position=position if isinstance(position, int) else 0,
        title=_text(row.get("title")),
        url=_text(row.get("url")),
        source=source,
        reasons=resolved,
        gaps=item_gaps,
    )


def _rules(style: Style | None, items: Sequence[WhyItem]) -> WhyRules:
    grouped: dict[tuple[Literal["reader", "author"], str], set[str]] = {}
    for entry in items:
        for reason in entry.reasons:
            if reason.control is None or reason.code is None or reason.control_owner == "unstated":
                continue
            owner = cast("Literal['reader', 'author']", reason.control_owner)
            grouped.setdefault((owner, reason.control), set()).add(reason.code)
    controls = [
        WhyControl(control=control, owner=owner, codes=sorted(codes))
        for (owner, control), codes in sorted(grouped.items())
    ]
    options: list[WhyOption] = []
    if style is not None:
        options = [
            WhyOption(
                option_id=option.option_id,
                default=_jsonable(option.default),
                values=[_jsonable(value) for value in option.values],
                sentence=option.sentence,
            )
            for option in style.options
        ]
    return WhyRules(controls=controls, options=options)


def build_ledger(
    items: Sequence[Mapping[str, object]],
    *,
    frozen_layout: Mapping[str, object] | None = None,
    frozen_sources: Mapping[str, object] | None = None,
    style: Style | None = None,
) -> WhyLedger:
    """Project stored reasons and frozen metadata into the read-only ledger."""
    engine, name, version, pack = _frozen_identity(frozen_layout)
    projected_style, style_gaps = _style_projection(style, engine, name, version, pack)
    snapshot = frozen_sources or {}
    built = [_item(row, snapshot, style) for row in items]
    gaps = [*style_gaps]
    if not built:
        gaps.append(WhyGap(scope="edition", code="no_items", params={}))
    return WhyLedger(
        style=projected_style,
        rules=_rules(style, built),
        items=built,
        gaps=gaps,
    )


def build_edition_why(
    edition: Mapping[str, object],
    items: Sequence[Mapping[str, object]],
    *,
    style: Style | None,
) -> EditionWhyResponse:
    """One stored edition's ledger with its frozen identity fields."""
    ledger = build_ledger(
        items,
        frozen_layout=_mapping(edition.get("frozen_layout")),
        frozen_sources=_mapping(edition.get("frozen_sources")),
        style=style,
    )
    return EditionWhyResponse(
        edition_id=str(edition["id"]),
        profile_id=str(edition["profile_id"]),
        number=int(cast("int", edition["number"])),
        local_date=cast("date", edition["local_date"]),
        composed_at=cast("datetime", edition["composed_at"]),
        status=str(edition["status"]),
        style=ledger.style,
        rules=ledger.rules,
        items=ledger.items,
        gaps=ledger.gaps,
    )
