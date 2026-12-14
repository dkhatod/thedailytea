"""The shape of a catalogue entry: `Gate` and `Retire`, and nothing else.

Two tables need this shape (`explain_gates.GATES`, the product gates, and `explain_gate_audit`, the
gate the harness audit adds), so it lives below both: a table that imports the shape module cannot
be a circular import of the other table, which is what the audit hit when it first tried to
concatenate a tuple defined above it.
"""

from __future__ import annotations

from dataclasses import dataclass

# classify_run() returns this for a CI step that is declared setup, never a gate.


@dataclass(frozen=True)
class Gate:
    """One thing that can be red: the call it changes, what it proves, how to fix it."""

    id: str
    kind: str  # "make" | "ci" | "prep"
    decision: str  # one sentence, imperative: the call a person makes differently
    proves: str  # one line: what a green run proves
    cost: str  # one line: roughly how long, warm or cold
    when: str  # one line: when it runs
    sha: str  # a real commit of this repository that paid for the gate
    prevents: str  # the failure that commit paid for
    causes: tuple[str, ...]  # common false causes: what usually fools you
    fix: str  # the smallest honest fix
    reproduce: str  # the exact command that shows the red locally
    # (code, what it means) only where the rc is overloaded; empty for plain red/green.
    exits: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class Retire:
    """A gate that can only name a decision someone else makes: the owner's delete list.

    Declared, never deleted here. A blank `decision` is a question nobody has
    looked at; this is the answer "nothing of its own", with what keeping it costs,
    so the audit can be green today while the list stays printed until someone acts.
    """

    id: str  # a gate id `GATES` holds
    why: str  # why the call belongs to another gate, in one sentence
    cost: str  # lines + tests + files to keep, measured, and what deletion would break



