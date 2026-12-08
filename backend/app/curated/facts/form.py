"""The form judgment now lives in `contracts.form`, where every layer can read it.

Editor refuses a commerce lead and flow names the form on a printed row; both layers
are forbidden from importing `app.curated.facts` by import-linter, so the pure rule
belongs in the contracts layer. The name stays here for the existing tests and any
caller that learned it from this module.
"""

from __future__ import annotations

from app.curated.contracts.form import (
    CODE_SHARE_MIN_PCT,
    COMMERCE_SIGNALS_MIN,
    PRICE_MIN,
    PRICES_PER_1K_MIN,
    PURCHASE_BLOCKS_MIN,
    RETAILER_BLOCKS_MIN,
    Basis,
    Form,
    FormEvidence,
    FormJudgement,
    form_of,
    judge_form,
)

__all__ = [
    "CODE_SHARE_MIN_PCT",
    "COMMERCE_SIGNALS_MIN",
    "PRICES_PER_1K_MIN",
    "PRICE_MIN",
    "PURCHASE_BLOCKS_MIN",
    "RETAILER_BLOCKS_MIN",
    "Basis",
    "Form",
    "FormEvidence",
    "FormJudgement",
    "form_of",
    "judge_form",
]
