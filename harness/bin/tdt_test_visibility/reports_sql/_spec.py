from __future__ import annotations

from typing import NamedTuple


class ReportSpec(NamedTuple):
    """One canned report: display text, SQL template and output columns."""

    title: str
    description: str
    sql_template: str
    columns: tuple[str, ...]

    @property
    def sql(self) -> str:
        return self.sql_template
