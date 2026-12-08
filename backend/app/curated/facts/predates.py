"""Which stored versions predate a field the plugin now asks for (G19).

A version is append-only (`docs/data-model.md`): the nightly cannot repair a payload it has
already stored. So a field a plugin began asking for *after* a version was written is absent
from every older version, and the paper prints a blank without saying why — the Anime
diptych's posters carry no show's own name because no stored AniList payload states `titles`.

This module states that absence as one `{kind, code, params}` reason per field: the source, the
field, the instant the versions predate, and how many versions it affects. It also returns the
bounded list a re-fetch may spend the night on.

Which fields are worth a re-fetch, and how many items one night may re-fetch, are rows in
`predates.json` beside this module: change the data and the paper re-fetches something else,
with no code. The second consumer of the mechanism is a second source's row (`youtube`'s
`duration_s`), because the rule is not AniList's: it is every plugin's.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.curated.contracts.common import Reason

#: The rows: which fields a plugin began to ask for, and when.
POLICY = Path(__file__).with_name("predates.json")

#: The one reason code a predating version states.
ABSENT = "fact.absent"


@dataclass(frozen=True)
class FieldRow:
    """One field a plugin asks for, and the versions that were stored before it did."""

    plugin: str
    field: str
    path: str
    asked_since: datetime
    triggers_refetch: bool = False


@dataclass(frozen=True)
class Policy:
    """The rows, and how many items one night may re-fetch."""

    fields: tuple[FieldRow, ...]
    per_night_cap: int

    def rows_for(self, plugin: str) -> tuple[FieldRow, ...]:
        """The rows this plugin states, in the order the file states them."""
        return tuple(one for one in self.fields if one.plugin == plugin)


@dataclass(frozen=True)
class Stored:
    """One stored version, as this scan reads it: its clock and its payload, never its text."""

    plugin: str
    item_id: str
    version_id: str
    fetched_at: datetime | None
    payload: Mapping[str, Any]


@dataclass(frozen=True)
class Pending:
    """What the scan found: the reasons to state, and the versions a re-fetch may take."""

    findings: tuple[Reason, ...]
    refetch: tuple[Stored, ...]


def load_policy(path: Path | None = None) -> Policy:
    """The rows from `predates.json`, or from the path a caller names."""
    document = json.loads((path or POLICY).read_text(encoding="utf-8"))
    return Policy(
        fields=tuple(
            FieldRow(
                plugin=str(row["plugin"]),
                field=str(row["field"]),
                path=str(row["path"]),
                asked_since=_instant(str(row["asked_since"])),
                triggers_refetch=bool(row.get("triggers_refetch", False)),
            )
            for row in document["fields"]
        ),
        per_night_cap=int(document["per_night_cap"]),
    )


def stated(payload: object, path: str) -> bool:
    """Whether a payload states the field at a dotted `path`.

    A null, an empty word and a path that stops half-way all state nothing: the paper prints
    a word or it says the word is absent, and it never prints an empty claim.
    """
    value: object = payload
    for step in path.split("."):
        if not isinstance(value, Mapping):
            return False
        value = value.get(step)
    if isinstance(value, str):
        return bool(value.strip())
    return value is not None


def pending(stored: Iterable[Stored], policy: Policy) -> Pending:
    """The fields the stored versions predate, and the versions a re-fetch may take.

    One reason per field, not one per version: the nightly says "732 versions predate
    `native`" instead of printing 732 lines. The re-fetch list keeps the file's order and
    stops at the cap, so a night spends a stated number of fetches and no more.
    """
    versions = tuple(stored)
    findings: list[Reason] = []
    wanted: list[Stored] = []
    for row in policy.fields:
        behind = tuple(
            one
            for one in versions
            if one.plugin == row.plugin
            and _predates(one.fetched_at, row.asked_since)
            and not stated(one.payload, row.path)
        )
        if not behind:
            continue
        findings.append(
            Reason(
                kind="facts",
                code=ABSENT,
                params={
                    "field": row.field,
                    "source": row.plugin,
                    "version_predates": row.asked_since.date().isoformat(),
                    "versions": len(behind),
                },
            )
        )
        if row.triggers_refetch:
            wanted.extend(one for one in behind if one not in wanted)
    return Pending(findings=tuple(findings), refetch=tuple(wanted[: policy.per_night_cap]))


def _predates(fetched_at: datetime | None, asked_since: datetime) -> bool:
    """Whether a version's own clock is older than the field.

    A version that states no clock predates the field: the store writes `fetched_at` on every
    insert, so a row without one is an older shape, not a newer one.
    """
    if fetched_at is None:
        return True
    return _aware(fetched_at) < asked_since


def _instant(value: str) -> datetime:
    """An ISO instant from the rows; a bare date is the instant that day begins, in UTC."""
    moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return _aware(moment)


def _aware(moment: datetime) -> datetime:
    return moment.astimezone(UTC) if moment.tzinfo is not None else moment.replace(tzinfo=UTC)
