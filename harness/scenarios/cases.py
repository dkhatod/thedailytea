"""The generator's case shape: one mutation, one observation, one derived label.

`files` is the mutation applied over the instrument's known-good baseline; `observe` names the view
of the instrument that answers it (data, so it survives JSON); `expect` is built by the same
expression that builds `files`, which is what keeps a label from being typed beside the tree.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Case:
    """One case before it has a tree: what to write, how to read the instrument, what it says."""

    name: str
    mutation: str
    files: dict[str, str]
    observe: dict[str, str]
    expect: dict[str, object]
    #: Paths the mutation removes (a deletion is a change, and writing "" is not one).
    remove: tuple[str, ...] = ()
