"""Response shapes for the edition artifact verify and provenance routes."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class VerifyFailureOut(BaseModel):
    kind: str
    code: str
    frame: str | None = None
    page_n: int | None = None
    asset: str | None = None


class EditionVerifyResponse(BaseModel):
    edition_id: str
    status: Literal["verified", "failed", "legacy"]
    verified: bool
    manifest_digest: str | None
    retention_mode: str | None
    counts: dict[str, int]
    failures: list[VerifyFailureOut]


class ProvenanceLinksOut(BaseModel):
    item_version: bool
    item: bool
    source: bool
    source_run: bool


class ProvenanceItemOut(BaseModel):
    item_version_id: str
    item_id: str
    source_id: str
    group: str
    position: int
    reasons_digest: str
    links: ProvenanceLinksOut
    wasAttributedTo: str
    wasGeneratedBy: str
    unknown: list[str]


class EditionProvenanceResponse(BaseModel):
    edition_id: str
    manifest_digest: str | None
    items: list[ProvenanceItemOut]
