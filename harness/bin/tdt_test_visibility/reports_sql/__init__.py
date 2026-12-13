"""Canned SQL report specs: core registry plus budget/desk-debt/product specs."""

from __future__ import annotations

from ._spec import ReportSpec
from .budget import REPORTS_BUDGET
from .core import REPORTS as _CORE_REPORTS
from .product import REPORTS_PRODUCT

REPORTS: dict[str, ReportSpec] = {
    **_CORE_REPORTS,
    **REPORTS_BUDGET,
    **REPORTS_PRODUCT,
}

__all__ = ["REPORTS", "ReportSpec"]
