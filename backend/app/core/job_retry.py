from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from random import SystemRandom
from typing import Protocol

from app.core.job_error_contract import error_payload


class UniformSource(Protocol):
    def uniform(self, a: float, b: float, /) -> float: ...


DEFAULT_BASE_DELAY = timedelta(seconds=15)
DEFAULT_FACTOR = 2
DEFAULT_MAX_DELAY = timedelta(minutes=5)
DEFAULT_DEADLINE = timedelta(hours=1)


@dataclass(frozen=True)
class RetryPolicy:
    base_delay: timedelta = DEFAULT_BASE_DELAY
    factor: int = DEFAULT_FACTOR
    max_delay: timedelta = DEFAULT_MAX_DELAY
    deadline: timedelta = DEFAULT_DEADLINE

    def __post_init__(self) -> None:
        if self.base_delay <= timedelta(0):
            raise ValueError("base_delay must be positive")
        if self.factor < 2:
            raise ValueError("factor must be at least 2")
        if self.max_delay < self.base_delay:
            raise ValueError("max_delay must be at least base_delay")
        if self.deadline <= timedelta(0):
            raise ValueError("deadline must be positive")

    def ceiling(self, attempt: int) -> timedelta:
        if attempt < 1:
            raise ValueError("attempt must be positive")
        exponent = min(attempt - 1, 32)
        return min(self.max_delay, self.base_delay * (self.factor**exponent))

    def delay(self, attempt: int, rng: UniformSource | None = None) -> timedelta:
        ceiling = self.ceiling(attempt).total_seconds()
        random_source: UniformSource = rng if rng is not None else SystemRandom()
        return timedelta(seconds=random_source.uniform(0, ceiling))


DEFAULT_RETRY_POLICY = RetryPolicy()


class RetryAction(StrEnum):
    PERMANENT = "permanent"
    RETRY = "retry"
    EXHAUSTED = "exhausted"
    DEADLINE = "deadline"


@dataclass(frozen=True)
class RetryDecision:
    action: RetryAction
    run_at: datetime | None = None


def retry_decision(
    error: str | Mapping[str, object] | None,
    *,
    attempts: int,
    max_attempts: int,
    created_at: datetime,
    now: datetime,
    policy: RetryPolicy = DEFAULT_RETRY_POLICY,
    rng: UniformSource | None = None,
) -> RetryDecision:
    if attempts < 0 or max_attempts < 1:
        raise ValueError("attempts must be non-negative and max_attempts positive")
    payload = error_payload(error)
    if payload is None or not payload.get("retryable"):
        return RetryDecision(RetryAction.PERMANENT)
    if attempts >= max_attempts:
        return RetryDecision(RetryAction.EXHAUSTED)
    deadline = created_at + policy.deadline
    if now >= deadline:
        return RetryDecision(RetryAction.DEADLINE)
    run_at = now + policy.delay(attempts, rng)
    if run_at > deadline:
        return RetryDecision(RetryAction.DEADLINE)
    return RetryDecision(RetryAction.RETRY, run_at=run_at)
