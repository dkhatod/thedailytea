"""Structured status reason values, never prose."""

from __future__ import annotations

import re
from typing import Any

_SAFE_CODE = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
Reason = dict[str, Any]


def reason(kind: str, code: str, **params: object) -> Reason:
    return {"kind": kind, "code": code, "params": params}


def safe_ref(code: str | None, job_id: int) -> str:
    safe = code if code is not None and _SAFE_CODE.match(code) else "unknown"
    return f"{safe}:{job_id}"
