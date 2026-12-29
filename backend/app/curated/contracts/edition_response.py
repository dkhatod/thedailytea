"""Edition response contracts: the typed source of the edition API and its projection.

Version 1 of the edition response projection. FastAPI exports these models into `openapi.json`;
`openapi-typescript` derives the frontend client types from that spec. The JSON-schema
extension `x-contract` / `x-contract-version` marks every projected component with this owner
and version, so a reader or gate can name the artifact source.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal, cast

from pydantic import BaseModel, ConfigDict, Field

EDITION_RESPONSE_VERSION = "1"

_EDITION_PROJECTION: dict[str, Any] = {
    "x-contract": "edition-response",
    "x-contract-version": EDITION_RESPONSE_VERSION,
}


class EditionResponseModel(BaseModel):
    """Base of every projected edition response model: its schema states contract and version."""

    model_config = ConfigDict(json_schema_extra=_EDITION_PROJECTION)


class WhyGap(EditionResponseModel):
    """One stated limit of the ledger entry, as a closed code and its params."""

    scope: Literal["edition", "style", "source", "item", "reason"]
    code: str
    params: dict[str, object] = Field(default_factory=dict)


class WhyReason(EditionResponseModel):
    """One stored `{kind, code, params}` reason in the paper's words, or its typed gap."""

    kind: str | None = None
    code: str | None = None
    params: dict[str, object] = Field(default_factory=dict)
    sentence: str | None = None
    control: str | None = None
    control_owner: Literal["reader", "author", "unstated"] = "unstated"
    gaps: list[WhyGap] = Field(default_factory=list)


class WhyFact(EditionResponseModel):
    """One named fact about a source, with the party that stated it and whether Tea verified it."""

    owner: Literal["reader", "publisher", "tea"]
    field: str
    value: object
    verified: bool


class WhySource(EditionResponseModel):
    """The source a story printed from, as the frozen snapshot recorded it."""

    alias: str | None = None
    label: str | None = None
    source_id: str | None = None
    facts: list[WhyFact] = Field(default_factory=list)


class WhyItem(EditionResponseModel):
    """One printed story's stored reasons, source facts and gaps."""

    item_id: str | None
    item_version_id: str | None
    section_key: str
    position: int
    title: str | None
    url: str | None
    source: WhySource | None = None
    reasons: list[WhyReason] = Field(default_factory=list)
    gaps: list[WhyGap] = Field(default_factory=list)


class WhyControl(EditionResponseModel):
    """One control the stored reasons name, and whether a reader or a style author owns it."""

    control: str
    owner: Literal["reader", "author"]
    codes: list[str] = Field(default_factory=list)


class WhyOption(EditionResponseModel):
    """One choice the installed style offers the reader."""

    option_id: str
    default: object
    values: list[object] = Field(default_factory=list)
    sentence: str


class WhyRules(EditionResponseModel):
    """The concise read-only rules explanation: controls that fired and options on offer."""

    controls: list[WhyControl] = Field(default_factory=list)
    options: list[WhyOption] = Field(default_factory=list)


class WhyStyle(EditionResponseModel):
    """Which style words resolved, and what the frozen metadata says about that match."""

    engine: str | None = None
    name: str | None = None
    version: str | None = None
    pack: dict[str, object] | None = None
    words_basis: Literal["frozen_style", "other_style_words", "unstated"] = "unstated"


class WhyLedger(EditionResponseModel):
    """The decision ledger built from stored reasons and frozen metadata."""

    style: WhyStyle
    rules: WhyRules
    items: list[WhyItem] = Field(default_factory=list)
    gaps: list[WhyGap] = Field(default_factory=list)


class EditionWhyResponse(WhyLedger):
    """One frozen edition's read-only decision ledger."""

    edition_id: str
    paper_id: str
    number: int
    local_date: date
    composed_at: datetime
    status: str


class SectionHeldBack(EditionResponseModel):
    """Posts one section would have considered but for their paywall proof.

    `source` is the profile's alias (stable across a rename, and unique per
    paper); `name` is what the reader sees. The count is scoped to this section:
    its feed, its window and the paper's seen set (docs/composition-engine-decisions.md),
    so it answers the question the fill line asks beside it.
    """

    source: str
    name: str
    paid: int
    unverified: int


class SectionFill(EditionResponseModel):
    """What one section may spend, spent, and had to choose from.

    The preview turns this into the sentence under the sheet ("2 of 4 pages —
    your sources hold 9 items since 12 October"), which is what separates a quiet
    section from a broken source (`docs/composition-engine.md` §5).

    `pages_allowance` is `null` for a section that may take the rest of the
    paper ("as needed", last section only), and `pages_used` counts the pages a
    section starts a unit on — the same rule its allowance is measured by.
    """

    section_key: str
    title: str
    pages_allowance: int | None
    pages_used: int
    starts_on: str | None = None
    items_placed: int
    items_available: int
    quiet: bool
    held_back: list[SectionHeldBack] = []


