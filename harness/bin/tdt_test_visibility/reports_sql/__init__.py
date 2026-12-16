"""Canned SQL report specs: ``core`` plus one spec module per domain."""

from __future__ import annotations

from . import usage as _usage
from ._spec import ReportSpec
from .adoption import REPORTS_ADOPTION
from .attribution import REPORTS_ATTRIBUTION
from .budget import REPORTS_BUDGET
from .core import REPORTS as _CORE_REPORTS
from .product import REPORTS_PRODUCT
from .quality import REPORTS_QUALITY
from .risk import REPORTS_RISK
from .routes import REPORTS_ROUTES
<<<<<<< HEAD
from .selection import REPORTS_SELECTION
from .windows import REPORTS_WINDOWS

REPORTS: dict[str, ReportSpec] = {
    **_CORE_REPORTS,
    **REPORTS_ADOPTION,
    **REPORTS_ATTRIBUTION,
    **REPORTS_BUDGET,
    **REPORTS_PRODUCT,
    **REPORTS_QUALITY,
    **REPORTS_RISK,
    **REPORTS_ROUTES,
<<<<<<< HEAD
    **REPORTS_SELECTION,
    **REPORTS_WINDOWS,
}

# Built last: its expected-set column is derived from the registry above, and
# includes itself, so a new report/route needs no edit in usage.py.
REPORTS[_usage.REPORT_NAME] = _usage.build([*REPORTS, _usage.REPORT_NAME])

__all__ = ["REPORTS", "ReportSpec"]
