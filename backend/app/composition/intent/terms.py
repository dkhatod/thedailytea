"""The two small structures everything else speaks: a reason, and a finding.

They live in their own module because both the contract and the paginator need them,
and a cycle between those two would be a design smell rather than a convenience.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any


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
