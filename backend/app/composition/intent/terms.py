"""The two small structures everything else speaks: a reason, and a finding.

They live in their own module because both the contract and the paginator need them,
and a cycle between those two would be a design smell rather than a convenience.

It also forwards `asset_identity` from `intent.identity`. The rule moved there when identity
became evidence for suppression (Q33, Q34) and this module's budget could not grow; the ledger and
the build report still import it here, so the forward stays until their imports move.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from app.composition.intent.identity import AssetIdentity, asset_identity, identity_of

__all__ = ["AssetIdentity", "Finding", "Reason", "asset_identity", "identity_of", "page_number"]


@dataclass(frozen=True)
class Reason:
    """Why a decision was made. Structured, never prose: `{kind, code, params}`."""

    kind: str
    code: str
    params: Mapping[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {"kind": self.kind, "code": self.code, "params": dict(self.params)}


@dataclass(frozen=True)
class Finding:
    """One way the rendered contract broke its own constraints."""

    code: str
    params: Mapping[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {"code": self.code, "params": dict(self.params)}


def page_number(value: Any) -> int:
    """A page's number, from either artifact that names one.

    The plan writes `number: 3`; the probe writes `id: "page-3"`, because the drawn page needs a
    DOM id and the plan's number cannot be one. One function reads both spellings, so a check
    cannot silently bind nothing by looking for the one it expected - `manifest.page_balance`
    read `row.get("number")` on the drawn document and left `measured_h` null on all 84 rows.
    """
    if isinstance(value, int):
        return value
    tail = str(value).rsplit("-", 1)[-1]
    if not tail.isdigit():
        raise ValueError(f"page {value!r} carries no number: its blocks cannot be placed")
    return int(tail)