class QuietSection(EditionResponseModel):
    """A section that printed nothing, and the sentence that says so."""

    section_key: str
    title: str
    empty: str


class EditionNote(EditionResponseModel):
    """A quiet section's line, where the composer charged it (docs/composition-engine.md).

    A note is not an item: it names the section, the sentence the section itself
    carries, and the page and row it takes. The renderer draws it there and
    measures nothing, the same rule every other row follows.
    """

    section_key: str
    title: str
    text: str
    page: str
    row: int


class ComposeJobResponse(EditionResponseModel):
    """The compose job accepted or already active for this paper: its id."""

    job_id: int


class EditionItemEntry(EditionResponseModel):
    section_key: str
    position: int
    item_id: str | None = None
    item_version_id: str | None = None
    type: str | None = None
    title: str | None = None
    url: str | None = None
    open_at: Literal["reader", "source"] = "reader"
    published_at: datetime | None = None
    source: str | None = None
    source_id: str | None = None
    summary: str | None = None
    body: list[dict[str, object]] | None = None
    author: str | None = None
    image: dict[str, object] | None = None
    reasons: list[dict[str, object]]


class EditionDetailResponse(EditionResponseModel):
    id: str
    paper_id: str
    number: int
    local_date: date
    composed_at: datetime
    status: str
    frozen_layout: dict[str, object]
    frozen_sources: dict[str, object]
    cut_window_count: int
    cut_seen_count: int
    items: list[EditionItemEntry]
    quiet_sections: list[QuietSection] = Field(default_factory=list)
    notes: list[EditionNote] = Field(default_factory=list)
    owed_pictures: int = 0
    page_count: int | None = None
    geometry: dict[str, object] | None = None
    type_spec: dict[str, object] | None = None
    composer_version: str | None = None
    plan_index_rows: int | None = None
    paper_generation: int = 0


class EditionPreviewResponse(EditionDetailResponse):
    """An edition the composer has drawn but not written.

    The same shape as a stored edition, so the reader's own components draw it.
    `id` is empty, `number` is 0, and `status` is `preview`. `ms` is how long the
    plan took, so the page can decide whether a preview is affordable.
    """

    ms: int
    mode: str = "today"
    fill: list[SectionFill] = Field(default_factory=list)
    page_ceiling: int
    ceiling_cuts: int = 0
    page_plans: dict[str, object] | None = None
    why: WhyLedger


class EditionSummary(EditionResponseModel):
    id: str
    number: int
    local_date: date
    composed_at: datetime
    status: str
    item_count: int
    cut_window_count: int
    cut_seen_count: int
    cut_count: int

    @classmethod
    def from_row(cls, row: Any) -> EditionSummary:
        return cls(
            id=str(row["id"]),
            number=int(row["number"]),
            local_date=cast("date", row["local_date"]),
            composed_at=cast("datetime", row["composed_at"]),
            status=str(row["status"]),
            item_count=int(row["item_count"]),
            cut_window_count=int(row["cut_window_count"]),
            cut_seen_count=int(row["cut_seen_count"]),
            cut_count=int(row["cut_count"]),
        )


class EditionListResponse(EditionResponseModel):
    items: list[EditionSummary]
    next_cursor: str | None = None


class EditionCutEntry(EditionResponseModel):
    section_key: str
    item_id: str | None = None
    item_version_id: str | None = None
    source_id: str | None = None
    title: str | None = None
    url: str | None = None
    reasons: list[dict[str, object]]


class EditionCutsResponse(EditionResponseModel):
    items: list[EditionCutEntry]


class EditionLookupResponse(EditionResponseModel):
    """One edition by its paper number, its neighbours, and the reader sidebar page."""

    edition: EditionSummary
    previous: EditionSummary | None
    next: EditionSummary | None
    recent: list[EditionSummary]
    has_more: bool


class VerifyFailureOut(EditionResponseModel):
    kind: str
    code: str
    frame: str | None = None
    page_n: int | None = None
    asset: str | None = None


class EditionVerifyResponse(EditionResponseModel):
    edition_id: str
    status: Literal["verified", "failed"]
    verified: bool
    manifest_digest: str | None
    retention_mode: str | None
    counts: dict[str, int]
    failures: list[VerifyFailureOut]


class ProvenanceLinksOut(EditionResponseModel):
    item_version: bool
    item: bool
    source: bool
    source_run: bool


class ProvenanceItemOut(EditionResponseModel):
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


class EditionProvenanceResponse(EditionResponseModel):
    edition_id: str
    manifest_digest: str | None
    items: list[ProvenanceItemOut]
