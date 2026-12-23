from __future__ import annotations

from typing import NamedTuple


class ReportSpec(NamedTuple):
    """One canned report: display text, SQL template, output columns, and the one policy bit.

    `refuses_without_lake` is for a report whose question is about the whole record, not about a
    window of it. Every report degrades to "no lake data yet" when the file is absent -- routine
    for an ad-hoc lookup. An all-time adoption fraction is not routine: a fresh clone has no lake
    file, and `0 of 0` there is not "no adoption" but "nothing has been ingested". Those pages
    print a `trusted: REFUSED: no lake file at <path>` row instead, which `tablemd.has_refusal`
    turns into exit 2.
    """

    title: str
    description: str
    sql_template: str
    columns: tuple[str, ...]
    refuses_without_lake: bool = False

    @property
    def sql(self) -> str:
        return self.sql_template
