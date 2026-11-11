"""Curation: the owner's verdict on a composed edition, as data the engine reads.

The judge can say a page is full. Only a person can say it is theirs. This holds
the second opinion — one decision per edition card (keep, kill, watch) and a note
in the owner's own words — in a file the proof sheet writes and the composer can
read.

Two rules keep it honest:
- A decision is a *word*, not a number. `keep`, `kill` and `watch` are the whole
  vocabulary for now, because three verbs survive being argued about.
- A note is free text and never parsed. If a note changes the code, a human made
  that change, and the note is the record of why.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

VERDICTS = ("keep", "kill", "watch")
"""What the owner may say about one edition. `watch` means undecided on purpose."""


@dataclass(slots=True)
class Decision:
    """One card, one verdict, one note."""

    verdict: str
    note: str = ""
    corpus: str = ""
    look: str = ""

    def as_json(self) -> dict[str, str]:
        return {
            "verdict": self.verdict,
            "note": self.note,
            "corpus": self.corpus,
            "look": self.look,
        }

    @classmethod
    def of(cls, raw: dict[str, object], *, corpus: str = "", look: str = "") -> Decision:
        verdict = str(raw.get("verdict", ""))
        if verdict not in VERDICTS:
            raise ValueError(f"unknown verdict {verdict!r}; expected one of {VERDICTS}")
        return cls(
            verdict=verdict,
            note=str(raw.get("note", "")),
            corpus=str(raw.get("corpus", corpus)),
            look=str(raw.get("look", look)),
        )


@dataclass(slots=True)
class Curation:
    """The owner's running opinion, keyed by corpus and look."""

    decisions: dict[str, Decision] = field(default_factory=dict)
    """Keyed `corpus/look`, the same key the proof sheet uses for its cards."""

    def get(self, corpus: str, look: str) -> Decision | None:
        return self.decisions.get(f"{corpus}/{look}")

    def put(self, decision: Decision, *, corpus: str, look: str) -> None:
        """Record a verdict under its card key, and stamp the key onto the decision.

        The key carries corpus and look, so a decision that does not carry them
        cannot answer "which look was refused for this corpus" later.
        """
        self.decisions[f"{corpus}/{look}"] = Decision(
            verdict=decision.verdict,
            note=decision.note,
            corpus=corpus,
            look=look,
        )

    def killed(self, corpus: str) -> set[str]:
        """The looks the owner has refused for this corpus, so the search can skip them."""
        return {
            decision.look
            for decision in self.decisions.values()
            if decision.verdict == "kill" and decision.corpus == corpus
        }

    def as_json(self) -> dict[str, object]:
        return {
            "schema": 1,
            "decisions": {key: value.as_json() for key, value in sorted(self.decisions.items())},
        }

    def write(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        path.write_text(json.dumps(self.as_json(), indent=1, sort_keys=True) + "\n")
        path.chmod(0o600)

    @classmethod
    def read(cls, path: Path) -> Curation:
        if not path.exists():
            return cls()
        raw = json.loads(path.read_text())
        decisions = raw.get("decisions", {})
        if not isinstance(decisions, dict):
            raise ValueError("curation file has no decisions table")
        out = cls()
        for key, value in decisions.items():
            if not isinstance(value, dict):
                raise ValueError(f"decision {key!r} is not an object")
            corpus, _, look = str(key).partition("/")
            out.decisions[str(key)] = Decision.of(value, corpus=corpus, look=look)
        return out


def summarise(curation: Curation) -> dict[str, int]:
    """Counts for the sheet's header: three verbs, three numbers."""
    counts = dict.fromkeys(VERDICTS, 0)
    for decision in curation.decisions.values():
        counts[decision.verdict] = counts.get(decision.verdict, 0) + 1
    return counts


__all__ = ["VERDICTS", "Curation", "Decision", "summarise"]
