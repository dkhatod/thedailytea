"""The intent contract v0: what a page means, said in data (S1).

Docs: `docs/handoffs/S1-slice.md`. ADR: `docs/adr/0072-…` §6, §6a. The milestones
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
    Emission,
    Ledger,
    Omission,
    Repeat,
    emission_ledger,
    reconcile,
)
from app.composition.intent.plan import surface_plan

__all__ = [
    "MIN_PAGE_BLOCKS",
    "BlockRange",
    "Constraint",
    "Contract",
    "ContractError",
    "Device",
    "Emission",
    "Figure",
    "Finding",
    "Held",
    "Lead",
    "Ledger",
    "Omission",
    "Page",
    "Passage",
    "Reason",
    "Repeat",
    "Sentence",
    "build_intent",
    "check_contract",
    "emission_ledger",
    "reconcile",
    "surface_plan",
]
