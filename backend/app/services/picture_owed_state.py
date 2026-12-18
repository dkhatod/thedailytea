"""The owed picture's state: pending, failure or success, with its reason and its retry clock.

Karakeep stores `crawlStatus: pending | failure | success` beside the code that says why, and
keeps a `retry-after` out of the retry count (`QueueRetryAfterError`: "without counting against
the retry attempts limit", instant-assets-scout §1). This store is the same record for a picture
that is owed a measurement, derived like `PictureFactsStore` (a directory of one JSON per key, no
table, no migration) and beside it in the disposable cache:

- **pending / failure / success** — `success` means a pass measured the address for these params
  (the facts store is the success's answer); `failure` means a pass tried and did not get a fact
  (a refused read, an absent picture, a dead host) and carries the structured reason; `pending`
  is the absence of a record, and a deferral (no memory headroom, a backoff) states its reason
  without becoming a failure.
- **A retry-after does not burn an attempt.** `record_deferred` sets the reason and the clock and
  leaves `attempts` where it was; only `record_failure` spends an attempt. One attempt is a run
  that really tried.
- **The key is the address plus the params** (`idempotency_key`): the bytes belong to the address
  and the measurement belongs to the version of the fact family (`FACTS_VERSION`, the same gate
  `MEASURED_KEYS` is). A success is never re-measured for the same address and params; a cut-out
  asked of one model is a different key from the facts asked of the frame.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from app.services.derived_pictures import root_from_env
from app.services.picture_facts_store import FACTS_VERSION

#: The three states a reader of the ledger may see.
type OwedPhase = Literal["pending", "failure", "success"]

#: How many failed attempts a key may spend before it stops being retried every slice.
MAX_ATTEMPTS = 3

#: How long a deferred attempt waits before the key is eligible again (seconds).
DEFER_SECONDS = 30.0

#: The backoff a failure carries to the next attempt: `BACKOFF_SECONDS * 2**(attempts-1)`.
BACKOFF_SECONDS = 60.0


def idempotency_key(address: str, params: Mapping[str, Any]) -> str:
    """The key of one owed attempt: the address and the params, canonicalised and hashed."""
    if not isinstance(address, str) or not address.strip():
        raise ValueError("an owed state needs the address it is about")
    payload = json.dumps(
        {"address": address.strip(), "params": dict(params)},
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode()).hexdigest()


def facts_params() -> dict[str, Any]:
    """The facts attempt's params: the fact family's own version (the MEASURED_KEYS gate)."""
    return {"need": "facts", "facts_version": FACTS_VERSION}


def cutout_params(model: str) -> dict[str, Any]:
    """The params of a cut-out offer: the model that cuts and the matte fact's version."""
    from app.core.matte import FACTS_VERSION as MATTE_FACTS_VERSION

    return {"need": "cutout", "model": model, "facts_version": MATTE_FACTS_VERSION}


@dataclass(frozen=True)
class OwedState:
    """One key's state: the phase, the reason it is there, the attempts spent and the clock."""

    address: str
    params: dict[str, Any]
    phase: OwedPhase
    reason: dict[str, Any] | None
    attempts: int
    retry_after: float | None
    updated_at: float

    def may_attempt(self, now: float | None = None) -> bool:
        """Whether a pass may try this key at `now`: not success, attempts left, clock elapsed."""
        moment = time.time() if now is None else float(now)
        if self.phase == "success":
            return False
        if self.attempts >= MAX_ATTEMPTS:
            return False
        return self.retry_after is None or moment >= self.retry_after


@dataclass(frozen=True)
class OwedStateStore:
    """A directory of one JSON record per address+params key. No database, no network."""

    root: Path

    @classmethod
    def at(cls, root: Path | str | None = None) -> OwedStateStore:
        directory = Path(root).expanduser() if root is not None else root_from_env() / "owed-state"
        directory.mkdir(parents=True, exist_ok=True)
        return cls(root=directory)

    def path(self, address: str, params: Mapping[str, Any]) -> Path:
        return self.root / f"{idempotency_key(address, params)}.json"

    def read(self, address: str, params: Mapping[str, Any]) -> OwedState | None:
        """One key's record, or `None`: a cold ledger is every key pending."""
        try:
            record = json.loads(self.path(address, params).read_text())
        except (OSError, ValueError):
            return None
        if not isinstance(record, dict):
            return None
        stated = record.get("address")
        if stated != address.strip():
            return None
        phase = record.get("phase")
        if phase not in ("pending", "failure", "success"):
            return None
        attempts = record.get("attempts")
        retry = record.get("retry_after")
        updated = record.get("updated_at")
        reason = record.get("reason")
        return OwedState(
            address=address.strip(),
            params=dict(params),
            phase=phase,
            reason=reason if isinstance(reason, dict) else None,
            attempts=int(attempts) if isinstance(attempts, (int, float)) else 0,
            retry_after=float(retry) if isinstance(retry, (int, float)) else None,
            updated_at=float(updated) if isinstance(updated, (int, float)) else 0.0,
        )

    def _write(self, state: OwedState) -> OwedState:
        record = {
            "address": state.address,
            "params": state.params,
            "phase": state.phase,
            "reason": state.reason,
            "attempts": state.attempts,
            "retry_after": state.retry_after,
            "updated_at": state.updated_at,
        }
        target = self.path(state.address, state.params)
        partial = self.root / f"{target.stem}.{os.getpid()}.{threading.get_ident()}.part"
        partial.write_text(json.dumps(record, sort_keys=True))
        partial.replace(target)
        return state

    def record_deferred(
        self,
        address: str,
        params: Mapping[str, Any],
        reason: Mapping[str, Any],
        *,
        retry_after: float,
        now: float | None = None,
    ) -> OwedState:
        """State why the key waited, and until when: a retry-after does NOT spend an attempt."""
        prior = self.read(address, params)
        state = OwedState(
            address=address.strip(),
            params=dict(params),
            phase="pending",
            reason=dict(reason),
            attempts=prior.attempts if prior is not None else 0,
            retry_after=float(retry_after),
            updated_at=time.time() if now is None else float(now),
        )
        return self._write(state)

    def record_failure(
        self,
        address: str,
        params: Mapping[str, Any],
        reason: Mapping[str, Any],
        *,
        now: float | None = None,
        retry_after: float | None = None,
    ) -> OwedState:
        """Spend one attempt on a real try that produced no fact, and state the reason."""
        prior = self.read(address, params)
        attempts = (prior.attempts if prior is not None else 0) + 1
        moment = time.time() if now is None else float(now)
        until = (
            float(retry_after)
            if retry_after is not None
            else moment + BACKOFF_SECONDS * (2 ** (attempts - 1))
        )
        state = OwedState(
            address=address.strip(),
            params=dict(params),
            phase="failure",
            reason=dict(reason),
            attempts=attempts,
            retry_after=until,
            updated_at=moment,
        )
        return self._write(state)

    def record_success(
        self, address: str, params: Mapping[str, Any], *, now: float | None = None
    ) -> OwedState:
        """The key answered: success, no reason, no clock."""
        prior = self.read(address, params)
        state = OwedState(
            address=address.strip(),
            params=dict(params),
            phase="success",
            reason=None,
            attempts=prior.attempts if prior is not None else 0,
            retry_after=None,
            updated_at=time.time() if now is None else float(now),
        )
        return self._write(state)


__all__ = [
    "BACKOFF_SECONDS",
    "DEFER_SECONDS",
    "MAX_ATTEMPTS",
    "OwedPhase",
    "OwedState",
    "OwedStateStore",
    "cutout_params",
    "facts_params",
    "idempotency_key",
]
