"""API schema for GET /v1/editions/{id}/replay: the shared ReplayReceipt v1."""

from __future__ import annotations

from app.curated.contracts.edition_replay import ReplayReceipt


class EditionReplayResponse(ReplayReceipt):
    """One owner-scoped replay receipt; shape owned by the curated contract."""


__all__ = ["EditionReplayResponse"]
