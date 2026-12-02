"""The shot list's vocabulary: the six names, the bases, and the order a host tries.

One home, so the row model (`ShotRules`, which must not import the procedure) and the procedure
(`shots`, which reads the row) cannot disagree about what a shot is called. Nothing here behaves:
it is the closed set ADR-0116 states, and a type is how the engine refuses a name it does not know.
"""

from __future__ import annotations

from typing import Literal

type ShotName = Literal["wide", "band", "medium", "close", "detail", "quiet"]
"""The shot list: a picture's own framing, a strip, a figure with air, a figure tight, a stated
detail, and the calm field type may stand on. A host names one; it never invents one."""

type Basis = Literal["frame", "subject", "detail", "lettering", "quiet", "focus"]
"""What a shot's box was placed on, so a page can state it in one word."""

#: The order a host tries when it states none: the picture's own framing first, its width last.
PREFER: tuple[ShotName, ...] = ("medium", "close", "band", "wide")

__all__ = ["PREFER", "Basis", "ShotName"]
