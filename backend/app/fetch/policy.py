"""Fetch policy: safe by default, explicit per-account stealth opt-out.

The host selects the transport from this policy. Safe mode obeys robots.txt,
per-host rate limits, an honest User-Agent and the SSRF guard; stealth mode is
only reachable after the account records an explicit warning acknowledgement.
The decision carries a structured reason for the run audit.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

FetchMode = Literal["safe", "stealth"]
SAFE: FetchMode = "safe"
STEALTH: FetchMode = "stealth"

WARNING_VERSION = "stealth-fetch-v1"
WARNING_TEXT = (
    "Stealth fetch can bypass robots.txt, rate limits, and anti-bot friction on sites "
    "you choose to read, and an opted-in stealth render may attempt to solve Cloudflare "
    "challenges. You are responsible for complying with each site's terms and "
    "applicable law, and for respecting access controls; use your own accounts only. "
    "This mode can trigger CAPTCHAs, blocks, or account restrictions. Stealth fetch is "
    "off by default for every account and applies only to this account after you "
    "acknowledge this warning."
)

Reason = dict[str, object]


def _reason(code: str, **params: object) -> Reason:
    return {"kind": "fetch_policy", "code": code, "params": params}


@dataclass(frozen=True)
class FetchPolicyDecision:
    """The effective mode for one fetch and the reason recorded with it."""

    mode: FetchMode
    reason: Reason


def effective_policy(
    mode: str | None,
    warning_version: str | None = None,
    acknowledged_at: datetime | None = None,
) -> FetchPolicyDecision:
    """Resolve a stored account policy defensively: no acknowledgement means safe."""
    if mode == STEALTH:
        if warning_version == WARNING_VERSION and acknowledged_at is not None:
            return FetchPolicyDecision(
                STEALTH,
                _reason(
                    "stealth_opt_out_acknowledged",
                    mode=STEALTH,
                    warning_version=WARNING_VERSION,
                ),
            )
        return FetchPolicyDecision(
            SAFE,
            _reason("safe_fallback_unacknowledged", requested=STEALTH),
        )
    return FetchPolicyDecision(SAFE, _reason("safe_default", mode=SAFE))
