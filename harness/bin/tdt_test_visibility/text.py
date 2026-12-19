"""The repo's one ANSI/OSC-8 stripper.

Tool output carries colour and OSC-8 hyperlinks. Strip it before matching, hashing or printing, or a
regex quietly fails on invisible bytes and a red tree reads as clean: that is what happened at
`9e4ea688`, where colour defeated a regex and cost a verdict.

One owner, because a second copy already drifted: `vitest_list` grew its own
`\\x1b\\[[0-9;]*m`, which leaves every OSC-8 hyperlink in place (measured on a
real ruff log: 588 escape bytes in, 20 left).
Both callers import this module; nothing defines a second pattern.

Why here and not `harness/core/`: `harness/bin/` is on `sys.path` without the repository root, so
`import harness.core` resolves to `harness/bin/harness.py` — a module, not the
package (13 Dec, a full `pytest harness/tests` could not import `harness.core`).
A library module that loaded the primitive from `core/` would need a `sys.path`
insert of its own, i.e. the same "works only if the path is right" failure this
module exists to remove. The file moves to `harness/core/text.py` unchanged once
the library leaves `bin/`, with one import line in two callers.
"""

from __future__ import annotations

import re

__all__ = ["ANSI"]

#: ESC-introduced sequences: OSC (`ESC ] ... BEL` or `ESC ] ... ESC \`, which is where an OSC-8
#: hyperlink hides its URL) and any CSI (`ESC [ params final-byte`, which is colour, erase, cursor).
#: Written once; see the module docstring for why a narrower `m`-only pattern is not enough.
ANSI = re.compile(r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b\[[0-9;]*[A-Za-z]")
