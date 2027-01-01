"""Fetch policy: stealth by default, explicit per-account safe opt-out.

The host selects the transport from this policy. Stealth mode is the default for
every account: it uses browser-like headers and the optional stealth renderer
with Cloudflare challenge solving. Safe mode is an explicit opt-out that obeys
robots.txt, per-host rate limits, an honest User-Agent and disables stealth
render and Cloudflare solving. The SSRF guard, size caps, timeouts and host
budget stay active in both modes. The decision carries a structured reason for
the run audit.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

FetchMode = Literal["safe", "stealth"]
SAFE: FetchMode = "safe"
STEALTH: FetchMode = "stealth"

WARNING_VERSION = "stealth-opt-out-v1"
WARNING_TEXT = (
    "Stealth fetch is on by default for every account: it can bypass robots.txt, "
    "rate limits, and anti-bot friction on sites you choose to read, and a stealth "
    "render may attempt to solve Cloudflare challenges. You are responsible for "
    "complying with each site's terms and applicable law, and for respecting access "
    "controls; use your own accounts only. This mode can trigger CAPTCHAs, blocks, "
    "or account restrictions. Switch to safe mode to opt out: safe fetch obeys "
    "robots.txt and per-host rate limits, uses an honest User-Agent, and disables "
    "stealth render and Cloudflare challenge solving. Neither mode bypasses auth, "
    "paywall or login."
)

Reason = dict[str, object]


def _reason(code: str, **params: object) -> Reason:
    return {"kind": "fetch_policy", "code": code, "params": params}


@dataclass(frozen=True)
class FetchPolicyDecision:
    """The effective mode for one fetch and the reason recorded with it."""

    mode: FetchMode
    reason: Reason


def effective_policy(mode: str | None = None) -> FetchPolicyDecision:
    """Resolve a stored account policy defensively: unknown means stealth default."""
    if mode == SAFE:
        return FetchPolicyDecision(SAFE, _reason("safe_opt_out", mode=SAFE))
    return FetchPolicyDecision(STEALTH, _reason("stealth_default", mode=STEALTH))
