"""User-scoped `job_requests` replay records (S2-E E1).

Every query is scoped by `user_id`. The row stores only a canonical digest and
an allowlisted safe response, never the raw request body.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import text

from app.repositories.base import BaseRepository


@dataclass(frozen=True)
class JobRequestRecord:
    idempotency_key: str
    request_digest: str
    response_status: int
    response: dict[str, object]
    job_id: int
    expires_at: datetime


class JobRequestRepository(BaseRepository):
    async def find_for_update(
        self, *, verb: str, resource_id: uuid.UUID, idempotency_key: str
    ) -> JobRequestRecord | None:
        row = await self._session.execute(
            text(
                "SELECT idempotency_key, request_digest, response_status, response, job_id,"
                " expires_at FROM job_requests WHERE user_id = :user_id AND verb = :verb"
                " AND resource_id = :resource_id AND idempotency_key = :idempotency_key"
                " FOR UPDATE"
            ),
            {
                "user_id": self.user_id,
                "verb": verb,
                "resource_id": resource_id,
                "idempotency_key": idempotency_key,
            },
        )
        record = row.mappings().first()
        if record is None:
            return None
        response = record["response"]
        return JobRequestRecord(
            idempotency_key=str(record["idempotency_key"]),
            request_digest=str(record["request_digest"]),
            response_status=int(record["response_status"]),
            response=dict(response) if isinstance(response, dict) else {},
            job_id=int(record["job_id"]),
            expires_at=record["expires_at"],
        )

    async def insert_or_ignore(
        self,
        *,
        verb: str,
        resource_id: uuid.UUID,
        idempotency_key: str,
        request_digest: str,
        response_status: int,
        response: dict[str, object],
        job_id: int,
        created_at: datetime,
        expires_at: datetime,
    ) -> bool:
        row = await self._session.execute(
            text(
                "INSERT INTO job_requests (user_id, verb, resource_id, idempotency_key,"
                " request_digest, response_status, response, job_id, created_at, expires_at)"
                " VALUES (:user_id, :verb, :resource_id, :idempotency_key, :request_digest,"
                " :response_status, CAST(:response AS jsonb), :job_id, :created_at, :expires_at)"
                " ON CONFLICT (user_id, verb, resource_id, idempotency_key) DO NOTHING"
                " RETURNING job_id"
            ),
            {
                "user_id": self.user_id,
                "verb": verb,
                "resource_id": resource_id,
                "idempotency_key": idempotency_key,
                "request_digest": request_digest,
                "response_status": response_status,
                "response": json.dumps(response),
                "job_id": job_id,
                "created_at": created_at,
                "expires_at": expires_at,
            },
        )
        return row.scalar_one_or_none() is not None

    async def delete(
        self, *, verb: str, resource_id: uuid.UUID, idempotency_key: str
    ) -> None:
        await self._session.execute(
            text(
                "DELETE FROM job_requests WHERE user_id = :user_id AND verb = :verb"
                " AND resource_id = :resource_id AND idempotency_key = :idempotency_key"
            ),
            {
                "user_id": self.user_id,
                "verb": verb,
                "resource_id": resource_id,
                "idempotency_key": idempotency_key,
            },
        )
