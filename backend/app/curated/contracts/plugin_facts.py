"""The one canonical owner of plugin payload facts (facts@1).

A source plugin whose manifest declares [facts] emits closed typed blocks under
payload.facts. This module validates them into DeclaredFacts and names every
refusal with a scalar reason; the generated SDK projection and the generic
offer builder read the same field names from here.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import TypeIs, get_args
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .blocks import CreditLabel, PictureKind
from .common import CuratedModel, Reason
from .form import Form
from .ordered_rows import OrderedRow
from .procedural_section import SectionEvent
from .shapes import MAX_DURATION_S, SHAPE_NAMES, Makes, Metric, Score, Shape

FACTS_CONTRACT_VERSION = "facts@1"
FACT_CAPABILITIES = (
    "ordered_rows",
    "start_times",
    "picture",
    "prose",
    "form",
    "shape",
    "procedure",
)
FACT_CAPABILITY_ORDER = (
    "ordered_rows",
    "start_times",
    "prose",
    "picture",
    "form",
    "shape",
    "procedure",
)
BEHAVIOURS = ("own_channel", "group_rows")
FORM_VALUES = frozenset(get_args(Form))
SHAPE_VALUES = frozenset(SHAPE_NAMES)

_FIELD_RE = re.compile(r"^[a-z_][a-z0-9_]*$")
_FACT_KEYS = frozenset(
    {
        "zone",
        "prose",
        "ordered_rows",
        "start_times",
        "picture",
        "form",
        "shape",
        "procedure",
        "ordinal",
        "of",
        "score",
        "metrics",
    }
)
_SHAPE_KEYS = frozenset({"ordinal", "of", "score", "metrics"})
_PROCEDURE_KEYS = ("steps", "ingredients", "tools", "makes", "duration_s")
_START_KEYS = frozenset(SectionEvent.model_fields)
_PROSE_KEYS = ("title", "meta", "deck", "byline", "reading_minutes", "body", "credits")
_PICTURE_KEYS = ("url", "kind", "label", "credit", "caption", "alt", "credit_label")
_PICTURE_KINDS = frozenset(get_args(PictureKind))
_CREDIT_LABELS = frozenset(get_args(CreditLabel))


class DeclaredFactsError(ValueError):
    """A payload.facts refusal with a closed code, block and field; never item content."""

    def __init__(self, code: str, *, block: str = "facts", field: str = "") -> None:
        self.code = code
        self.block = block
        self.field = field
        where = f"{block}.{field}" if field else block
        super().__init__(f"{code}: {where}")

    @property
    def params(self) -> dict[str, str]:
        values = {"block": self.block}
        if self.field:
            values["field"] = self.field
        return values

    def reason(self) -> Reason:
        return Reason(kind="facts", code=self.code, params=self.params)


class ProseBlock(CuratedModel):
    """The stated prose fields one item offers; no layout or rows."""

    title: str | None = None
    meta: tuple[str, ...] = ()
    deck: str | None = None
    byline: str | None = None
    reading_minutes: int | None = None
    body: tuple[str, ...] = ()
    credits: tuple[str, ...] = ()


class PictureBlock(CuratedModel):
    """A picture material reference plus its stated words, never measurements."""

    url: str
    kind: PictureKind | None = None
    label: str | None = None
    credit: str | None = None
    caption: str | None = None
    alt: str | None = None
    credit_label: CreditLabel | None = None


class ProcedureBlock(CuratedModel):
    """A source-declared method: ordered steps plus its optional panel and total time."""

    steps: tuple[str, ...]
    ingredients: tuple[str, ...] = ()
    tools: tuple[str, ...] = ()
    makes: Makes | None = None
    duration_s: int | None = None


class DeclaredFacts(CuratedModel):
    """The closed blocks one declared item states; omitted blocks are None."""

    zone: str | None = None
    prose: ProseBlock | None = None
    ordered_rows: tuple[OrderedRow, ...] | None = None
    start_times: tuple[SectionEvent, ...] | None = None
    picture: PictureBlock | None = None
    form: Form | None = None
    shape: Shape | None = None
    procedure: ProcedureBlock | None = None
    ordinal: int | None = None
    of: int | None = None
    score: Score | None = None
    metrics: tuple[Metric, ...] | None = None

    def capabilities(self) -> tuple[str, ...]:
        return tuple(
            capability
            for capability in FACT_CAPABILITY_ORDER
            if getattr(self, capability) is not None
        )


def _field(value: object) -> str:
    return value if isinstance(value, str) and _FIELD_RE.fullmatch(value) else "unknown"


def _refuse(code: str, block: str, field: str = "") -> DeclaredFactsError:
    return DeclaredFactsError(code, block=block, field=field)


def _aware(raw: object) -> datetime | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None and parsed.utcoffset() is not None else None


def _check_zone(raw: object) -> str:
    if not isinstance(raw, str) or not raw.strip():
        raise _refuse("facts_invalid", "zone", "zone")
    try:
        ZoneInfo(raw)
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise _refuse("facts_invalid", "zone", "zone") from error
    return raw


def _rows(raw: object) -> tuple[OrderedRow, ...]:
    if not isinstance(raw, (list, tuple)) or not raw:
        raise _refuse("facts_invalid", "ordered_rows", "rows")
    rows: list[OrderedRow] = []
    for entry in raw:
        if not isinstance(entry, Mapping):
            raise _refuse("facts_invalid", "ordered_rows", "row")
        extra = sorted(set(entry) - {"title", "duration_s"})
        if extra:
            raise _refuse("facts_invalid", "ordered_rows", _field(extra[0]))
        title = entry.get("title")
        if not isinstance(title, str) or not title.strip():
            raise _refuse("facts_invalid", "ordered_rows", "title")
        duration = entry.get("duration_s")
        if duration is not None and (
            not isinstance(duration, int) or isinstance(duration, bool) or duration <= 0
        ):
            raise _refuse("facts_invalid", "ordered_rows", "duration_s")
        rows.append(OrderedRow(title=title, duration_s=duration))
    return tuple(rows)


def _start_times(raw: object) -> tuple[SectionEvent, ...]:
    if not isinstance(raw, (list, tuple)) or not raw:
        raise _refuse("facts_invalid", "start_times", "events")
    events: list[SectionEvent] = []
    seen: set[str] = set()
    for entry in raw:
        if not isinstance(entry, Mapping):
            raise _refuse("facts_invalid", "start_times", "event")
        extra = sorted(set(entry) - _START_KEYS)
        if extra:
            raise _refuse("facts_invalid", "start_times", _field(extra[0]))
        event_id = entry.get("id")
        label = entry.get("label")
        if not isinstance(event_id, str) or not event_id.strip():
            raise _refuse("facts_invalid", "start_times", "id")
        if event_id in seen:
            raise _refuse("facts_invalid", "start_times", "id")
        seen.add(event_id)
        if not isinstance(label, str) or not label.strip():
            raise _refuse("facts_invalid", "start_times", "label")
        at = entry.get("at")
        start = _aware(at)
        if start is None:
            raise _refuse("facts_invalid", "start_times", "at")
        end = entry.get("end", "")
        if not isinstance(end, str):
            raise _refuse("facts_invalid", "start_times", "end")
        if end.strip():
            finish = _aware(end)
            if finish is None or finish <= start:
                raise _refuse("facts_invalid", "start_times", "end")
        venue = entry.get("venue", "")
        body = entry.get("body", "")
        if not isinstance(venue, str):
            raise _refuse("facts_invalid", "start_times", "venue")
        if not isinstance(body, str):
            raise _refuse("facts_invalid", "start_times", "body")
        credits_raw = entry.get("credits", ())
        if not isinstance(credits_raw, (list, tuple)) or any(
            not isinstance(one, str) for one in credits_raw
        ):
            raise _refuse("facts_invalid", "start_times", "credits")
        events.append(
            SectionEvent(
                id=event_id,
                label=label,
                at=at if isinstance(at, str) else "",
                end=end,
                venue=venue,
                body=body,
                credits=tuple(credits_raw),
            )
        )
    return tuple(events)


def _prose(raw: object) -> ProseBlock:
    if not isinstance(raw, Mapping):
        raise _refuse("facts_invalid", "prose", "object")
    extra = sorted(set(raw) - set(_PROSE_KEYS))
    if extra:
        raise _refuse("facts_invalid", "prose", _field(extra[0]))
    title = raw.get("title")
    deck = raw.get("deck")
    byline = raw.get("byline")
    reading = raw.get("reading_minutes")
    body = raw.get("body", ())
    meta = raw.get("meta", ())
    credits = raw.get("credits", ())
    for name, value in (("title", title), ("deck", deck), ("byline", byline)):
        if value is not None and not isinstance(value, str):
            raise _refuse("facts_invalid", "prose", name)
    if reading is not None and (
        not isinstance(reading, int) or isinstance(reading, bool) or reading < 1
    ):
        raise _refuse("facts_invalid", "prose", "reading_minutes")
    for name, values in (("body", body), ("meta", meta), ("credits", credits)):
        if not isinstance(values, (list, tuple)) or any(not isinstance(one, str) for one in values):
            raise _refuse("facts_invalid", "prose", name)
    has_fact = (
        reading is not None
        or any(isinstance(one, str) and one.strip() for one in (title, deck, byline))
        or any(one.strip() for one in body)
    )
    if not has_fact:
        raise _refuse("facts_invalid", "prose", "empty")
    return ProseBlock(
        title=title,
        meta=tuple(meta),
        deck=deck,
        byline=byline,
        reading_minutes=reading,
        body=tuple(body),
        credits=tuple(credits),
    )


def _picture(raw: object) -> PictureBlock:
    if not isinstance(raw, Mapping):
        raise _refuse("facts_invalid", "picture", "object")
    extra = sorted(set(raw) - set(_PICTURE_KEYS))
    if extra:
        raise _refuse("facts_invalid", "picture", _field(extra[0]))
    url = raw.get("url")
    if not isinstance(url, str) or not url.strip():
        raise _refuse("facts_invalid", "picture", "url")
    parsed = urlsplit(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise _refuse("facts_invalid", "picture", "url")
    kind = raw.get("kind")
    if kind is not None and kind not in _PICTURE_KINDS:
        raise _refuse("facts_invalid", "picture", "kind")
    credit_label = raw.get("credit_label")
    if credit_label is not None and credit_label not in _CREDIT_LABELS:
        raise _refuse("facts_invalid", "picture", "credit_label")
    words: dict[str, str | None] = {}
    for name in ("label", "credit", "caption", "alt"):
        value = raw.get(name)
        if value is not None and not isinstance(value, str):
            raise _refuse("facts_invalid", "picture", name)
        words[name] = value
    return PictureBlock(
        url=url,
        kind=kind,
        label=words["label"],
        credit=words["credit"],
        caption=words["caption"],
        alt=words["alt"],
        credit_label=credit_label,
    )


def _is_form(raw: object) -> TypeIs[Form]:
    return isinstance(raw, str) and raw in FORM_VALUES


def _form(raw: object) -> Form:
    if not _is_form(raw):
        raise _refuse("facts_invalid", "form", "value")
    return raw


def _is_shape(raw: object) -> TypeIs[Shape]:
    return isinstance(raw, str) and raw in SHAPE_VALUES


def _shape(raw: object) -> Shape:
    if not _is_shape(raw):
        raise _refuse("facts_invalid", "shape", "value")
    return raw


def _text_list(raw: object, block: str, field: str) -> tuple[str, ...]:
    if not isinstance(raw, (list, tuple)) or any(
        not isinstance(one, str) or not one.strip() for one in raw
    ):
        raise _refuse("facts_invalid", block, field)
    return tuple(raw)


def _makes(raw: object) -> Makes:
    if not isinstance(raw, Mapping):
        raise _refuse("facts_invalid", "procedure", "makes")
    extra = sorted(set(raw) - {"value", "unit"})
    if extra:
        raise _refuse("facts_invalid", "procedure", _field(extra[0]))
    value = raw.get("value")
    unit = raw.get("unit")
    if (
        not isinstance(value, int)
        or isinstance(value, bool)
        or value <= 0
        or not isinstance(unit, str)
        or not unit.strip()
    ):
        raise _refuse("facts_invalid", "procedure", "makes")
    return Makes(value=value, unit=unit)


def _procedure(raw: object) -> ProcedureBlock:
    if not isinstance(raw, Mapping):
        raise _refuse("facts_invalid", "procedure", "object")
    extra = sorted(set(raw) - set(_PROCEDURE_KEYS))
    if extra:
        raise _refuse("facts_invalid", "procedure", _field(extra[0]))
    steps = _text_list(raw.get("steps"), "procedure", "steps")
    if len(steps) < 2:
        raise _refuse("facts_invalid", "procedure", "steps")
    ingredients = (
        _text_list(raw["ingredients"], "procedure", "ingredients") if "ingredients" in raw else ()
    )
    tools = _text_list(raw["tools"], "procedure", "tools") if "tools" in raw else ()
    makes = _makes(raw["makes"]) if "makes" in raw else None
    duration = raw.get("duration_s")
    if duration is not None and (
        not isinstance(duration, int)
        or isinstance(duration, bool)
        or not 0 < duration <= MAX_DURATION_S
    ):
        raise _refuse("facts_invalid", "procedure", "duration_s")
    return ProcedureBlock(
        steps=steps,
        ingredients=ingredients,
        tools=tools,
        makes=makes,
        duration_s=duration,
    )


def _positive_int(raw: object, field: str) -> int:
    if not isinstance(raw, int) or isinstance(raw, bool) or raw < 1:
        raise _refuse("facts_invalid", "shape", field)
    return raw


def _number(raw: object) -> TypeIs[int | float]:
    return isinstance(raw, (int, float)) and not isinstance(raw, bool)


def _score(raw: object) -> Score:
    if not isinstance(raw, Mapping):
        raise _refuse("facts_invalid", "shape", "score")
    extra = sorted(set(raw) - {"value", "label", "of"})
    if extra:
        raise _refuse("facts_invalid", "shape", "score")
    value = raw.get("value")
    label = raw.get("label")
    of = raw.get("of")
    if not _number(value) or not isinstance(label, str) or not label.strip():
        raise _refuse("facts_invalid", "shape", "score")
    if of is not None and not _number(of):
        raise _refuse("facts_invalid", "shape", "score")
    return Score(value=value, label=label, of=of)


def _metrics(raw: object) -> tuple[Metric, ...]:
    if not isinstance(raw, (list, tuple)) or not raw:
        raise _refuse("facts_invalid", "shape", "metrics")
    kept: list[Metric] = []
    for entry in raw:
        if not isinstance(entry, Mapping):
            raise _refuse("facts_invalid", "shape", "metrics")
        extra = sorted(set(entry) - {"metric", "value", "unit", "as_of"})
        if extra:
            raise _refuse("facts_invalid", "shape", _field(extra[0]))
        name = entry.get("metric")
        value = entry.get("value")
        unit = entry.get("unit")
        as_of = _aware(entry.get("as_of"))
        if not isinstance(name, str) or not name.strip() or as_of is None:
            raise _refuse("facts_invalid", "shape", "metrics")
        if isinstance(value, bool):
            pass
        elif isinstance(value, (int, float)):
            if not isinstance(unit, str) or not unit.strip():
                raise _refuse("facts_invalid", "shape", "unit")
        elif not isinstance(value, str):
            raise _refuse("facts_invalid", "shape", "value")
        if unit is not None and not isinstance(unit, str):
            raise _refuse("facts_invalid", "shape", "unit")
        kept.append(Metric(metric=name, value=value, unit=unit, as_of=as_of))
    return tuple(kept)


def validate_payload_facts(
    payload: Mapping[str, object],
    *,
    declared_capabilities: Sequence[str],
    declared_contract: str | None,
) -> DeclaredFacts:
    """Validate payload.facts against the manifest's closed declaration."""
    declared = tuple(declared_capabilities)
    if declared_contract is not None and declared_contract != FACTS_CONTRACT_VERSION:
        raise _refuse("facts_contract_incompatible", "facts", "contract")
    for capability in declared:
        if capability not in FACT_CAPABILITIES:
            raise _refuse("unknown_fact_capability", "facts", _field(capability))
    if not isinstance(payload, Mapping):
        raise _refuse("facts_invalid", "facts", "payload")
    if "facts" not in payload or payload.get("facts") is None:
        if declared:
            raise _refuse("facts_invalid", "facts", "missing")
        raise _refuse("facts_generic_envelope", "facts")
    raw = payload.get("facts")
    if not isinstance(raw, Mapping):
        raise _refuse("facts_invalid", "facts", "object")
    if not declared:
        raise _refuse("facts_undeclared", "facts")
    unknown = sorted(set(raw) - _FACT_KEYS)
    if unknown:
        raise _refuse("facts_invalid", "facts", "unknown")
    declared_set = frozenset(declared)
    for key in raw:
        if key == "zone":
            continue
        needed = "shape" if key in _SHAPE_KEYS else key
        if needed not in declared_set:
            raise _refuse("facts_undeclared", needed)
        if raw[key] is None:
            raise _refuse("facts_invalid", key, "null")
    zone = _check_zone(raw["zone"]) if "zone" in raw else None
    prose = _prose(raw["prose"]) if "prose" in raw else None
    rows = _rows(raw["ordered_rows"]) if "ordered_rows" in raw else None
    events = _start_times(raw["start_times"]) if "start_times" in raw else None
    picture = _picture(raw["picture"]) if "picture" in raw else None
    form = _form(raw["form"]) if "form" in raw else None
    shape = _shape(raw["shape"]) if "shape" in raw else None
    procedure = _procedure(raw["procedure"]) if "procedure" in raw else None
    ordinal = _positive_int(raw["ordinal"], "ordinal") if "ordinal" in raw else None
    of = _positive_int(raw["of"], "of") if "of" in raw else None
    score = _score(raw["score"]) if "score" in raw else None
    metrics = _metrics(raw["metrics"]) if "metrics" in raw else None
    if events is not None and zone is None:
        raise _refuse("facts_invalid", "start_times", "zone")
    if procedure is not None and shape != "procedure":
        raise _refuse("facts_invalid", "procedure", "shape")
    if shape == "procedure" and procedure is None:
        raise _refuse("facts_invalid", "procedure", "steps")
    if shape == "ranking":
        if ordinal is None:
            raise _refuse("facts_invalid", "shape", "ordinal")
        if of is not None and ordinal is not None and of < ordinal:
            raise _refuse("facts_invalid", "shape", "of")
    elif ordinal is not None:
        raise _refuse("facts_invalid", "shape", "ordinal")
    if score is not None and shape != "ranking":
        raise _refuse("facts_invalid", "shape", "score")
    if of is not None and shape != "ranking":
        raise _refuse("facts_invalid", "shape", "of")
    if shape == "data" and not metrics:
        raise _refuse("facts_invalid", "shape", "metrics")
    if metrics is not None and shape != "data":
        raise _refuse("facts_invalid", "shape", "metrics")
    if all(
        one is None
        for one in (
            prose,
            rows,
            events,
            picture,
            form,
            shape,
            procedure,
            ordinal,
            of,
            score,
            metrics,
        )
    ):
        raise _refuse("facts_invalid", "facts", "empty")
    return DeclaredFacts(
        zone=zone,
        prose=prose,
        ordered_rows=rows,
        start_times=events,
        picture=picture,
        form=form,
        shape=shape,
        procedure=procedure,
        ordinal=ordinal,
        of=of,
        score=score,
        metrics=metrics,
    )


__all__ = [
    "BEHAVIOURS",
    "FACTS_CONTRACT_VERSION",
    "FACT_CAPABILITIES",
    "FACT_CAPABILITY_ORDER",
    "FORM_VALUES",
    "SHAPE_VALUES",
    "DeclaredFacts",
    "DeclaredFactsError",
    "PictureBlock",
    "ProcedureBlock",
    "ProseBlock",
    "validate_payload_facts",
]
