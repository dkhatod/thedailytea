"""Canned SQL report specs: core registry plus budget/desk-debt specs."""

from __future__ import annotations

from ._spec import ReportSpec
from .budget import REPORTS_BUDGET
from .core import REPORTS as _CORE_REPORTS

REPORTS: dict[str, ReportSpec] = {**_CORE_REPORTS, **REPORTS_BUDGET}

__all__ = ["REPORTS", "ReportSpec"]
