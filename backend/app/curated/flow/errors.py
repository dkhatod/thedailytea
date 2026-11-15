"""A block the flow cannot place, and why. Never a silent skip: a lost block is a lost word."""

from __future__ import annotations

from app.curated.errors import Refusal


class FlowError(Refusal):
    """The flow cannot compose this input: it says which, and refuses."""
