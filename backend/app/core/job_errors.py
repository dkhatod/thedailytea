"""Typed API refusals for job replay and cancellation."""

from __future__ import annotations

from app.core.errors import AppError

IN_FLIGHT_RETRY_AFTER_S = 1


class InvalidIdempotencyKeyError(AppError):
    code = "validation_error"
    http_status = 422

    def __init__(self) -> None:
        super().__init__("request header is not valid")
        self.errors = [{"field": "Idempotency-Key", "code": "invalid_idempotency_key"}]


class IdempotencyKeyMismatchError(AppError):
    code = "idempotency_key_mismatch"
    http_status = 409

    def __init__(self) -> None:
        super().__init__("idempotency key was already used for a different request")


class JobInFlightError(AppError):
    code = "job_in_flight"
    http_status = 409

    def __init__(self) -> None:
        super().__init__("a job for this request is still in flight")
        self.retry_after = IN_FLIGHT_RETRY_AFTER_S


class JobNotCancellableError(AppError):
    code = "job_not_cancellable"
    http_status = 409

    def __init__(self) -> None:
        super().__init__("job cannot be cancelled")


class QueueSaturatedError(AppError):
    code = "queue_saturated"
    http_status = 503

    def __init__(self, *, retry_after: int = 5) -> None:
        super().__init__("job queue is saturated")
        self.retry_after = retry_after
