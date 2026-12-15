"""The lane-cost row: one adapter answers today, and every cell it cannot fill prints `nm`.

`harness/cost/git.py` owns the measurement and `render.py` owns the page, so there is exactly one
place that decides what an absence looks like -- and it is a word, not a number. A future adapter
(an event log's commands, failures, retries, edits and megabytes) fills those six cells by reading
the same `Row`; nothing here changes when it arrives.
"""

from __future__ import annotations

from harness.cost.git import GitUnavailable, Row, Sheet, read_rows

__all__ = ["GitUnavailable", "Row", "Sheet", "read_rows"]
