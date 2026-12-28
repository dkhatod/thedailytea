"""Fetch policy: stealth by default, explicit per-account safe opt-out.

The host selects the transport from this policy. Safe mode (an explicit account
opt-out) obeys robots.txt, per-host rate limits, an honest User-Agent and the
SSRF guard; stealth mode is the default and keeps the same SSRF guard, size
caps, host budget and timeouts without robots enforcement. The decision carries
a structured reason for the run audit.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

FetchMode = Literal["safe", "stealth"]
SAFE: FetchMode = "safe"
STEALTH: FetchMode = "stealth"

WARNING_VERSION = "stealth-fetch-v2"
WARNING_TEXT = (
    "Stealth fetch is ON by default for every account and source. It can bypass "
    "robots.txt, rate limits, and anti-bot friction on sites you choose to read, "
    "and stealth renders may attempt to solve Cloudflare challenges. You are "
    "responsible for complying with each site's terms and applicable law, and for "
    "respecting access controls; use your own accounts only. This mode can trigger "
    "CAPTCHAs, blocks, or account restrictions. Choose the safe opt-out (mode=safe) "
    "to disable stealth fetch, browser render and Cloudflare solving, obey robots.txt "
    "and use an honest User-Agent; it applies only to this account."
)

Reason = dict[str, object]


def _reason(code: str, **params: object) -> Reason:
    return {"kind": "fetch_policy", "code": code, "params": params}


@dataclass(frozen=True)
class FetchPolicyDecision:
    """The effective mode for one fetch and the reason recorded with it."""

    mode: FetchMode
    reason: Reason


def effective_policy(mode: str | None) -> FetchPolicyDecision:
    """Resolve a stored account policy defensively: only explicit safe opts out."""
    if mode == SAFE:
        return FetchPolicyDecision(SAFE, _reason("safe_opt_out", mode=SAFE))
    return FetchPolicyDecision(STEALTH, _reason("stealth_default", mode=STEALTH))
