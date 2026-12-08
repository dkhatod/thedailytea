"""What the engine says when it will not compose an input, and why.

A composer may meet an input it cannot print: a body with a block it does not pour, a word
wider than its column, a character no table measures. Each of those has one failure mode in
common — the edition cannot be drawn — so each raises a `Refusal`, with a sentence naming
what was refused and why. A caller that draws editions (the review station, a preview, a job
worker) catches this one type and records the refusal; it never has to know the engine's
internal error list, and a new refusal cannot arrive as a crash.

A refusal is still a `ValueError`, so every existing `except ValueError` and every test that
names a narrower error keeps working: the type was widened, not moved.
"""

from __future__ import annotations


class Refusal(ValueError):
    """The engine refuses this input. The message names the input and the reason."""
