"""The intent contract v0: what a page means, said in data (S1).

Docs: `harness-local/agent-workflow/handoffs/S1-slice.md` (personal workflow, not tracked).
ADR: `docs/adr/0072-…` §6, §6a. The milestones
after this one (F2 archetypes, F3 banker, F4 sequence) are a proposal; this package
exists to test the smallest part of it on one real story.

Four names:

    contract = build_intent(material)        # deterministic, source-backed
    check_contract(contract, material)       # [] or the findings that break traceability
    surface_plan(contract, shape="a4")       # what an intermediate renderer draws
    contract.as_dict()                       # the provenance artifact

The contract never claims to understand the article. It records what the source
states, and a reason for using or withholding each device. Withholding is a
result, not a failure: a plain page is allowed.
"""

from __future__ import annotations

from app.composition.intent.contract import (
    MIN_PAGE_BLOCKS,
    BlockRange,
    Constraint,
    Contract,
    ContractError,
    Device,
    Figure,
    Finding,
    Held,
    Lead,
    Page,
    Passage,
    Reason,
    Sentence,
    build_intent,
    check_contract,
)
from app.composition.intent.ledger import (
    REPEAT_LABEL,
    Emission,
    Ledger,
    Omission,
    Repeat,
    Unresolved,
    asset_identity,
    dom_check,
    emission_ledger,
    reconcile,
)
from app.composition.intent.pages import PageSequence, earned, plan_sequence
from app.composition.intent.plan import surface_plan

# `Figure` is the contract's record (value, clause, block range) and already answers to the
# package name; the profile's finer `Figure` (with character offsets) is reached by name at
# `app.composition.intent.profile.Figure` until the owner decides which one keeps the word.
from app.composition.intent.profile import (
    MaterialProfile,
    Quotation,
    profile_material,
)
from app.composition.intent.report import slice_report, surface_revision
from app.composition.intent.segments import (
    KIND_CLOSING,
    KIND_LEDE,
    KIND_OTHER,
    KIND_SECTION,
    KIND_SPONSOR,
    Exclusion,
    Segment,
    Segmentation,
    ShortBlock,
    segment,
)

__all__ = [
    "KIND_CLOSING",
    "KIND_LEDE",
    "KIND_OTHER",
    "KIND_SECTION",
    "KIND_SPONSOR",
    "MIN_PAGE_BLOCKS",
    "REPEAT_LABEL",
    "BlockRange",
    "Constraint",
    "Contract",
    "ContractError",
    "Device",
    "Emission",
    "Exclusion",
    "Figure",
    "Finding",
    "Held",
    "Lead",
    "Ledger",
    "MaterialProfile",
    "Omission",
    "Page",
    "PageSequence",
    "Passage",
    "Quotation",
    "Reason",
    "Repeat",
    "Segment",
    "Segmentation",
    "Sentence",
    "ShortBlock",
    "Unresolved",
    "asset_identity",
    "build_intent",
    "check_contract",
    "dom_check",
    "earned",
    "emission_ledger",
    "plan_sequence",
    "profile_material",
    "reconcile",
    "segment",
    "slice_report",
    "surface_plan",
    "surface_revision",
]
