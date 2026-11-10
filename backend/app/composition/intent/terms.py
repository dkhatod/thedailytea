"""The two small structures everything else speaks: a reason, and a finding.

They live in their own module because both the contract and the paginator need them,
and a cycle between those two would be a design smell rather than a convenience.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import unquote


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


# One normalisation rule for image identity, shared by the ledger and the segmenter: the
# same asset behind a resize wrapper is one asset. Percent-decode, drop query and fragment,
# keep the last path segment, lower-case it, strip resize tokens.
RESIZE_TOKEN = re.compile(r"(?:^|[-_/])(?:w_\d+|h_\d+|c_[a-z]+|\d{2,5}x\d{2,5})(?=[-_/.]|$)")


def asset_identity(url: str) -> str:
    decoded = unquote(url).split("?", 1)[0].split("#", 1)[0]
    segment = decoded.rstrip("/").rsplit("/", 1)[-1].lower()
    stripped = RESIZE_TOKEN.sub("-", segment)
    return re.sub(r"-{2,}", "-", stripped).strip("-")
