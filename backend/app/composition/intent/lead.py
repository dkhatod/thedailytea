"""The item that opens the paper, and the record of who decided it.

Three rules can name the lead, and the order between them is the whole content of this module
(TASK-DK0326): the **owner's pin** (this edition's exception), then the **sequence's page one**
when a sequence was supplied, then the **most-paragraphs heuristic** (`contract._choose_lead`) when
it was not. A pin the owner wrote outranks the sequence, because the documented authority is the
owner; a pin that cannot be honoured refuses by name instead of falling back (`intent.pin`).

`overridden` names the answer the winner displaced — the pin's, or the sequence's. A silent
override is a third author; a recorded one is the sentence a reviewer can read
(`harness-local/answers.md`, Q103 §1).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.composition.intent.terms import Reason


@dataclass(frozen=True)
class Lead:
    """The item that opens the paper, and where that choice came from."""

    item: str
    title: str
    reason: Reason
    #: The answer the winner displaced: the heuristic's item when the sequence named a different
    #: one, the sequence's (or the heuristic's) when a pin did. `None` when they agreed or when
    #: only one rule had anything to say. Absent from `as_dict` in those cases, so a contract
    #: built with no sequence and no pin is byte-identical to the one this engine produced
    #: before (Q103 §1).
    overridden: Mapping[str, Any] | None = None

    def as_dict(self) -> dict[str, Any]:
        row: dict[str, Any] = {
            "item": self.item,
            "title": self.title,
            "reason": self.reason.as_dict(),
        }
        if self.overridden is not None:
            row["overridden"] = dict(self.overridden)
        return row
